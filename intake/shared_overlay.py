"""Opt-in proposals. Only adjudicated operations enter a versioned shared replay."""
import json
import secrets

from . import auto_review, automatic, auto_chain, discovery, opinions, rolling, ruling_ai
from .service import require

EMPTY = dict(effect="keep",condition="",result="")


def setup(db):
    db.executescript("""
      CREATE TABLE IF NOT EXISTS overlay_proposals(
        id TEXT PRIMARY KEY, digest TEXT, item TEXT, author INTEGER, parent INTEGER,
        plan TEXT, pinpoint TEXT, preview TEXT, state TEXT, created INTEGER);
      CREATE UNIQUE INDEX IF NOT EXISTS open_proposal ON overlay_proposals(digest,item,author)
        WHERE state='open';
      CREATE TABLE IF NOT EXISTS overlay_decisions(
        id INTEGER PRIMARY KEY, digest TEXT, item TEXT, reviewer INTEGER, parent INTEGER,
        revision INTEGER, selected TEXT, reason TEXT, snapshot TEXT, created INTEGER);
      CREATE INDEX IF NOT EXISTS overlay_history ON overlay_decisions(digest,id);
    """)


def invalidate(db,owner,digest,items):
    # Changing a private premise also cancels pending downstream submissions.
    db.executemany("""UPDATE overlay_proposals SET state='outdated'
                      WHERE digest=? AND author=? AND item=? AND state='open'""",
                   [(digest,owner,r["id"]) for r in items])


def head(db,digest):
    row = db.execute("""SELECT revision,snapshot FROM overlay_decisions
                        WHERE digest=? AND selected IS NOT NULL ORDER BY id DESC LIMIT 1""",
                     (digest,)).fetchone()
    return (row[0],json.loads(row[1])) if row else (0,dict(accepted={},run=None))


def pending(db,digest,key):
    return db.execute("""SELECT id,author,plan,pinpoint,preview FROM overlay_proposals
                         WHERE digest=? AND item=? AND state='open' ORDER BY rowid""",
                      (digest,key)).fetchall()


def signature(plan):
    return tuple(discovery.normalize(plan[k]) for k in ("effect","condition","result"))


def token(revision,rows):
    return rolling.digest([revision,[r[0] for r in rows]])


def staff_only(db,owner):
    require(db.execute("SELECT 1 FROM opinion_staff WHERE owner=?",(owner,)).fetchone(),
            "Reviewer access required.",403)


def confirmed(db,owner,digest,item,version):
    row = db.execute("SELECT version,state,payload FROM auto_reviews WHERE owner=? AND digest=?",
                     (owner,digest)).fetchone()
    require(row and type(version) is int and row[0]==version and row[1]=="ready",
            "Reopen the checked private version.",409)
    state = json.loads(row[2])
    key = item["id"]
    review = state["reviews"].get(key,{})
    require(item["date"] and review.get("answer")=="agree" and not review.get("stale"),
            "Confirm the current examples first.",409)
    source = state["changes"].get(key,item["plan"])
    require(source["effect"] in ("keep","require","exclude","separate","scope"),
            "Unresolved interpretation.",409)
    # Whitelist only the displayed operation. Do not copy the note, quote, or other corrections.
    return {k:source.get(k,"") for k in EMPTY}


def replay(service,info,draft,cited,items,accepted):
    proposed = {r["id"]:accepted.get(r["id"],{}).get("plan",EMPTY) for r in items}
    try:
        plans = automatic.plans(items,proposed)
        run = auto_chain.verify(service,info,draft,cited,plans)
    except (ruling_ai.Clarify,ValueError):
        require(False,"Shared replay failed or contains conflicting conditions.",409)
    return dict(accepted=accepted,plans=plans,run=run)


def summary(db,digest,items,owner,staff):
    if staff:
        staff_only(db,owner)
    rev,base = head(db,digest)
    for i,item in enumerate(items):
        key = item["id"]
        rows = pending(db,digest,key)
        active = base["accepted"].get(key)
        readings = {signature(json.loads(r[2])) for r in rows}
        if active:
            readings.add(signature(active["plan"]))
        item.update(active=active,disputed=len(readings)>1,count=len(rows),
                    ballot=token(rev,rows),proposals=[],past=[])
        if staff:
            item["eligible"] = all(r[1]!=owner for r in rows)
        for pid,author,plan,pin,preview in rows:
            if staff or author==owner:
                item["proposals"].append(dict(id=pid,plan=json.loads(plan),pinpoint=pin,
                                               preview=json.loads(preview)))
        if not staff:
            mine = db.execute("""SELECT state FROM overlay_proposals
                        WHERE digest=? AND item=? AND author=? ORDER BY rowid DESC LIMIT 1""",
                              (digest,key,owner)).fetchone()
            item["mine"] = mine[0] if mine else None
        if staff:
            for plan,pin,state in db.execute("""SELECT plan,pinpoint,state FROM overlay_proposals
                     WHERE digest=? AND item=? AND state IN ('adopted','alternative','retained')
                     ORDER BY rowid DESC""",(digest,key)):
                item["past"].append(dict(plan=json.loads(plan),pinpoint=pin,state=state))
        item["history"] = [dict(revision=v,adopted=bool(selected),reason=reason,created=at,
                                reading=json.loads(plan) if plan else None,pinpoint=pin)
                           for v,selected,reason,at,plan,pin in db.execute("""
            SELECT d.revision,d.selected,d.reason,d.created,p.plan,p.pinpoint
              FROM overlay_decisions d LEFT JOIN overlay_proposals p ON p.id=d.selected
             WHERE d.digest=? AND d.item=? ORDER BY d.id DESC""",(digest,key))]
    return dict(revision=rev,digest=digest,items=items,run=base["run"],plans=base.get("plans",[]))


