"""Check inter-section citation cycles. A citation need not be a prerequisite."""
from collections import deque

import z3

from opponent_search import cross_references
from validation import require


def graph(drafts, packets, payload):
    # The local references in this artifact are from reference_screen.graph,
    # which rejects self-links, ambiguous targets and bare volunteer notes.
    edges = {k: set(r["references"].get("outgoing", [])) for k,r in payload["rules"].items()}
    require(edges.keys() == drafts.keys(), "Citation index does not match corpus")
    for pair,refs in cross_references(drafts, packets).items():
        for ref in refs:
            a = ref["source"]
            edges[a].add(pair[1] if a == pair[0] else pair[0])
    return {k: sorted(edges[k]) for k in sorted(edges)}


def components(edges):
    """Iterative Kosaraju pass. Component numbers increase along external edges."""
    rev = {k: [] for k in edges}
    for a, targets in edges.items():
        for b in targets:
            rev[b].append(a)
    seen, finish = set(), []
    for start in edges:
        stack = [(start, False)]
        while stack:
            a, done = stack.pop()
            if done:
                finish.append(a)
            elif a not in seen:
                seen.add(a)
                stack.append((a,True))
                stack.extend((b,False) for b in edges[a])
    groups, group = [], {}
    for start in reversed(finish):
        if start in group:
            continue
        members, stack = [], [start]
        while stack:
            a = stack.pop()
            if a not in group:
                group[a] = len(groups)
                members.append(a)
                stack.extend(rev[a])
        groups.append(sorted(members))
    return groups, group


def path(table, source, target):
    todo = deque([[source]])
    seen = {source}
    while todo:
        route = todo.popleft()
        for b in table[route[-1]]:
            if b == target:
                return route + [b]
            if b not in seen:
                seen.add(b)
                todo.append(route + [b])
    raise ValueError("Missing intra-component path")


def verify_graph(edges, groups, group, rows, code):
    # Validate a strictly increasing component rank across every external edge.
    # This certifies that no ignored edge can create a return path between groups.
    quotient = sorted({(group[k],group[t]) for k in edges for t in edges[k] if group[k]!=group[t]})
    order = z3.Solver()
    ranks = [z3.Int(f"component{i}") for i in range(len(groups))]
    order.add(*(ranks[a] < ranks[b] for a,b in quotient))
    order.add(*(v == i for i,v in enumerate(ranks)))
    require(order.check()==z3.sat, "Invalid quotient certificate")
    code.append("""
-- Sections are numbered locally in increasing draft-ID order. The quotient
-- uses component rank. Exact outbound links and ranks are in the rule rows.
def citationPath (g : List (List Nat)) (goal : Nat) : Nat → List Nat → Bool
  | a, [] => a == goal
  | a, b :: rest => (g.getD a []).contains b && citationPath g goal b rest
""")
    for chunk in range(0,len(quotient),50):
        values = quotient[chunk:chunk+50]
        code.append(f"theorem citationRank{chunk//50} : ({values} : List (Nat × Nat)).all "
                    "(fun e => decide (e.1 < e.2)) = true := by decide +kernel")
    count = 0
    for rank, members in enumerate(groups):
        if len(members)==1:
            continue
        count += 1
        idx = {a:i for i,a in enumerate(members)}
        table = [[idx[b] for b in edges[a] if b in idx] for a in members]
        routes = []
        for i,k in enumerate(members):
            # Exhibit mutual reachability with the anchor, not just membership
            # in some cycle. An anchor has its own non-empty return path.
            outward = path(table,0,i)
            back = path(table,i,0) if i else outward
            routes.append((outward[1:], back[1:]))
            rows[k].update(loop=count, size=len(members),
                           walk=[members[j] for j in (back + outward[1:] if i else back)])
        code.append(f"""-- Component rank {rank}: {" ".join(members)}
def citationLinks{count} : List (List Nat) := {table}
def citationRoutes{count} : List (List Nat × List Nat) := {routes}
theorem citationCycle{count} :
    (List.range {len(members)}).all (fun i =>
      let r := citationRoutes{count}.getD i ([], [])
      !r.1.isEmpty && !r.2.isEmpty &&
        citationPath citationLinks{count} i 0 r.1 && citationPath citationLinks{count} 0 i r.2) =
      true := by decide +kernel""")
        # Strict temporal prerequisites are a stress test only. The comparison
        # removes the closing edge of this simple cycle, not of the whole SCC.
        ring = rows[members[0]]["walk"]
        n = len(ring)-1
        steps = [z3.Int("step"+str(i)) for i in range(n)]
        s = z3.Solver()
        s.add(*(a < b for a,b in zip(steps,steps[1:])))
        require(s.check()==z3.sat and s.check(steps[-1]<steps[0])==z3.unsat, "Bad strict-cycle control")
        params = " ".join(f"step{i}" for i in range(n))
        chain = " ∧ ".join(f"step{i} < step{(i+1)%n}" for i in range(n))
        sample = " ∧ ".join(f"({i} : Nat) < {i+1}" for i in range(n-1))
        code.append(f"""-- Hypothetical strict order on {" → ".join(ring)}
theorem citationOrder{count} ({params} : Nat) : ¬ ({chain}) := by omega
theorem citationOpen{count} : {sample} := by decide +kernel""")
    return count


