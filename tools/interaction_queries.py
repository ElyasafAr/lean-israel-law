"""Symbolic cross-draft queries with explicit shared meanings and control queries."""
import z3
from discovery_solver import translate
from validation import require


def symbolic(drafts, bindings):
    out = []

    def predicate(alias, *args):
        key, signature = bindings[alias]
        fields = signature.split()
        facts = drafts[key]["facts"]
        require(set(fields)==set(facts) and len(fields)==len(args), "Check mapping for "+alias)
        symbols = {}
        for name,value in zip(fields,args):
            if type(value) is bool:
                value = z3.BoolVal(value)
            require((facts[name]=="Bool" and z3.is_bool(value)) or
                    (facts[name]=="Nat" and z3.is_int(value)), "Type mismatch in "+alias)
            symbols[name] = value
        return translate(drafts[key]["when"],facts,symbols)

    def query(label, variables, expected, *conditions):
        solver = z3.Solver()
        solver.set(timeout=5000)
        solver.add(*(v>=0 for v in variables if z3.is_int(v)), *conditions)
        status = solver.check()
        require(str(status)==expected, f"{label} gave {status}, expected {expected}")
        record = dict(query=label,status=expected)
        if status == z3.sat:
            model = solver.model()
            record["model"] = {str(v): z3.is_true(model.eval(v,model_completion=True))
                               if z3.is_bool(v) else model.eval(v,model_completion=True).as_long()
                               for v in variables}
        out.append(record)
        return record

    # Ordinary sale. Tie §12 to the same defect established under §11.
    buyer, seller, constructive, disclosed, immediate = z3.Bools(
        "buyerKnew sellerKnew shouldHaveKnown disclosed immediateNotice")
    defect = predicate("defect",True,False,False,False,False,True)
    bar = predicate("buyerBar",buyer,defect,False,False)
    allow = predicate("sellerOmission",seller,constructive,defect,disclosed,immediate)
    people = [buyer,seller,constructive,disclosed,immediate]
    query("Sale 12 and 16 both support their effects",people,"sat",bar,allow,seller,constructive)
    query("Sale 12 and 16 overlap despite disclosure",people,"unsat",bar,allow,disclosed)
    late = predicate("lateNotice",True,False,False,
                     z3.And(z3.Or(seller,constructive),z3.Not(disclosed)),immediate,False,False)
    query("Sale 14 bar survives the same 16 concealment",people,"unsat",late,allow)
    # This is explicitly a hypothesis about composing two source effects,
    # not an assertion that the law treats both effects as final.
    result = z3.Bool("mayRely")
    s = z3.Solver()
    for name, cond in [("buyer_bar_fires",bar),("seller_omission_fires",allow),
                       ("bar_as_final",z3.Implies(bar,z3.Not(result))),
                       ("permission_as_final",z3.Implies(allow,result))]:
        s.assert_and_track(cond,name)
    require(s.check()==z3.unsat,"Expected opposing consequences")
    out.append(dict(query="Single final reliance decision under both unconditional readings",
                    status="unsat",core=sorted(str(x) for x in s.unsat_core())))

    month = z3.Int("month")
    knows,consent,signed,delivered,within = z3.Bools("known consent signed delivered within")
    facts = [month,knows,consent,signed,delivered,within]
    ban = predicate("workBan",*facts)
    bundle = z3.And(consent,signed,within)
    test = predicate("conduct",month,knows,True,bundle)
    fixed = predicate("conduct",month,knows,True,z3.And(bundle,delivered))
    query("Employment 10 and 14 diverge with the three-part flag",facts,"sat",
          month<=9,ban!=test)
    query("Divergence outside missing delivery with all other conditions met",facts,"unsat",
          (ban!=test)!=z3.And(month>=5,knows,bundle,z3.Not(delivered)))
    query("Divergence with delivery included in the flag",facts,"unsat",ban!=fixed)

    days, term, years = z3.Ints("workedDays writtenTerm years")
    exempt = predicate("lengthExcluded",True,True,True,years,days)
    alternate = predicate("compensation",True,False,days,years,term>74,True)
    query("Leave 4 and 15 diverge when work ends one day early",[days,term,years],"sat",
          years==1,term==days+1,exempt,z3.Not(alternate))
    query("Same leave gap on terms of at most 74 days",[days,term,years],"unsat",
          years==1,term<=74,exempt,z3.Not(alternate))

    day = z3.Int("daysSinceChange")
    price = predicate("priceBar",True,True,True,False)
    exception = predicate("taxDisplay",True,True,True,day)
    query("Price quotation bar and display exception at the last possible day",[day],"sat",
          price,exception,z3.Not(predicate("taxDisplay",True,True,True,day+1)))

    tariff,fee,cap = z3.Ints("tariff charged agreed")
    high = predicate("aboveTariff",True,False,fee,tariff,True,False)
    breach = predicate("aboveAgreement",True,True,True,cap,tariff,fee,False)
    query("Fee meets tariff but exceeds agreement",[cap,fee,tariff],"sat",cap>0,
          z3.Not(high),breach)
    query("Fee at or below negotiated amount breaches the lower-price test",
          [cap,fee,tariff],"unsat",fee<=cap,breach)

    n,m = z3.Ints("noticeTime misuseTime")
    f,g = z3.Bools("payerFraud fraudulentIntent")
    shield = predicate("afterNotice",True,n,m,f)
    liable = predicate("payerLiable",True,True,g,False)
    query("Two independent fraud labels without a link",[n,m,f,g],"sat",shield,liable)
    query("Same fraud determination for one misuse",[n,m,f,g],"unsat",shield,liable,f==g)

    # Equal headcounts in two separate regulatory settings.
    people = z3.Int("headcount")
    different = predicate("ordinaryPanic",True,True,people) != predicate("assemblyPanic",True,True,people)
    query("Door threshold divergence",[people],"sat",different)
    query("Door divergence differs from exactly 100",[people],"unsat",different != (people == 100))

    day = z3.Int("paymentDay")
    timely = predicate("sanctionInTime",True,True,day)
    charges = predicate("sanctionLate",True,timely)
    query("First late day after a timely payment day",[day],"sat",day > 0,charges,
          predicate("sanctionInTime",True,True,day-1))
    query("Late charge trigger differs from day > 30",[day],"unsat",charges != (day > 30))

    grate, approved = z3.Bools("replacementGrate engineerApproval")
    query("Both drainage routes for one fixture",[grate,approved],"unsat",
          predicate("grateWork",True,grate),predicate("otherDrain",True,grate,approved))

    club, shared, hospital, planned = z3.Bools("club shared hospital planned")
    count = z3.Int("requiredFixtures")
    special = z3.Or(predicate("seniorClub",club,shared,people),predicate("hospitalFloor",hospital,planned))
    query("A linked ordinary toilet route survives a special rule",
          [club,shared,hospital,planned,people,count],"unsat",special,
          z3.Or(predicate("largePublic",True,z3.Not(special),people),
                predicate("singleToilet",True,special,count)))

    tied, interested = z3.Bools("tied coveredInterest")
    both = z3.And(predicate("tieBreak",True,tied),predicate("interestedMember",True,True,interested))
    query("Chair overlap differs from a tie with interest",[tied,interested],"unsat",
          both != z3.And(tied,interested))
    hearing, own = z3.Bools("rehearing ownWork")
    both = z3.And(predicate("amendmentFee",True,hearing),predicate("ownWork",True,own))
    query("Authority fee overlap differs from rehearing for own work",[hearing,own],"unsat",
          both != z3.And(hearing,own))
    return out