def route(service,owner,section,cited,data=None,staff=False):
    require(len(cited)<=100,"Check citation.")
    cited = discovery.normalize(cited)
    info,draft,ctx,items,digest,_ = auto_review.read(service,section,cited)
    if data is None:
        with service.transaction() as db:
            return summary(db,digest,items,owner,staff)
    action = data.get("action")
    fields = {"action","digest","id","revision"}
    extra = {"preview":{"version"}, "submit":{"version","pinpoint","receipt","consent"},
             "retract":{"proposal"}, "resolve":{"ballot","selected","reason"}}
    require(isinstance(action,str) and action in extra and set(data)==fields|extra[action],
            "Invalid shared review.")
    require(staff==(action=="resolve"),"Wrong review role.",403)
    key = data["id"]
    i = next((n for n,r in enumerate(items) if r["id"]==key),None)
    require(i is not None and digest==data["digest"] and type(data["revision"]) is int,
            "Refresh the judgments.",409)
    with service.transaction() as db:
        rev,base = head(db,digest)
        require(rev==data["revision"],"Shared version changed.",409)
        rows = pending(db,digest,key)
        if action=="retract":
            result = db.execute("""UPDATE overlay_proposals SET state='withdrawn'
                WHERE id=? AND digest=? AND item=? AND author=? AND state='open'""",
                (opinions.clean(data,"proposal",32,True),digest,key,owner))
            require(result.rowcount==1,"No pending submission.",409)
            return dict(ok=True)
        if staff:
            staff_only(db,owner)
            require(rows and token(rev,rows)==data["ballot"],"Recheck the alternatives.",409)
            require(all(r[1]!=owner for r in rows),"Independent review required.",403)
            reason = opinions.clean(data,"reason",2000,True)
            chosen = data["selected"]
            match = next((r for r in rows if r[0]==chosen),None)
            require(chosen is None or match,"Choose an open alternative.")
            if match:
                plan,pin = json.loads(match[2]),match[3]
        else:
            plan = confirmed(db,owner,digest,items[i],data["version"])
            require(all(r[1]!=owner for r in rows),"Withdraw the pending proposal first.",409)
            pin = opinions.clean(data,"pinpoint",300,True) if action=="submit" else ""

    # No SQLite write lock during Lean verification. Recheck every binding before commit.
    if not staff or match:
        accepted = dict(base["accepted"])
        accepted[key] = dict(plan=plan,pinpoint=pin)
        snapshot = replay(service,info,draft,cited,items,accepted)
        run = snapshot["run"]
        receipt = rolling.digest([digest,key,rev,plan,run["program"]])
        preview = dict(receipt=receipt,checks=run["checks"],program=run["program"],
                       examples=run["frames"][i],effective=snapshot["plans"][i])
        if action=="preview":
            return dict(plan=plan,preview=preview)
        if staff:
            require(receipt==json.loads(match[4])["receipt"],"Replay changed.",409)
        else:
            require(data["consent"] is True and receipt==data["receipt"],"Review this preview.",409)

    require(auto_review.read(service,section,cited)[4]==digest,"Source changed.",409)
    with service.transaction() as db:
        require(head(db,digest)[0]==rev,"Shared version changed.",409)
        rows = pending(db,digest,key)
        now = int(service.now())
        if not staff:
            require(confirmed(db,owner,digest,items[i],data["version"])==plan and
                    all(r[1]!=owner for r in rows),"Private review changed.",409)
            db.execute("INSERT INTO overlay_proposals VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (secrets.token_hex(16),digest,key,owner,rev,json.dumps(plan),pin,
                        json.dumps(preview),"open",now))
        else:
            staff_only(db,owner)
            require(token(rev,rows)==data["ballot"],"The alternatives changed.",409)
            db.execute("""INSERT INTO overlay_decisions
                (digest,item,reviewer,parent,revision,selected,reason,snapshot,created)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (digest,key,owner,rev,rev+int(bool(match)),chosen,reason,
                 json.dumps(snapshot) if match else None,now))
            for pid,*_ in rows:
                outcome = "retained" if not match else "adopted" if pid==chosen else "alternative"
                db.execute("UPDATE overlay_proposals SET state=? WHERE id=?",(outcome,pid))
            if match:
                # Never silently reuse a contributor's consent on a different shared base.
                db.execute("UPDATE overlay_proposals SET state='outdated' WHERE digest=? AND state='open'",
                           (digest,))
    return dict(ok=True)