def run(drafts, packets, parsed, payload, code):
    edges = graph(drafts, packets, payload)
    groups, group = components(edges)
    rows = {k:dict(rank=group[k], out=targets) for k,targets in edges.items()}
    count = verify_graph(edges, groups, group, rows, code)
    multi = [g for g in groups if len(g)>1]
    summary = dict(priorityEdges=priority_graph(payload,rows,code), priorityCycles=0,
                   rules=len(rows), edges=sum(map(len,edges.values())),
                   crossEdges=sum(a.split("L")[0]!=b.split("L")[0] for a in edges for b in edges[a]),
                   components=len(groups), cyclicGroups=count, cyclicRules=sum(map(len,multi)),
                   crossGroups=sum(len({k.split("L")[0] for k in g})>1 for g in multi),
                   largest=max(map(len,multi),default=0))
    return dict(summary=summary, rows=rows, findings=examples(parsed, rows, code))


def priority_graph(payload, rows, code):
    """Project all explicit priority edges onto drafts, forgetting issue names.

    This over-approximates dependencies, since a cycle could mix issues. Absence
    of cycles on this larger graph also excludes a cycle within a single issue.
    """
    edges = {k:[] for k in rows}
    for edge in payload["links"]:
        if edge["basis"] in ("statutory","case","express"):
            edges[edge["loser"]].append(edge["winner"])
    groups, rank = components(edges)
    require(len(groups)==len(rows), "Priority cycles require separate issue-level review")
    pairs = []
    s = z3.Solver()
    for a,targets in edges.items():
        rows[a]["priorityRank"] = rank[a]
        if targets:
            rows[a]["priorityTo"] = sorted(targets)
        for b in targets:
            x,y = z3.Int("rank_"+a), z3.Int("rank_"+b)
            s.add(x == rank[a], y == rank[b], x < y)
            pairs.append((rank[a],rank[b]))
    require(s.check() == z3.sat, "Precedence order invalid")
    for i in range(0,len(pairs),50):
        name = f"precedenceRank{i//50}"
        code.append(f"theorem {name} : ({pairs[i:i+50]} : List (Nat × Nat)).all "
                    "(fun e => decide (e.1 < e.2)) = true := by decide +kernel")
    return len(pairs)


def examples(parsed, rows, code):
    # Same surviving spouse, both base entitlements, no other exclusion. Compare
    # the bare predicates with the completed choice, not pre-election delay.
    a,da,support = parsed["R3073764L277"]
    b,db,insurance = parsed["R3103918L2961"]
    choose = b["choseOtherGrant"]
    s = z3.Solver()
    s.add(*da,*db,a["deceasedReceivedBenefit"],a["spouseAtDeath"],b["qualifyingPension"],
          b["claimantWasSpouse"],b["spouseExists"],z3.Not(b["claimantIsChild"]),
          z3.Not(b["otherArrangement"]))
    paid = z3.And(support,choose)
    require(s.check(support,insurance)==z3.sat and s.check(paid==insurance)==z3.unsat
            and s.check(paid)==z3.sat and s.check(insurance)==z3.sat,"Grant election control changed")

    # The venue rule cites §3(אא), while the exemption draft quotes §3(א).
    a,da,venue = parsed["R2992506L171"]
    b,db,exemption = parsed["R3020664L50"]
    age = b["childAge"]
    s = z3.Solver()
    s.add(*da,*db,a["recognisedInstitution"],z3.Not(a["officialInstitution"]),a["willStudyThere"],
          z3.Not(a["gradesNineToTwelve"]),z3.Not(a["otherArrangement"]),
          b["otherParentRegistered"],b["isParentOfChild"])
    require(s.check(venue,exemption,age==5)==z3.sat and
            s.check(venue,exemption,z3.Implies(a["compulsoryRegistration"],age>=6))==z3.unsat
            and s.check(z3.Not(venue),exemption,age==5)==z3.sat and
            s.check(venue,z3.Not(exemption),age==6)==z3.sat,"Registration control changed")

    # Direct covered employer. No exemption, no other violation, actual access
    # to a break is not refused. Only the facility breach is varied here.
    a,da,breach = parsed["R3104344L203"]
    b,db,remedy = parsed["R2934197L59"]
    c,dc,break_right = parsed["R2963236L161"]
    s = z3.Solver()
    s.add(*da,*db,*dc,a["directEmployer"],z3.Not(a["hostEnterprise"]),
          z3.Not(a["workerAtHostPremises"]),z3.Not(a["exemptByRegulations"]),
          z3.Not(a["excludedBy30"]),b["defendantIsCoveredEmployer"], b["listedBreakProvisionViolated"]==breach,
          c["coveredYouth"],c["duringWorkday"],c["needsRestroom"])
    require(s.check(z3.Or(z3.Not(break_right),remedy==a["toiletAvailable"]))==z3.unsat
            and s.check(remedy)==z3.sat and s.check(z3.Not(remedy))==z3.sat,"Break control changed")
    code.append("""
-- A completed grant election for a dual-eligible spouse, no separate exclusion.
-- Choosing social insurance still satisfies the bare §15(a) payee predicate.
theorem cycleGrantRaw :
    Draft.R3073764L277.supports true true = true ∧
    Draft.R3103918L2961.supports true true true false false false = true := by decide +kernel

theorem cycleGrantElection (chooseSupport : Bool) :
    ((Draft.R3073764L277.supports true true && chooseSupport) = true ↔
      Draft.R3103918L2961.supports true true true false chooseSupport false = false) := by
  cases chooseSupport <;> decide +kernel

-- At age 5 the venue flag is a false positive without the §3(אא) age condition.
theorem cycleRegistrationRaw :
    Draft.R2992506L171.supports true true false true false false = true ∧
    Draft.R3020664L50.supports 5 true true = true := by decide +kernel

theorem cycleRegistrationAge (age : Nat) (compulsory : Bool)
    (scope : compulsory = true → age ≥ 6) :
    ¬ (Draft.R2992506L171.supports compulsory true false true false false = true ∧
       Draft.R3020664L50.supports age true true = true) := by
  unfold Draft.R2992506L171.supports Draft.R3020664L50.supports
  grind

theorem cycleRegistrationControls :
    Draft.R2992506L171.supports false true false true false false = false ∧
    Draft.R3020664L50.supports 5 true true = true ∧
    Draft.R2992506L171.supports true true false true false false = true ∧
    Draft.R3020664L50.supports 6 true true = false := by decide +kernel

-- Only the modeled breach, not a discretionary award.
theorem cycleRestroom (available : Bool) :
    Draft.R2963236L161.supports true true true = true ∧
    Draft.R2934197L59.supports
      (Draft.R3104344L203.supports true false false available false false) true = (!available) := by
  cases available <;> decide +kernel
""")

    def finding(keys,title,title_he,reason,reason_he,proofs):
        loop = rows[keys[0]]["loop"]
        require(all(rows[k]["loop"]==loop for k in keys),"Reviewed citation loop changed")
        return dict(keys=keys,title=title,titleHe=title_he,reason=reason,reasonHe=reason_he,
                    proofs=[f"citationCycle{loop}",*proofs])

    return [
        finding(["R3073764L277","R3103918L2961"],
                "Two cross-references, one grant election","שתי הפניות הדדיות ובחירה במענק אחד",
                "Income Support §15(b) and National Insurance §310(e) point to each other. For the same spouse eligible under both laws with no other exclusion, the two draft predicates can both fire. Adding the completed election to the §15(a) payee test leaves exactly one grant selected. Neither grant must be paid first.",
                "סעיף 15(ב) לחוק הבטחת הכנסה וסעיף 310(ה) לחוק הביטוח הלאומי מפנים זה לזה. כשבן הזוג זכאי לשני המענקים ואין סייג אחר, שתי הטיוטות יכולות לחול יחד. הוספת הבחירה שבוצעה למבחן שבסעיף 15(א) משאירה מענק אחד בלבד. אין צורך לשלם אחד מהם תחילה.",
                ["cycleGrantRaw","cycleGrantElection"]),
        finding(["R2992506L171","R3020664L50"],
                "School registration points to another age group","ההפניה ברישום ללימודים נוגעת לגיל אחר",
                "State Education §20 points to Compulsory Education §3(אא), while the exemption draft covers §3(א). The bare predicates can overlap at age five if the older registration track is assumed. Restoring its minimum age of six removes that overlap. The checks concern registration venue and the other parent’s exemption only.",
                "סעיף 20 לחוק חינוך ממלכתי מפנה לסעיף 3(אא) לחוק לימוד חובה ואילו טיוטת הפטור נוגעת לסעיף 3(א). ללא תנאי הגיל ניתן להפעיל את שתי הטיוטות בגיל חמש. תנאי הגיל של שש ומעלה מונע זאת. הבדיקה מתייחסת רק למקום הרישום ולפטור של ההורה האחר.",
                ["cycleRegistrationRaw","cycleRegistrationAge","cycleRegistrationControls"]),
        finding(["R2934197L59","R3104344L203","R2963236L161"],
                "A remedy follows a breach","החלת הוראות הסעד בעקבות הפרה",
                "A covered young worker needing a restroom break retains the right in either case. For a covered direct employer with no exemption or other breach, the lack of suitable facilities triggers the §5א remedy framework. Providing them removes this ground. The reference back to the labour provisions does not require a prior award.",
                "נער הזקוק להפסקה לשימוש בשירותים זכאי לה בשני המצבים שנבדקו. אצל מעסיק ישיר שחלה עליו החובה, ללא פטור או הפרה אחרת, היעדר שירותים תקינים מפעיל את הוראות הסעד לפי סעיף 5א. כשיש שירותים מתאימים אין עילה זו. ההפניה בחזרה להוראות דיני העבודה אינה דורשת פסיקת פיצוי מראש.",
                ["cycleRestroom"])
    ]
