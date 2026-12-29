"""Private correction and replay. Shared submission requires a separate, explicit action."""
from contextlib import closing
import json
import logging
import sqlite3
import threading
import time

from . import auto_chain, auto_read, automatic, discovery, opinions, ruling_ai
from .service import require


def setup(service):
    from . import shared_overlay
    with service.transaction() as db:
        shared_overlay.setup(db)
        db.execute("""CREATE TABLE IF NOT EXISTS auto_reviews(
          owner INTEGER, digest TEXT, section TEXT, cited TEXT, version INTEGER,
          state TEXT, payload TEXT, PRIMARY KEY(owner,digest))""")
    service.auto_review = True


def read(service,section,cited):
    if hasattr(service,"hosted_series"):
        from copy import deepcopy
        require(section==opinions.KEY and cited==auto_read.GANTZ,"Unknown public review.",404)
        return deepcopy(service.hosted_series)
    path = service.discovery_index.resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(path,uri=True)) as db:
        db.execute("BEGIN")
        return automatic.snapshot(db,service,section,cited)


def route(service,owner,section,cited,data=None):
    require(len(cited)<=100,"Check citation.")
    cited = discovery.normalize(cited)
    info,_,ctx,items,digest,baseline = read(service,section,cited)
    with service.transaction() as db:
        row = db.execute("SELECT version,state,payload FROM auto_reviews WHERE owner=? AND digest=?",
                         (owner,digest)).fetchone()
        version,status,payload = row if row else (0,"ready","{}")
        state = json.loads(payload)
        reviews = state.setdefault("reviews",{})
        changes = state.setdefault("changes",{})
        if data is not None:
            fields = {"id","digest","answer","note","version"}
            change = None
            if hasattr(service,"hosted_series") and data.get("answer")=="revise":
                from . import hosted
                if "change" in data:
                    fields.add("change")
                    try:
                        change = hosted.correction(data["change"])
                    except ruling_ai.Clarify:
                        require(False, "Invalid correction.")
                else:
                    require(getattr(service, "section_ai", False), "Choose an effect.")
                    require(isinstance(data.get("note"), str) and any(
                        "א" <= c <= "ת" for c in data["note"]), "Paste a Hebrew opinion.")
            require(set(data)==fields and type(data["version"]) is int,
                    "Invalid review.")
            require(status!="checking" and data["digest"]==digest and data["version"]==version,
                    "Reopen the current version.",409)
            key,answer = data["id"],data["answer"]
            require(key in [i["id"] for i in items] and answer in ("agree","defer","revise","withdraw"),
                    "Invalid judgment or response.")
            note = opinions.clean(data,"note",3000,answer=="revise" and change is None)
            require(answer!="withdraw" or key in reviews or key in changes,"No response to remove.")
            if answer!="agree":
                from . import shared_overlay
                index = next(i for i,x in enumerate(items) if x["id"]==key)
                boundary = len(items) if answer=="revise" or (answer=="withdraw" and key in changes) else index+1
                shared_overlay.invalidate(db,owner,digest,items[index:boundary])
            if answer=="revise" or (answer=="withdraw" and key in changes):
                state["pending"] = dict(id=key,answer=answer,note=note,change=change)
                status = "checking"
            else:
                if answer=="withdraw":
                    reviews.pop(key,None)
                else:
                    reviews[key] = dict(answer=answer,note=note)
                state.pop("pending",None)
                status = "ready"
            version += 1
            db.execute("INSERT OR IGNORE INTO review_accounts VALUES(?)",(owner,))
            db.execute("INSERT OR REPLACE INTO auto_reviews VALUES(?,?,?,?,?,?,?)",
                       (owner,digest,section,cited,version,status,json.dumps(state,ensure_ascii=False)))
    run = state.get("run",baseline)
    for item,plan,examples in zip(items,automatic.plans(items,changes),run["frames"]):
        item.update(current=plan,examples=examples,review=reviews.get(item["id"]),
                    corrected=item["id"] in changes)
    return dict(hosted=hasattr(service,"hosted_series"),sectionAI=bool(getattr(service,"section_ai",False)),items=items,status=status,version=version,digest=digest,context=ctx,
                checks=run["checks"],program=run["program"],pending=state.get("pending"),
                sourceUrl=info["sourceUrl"],witnesses=run["witnesses"],
                gantz=section==opinions.KEY and cited==auto_read.GANTZ,
                replay=state.get("replay"))


def work(service, generate=None):
    with service.transaction() as db:
        job = db.execute("""SELECT owner,digest,section,cited,version,payload FROM auto_reviews
                            WHERE state='checking' ORDER BY rowid LIMIT 1""").fetchone()
    if not job:
        return False
    owner,digest,section,cited,version,payload = job
    state = json.loads(payload)
    pending = state["pending"]
    key = pending["id"]
    try:
        info,draft,ctx,items,current,_ = read(service,section,cited)
        require(current==digest,"Source changed.",409)
        offset = next(i for i,r in enumerate(items) if r["id"]==key)
        changes = dict(state["changes"])
        reviews = state["reviews"]
        require(items[offset]["date"],"Missing date.",409)
        if pending["answer"]=="withdraw":
            changes.pop(key)
        elif hasattr(service,"hosted_series") and pending.get("change") is not None:
            from . import hosted
            changes[key] = hosted.correction(pending["change"])
        else:
            kwargs = {"generate":generate} if generate else {}
            changes[key] = auto_read.correct(ctx,items[offset]["plan"],pending["note"],**kwargs)
        run = auto_chain.verify(service,info,draft,cited,automatic.plans(items,changes))
        require(read(service,section,cited)[4]==digest,"Source changed.",409)
        if pending["answer"]=="withdraw":
            reviews.pop(key,None)
        else:
            reviews[key] = dict(answer="revise",note=pending["note"])
        for item in items[offset+1:]:
            if item["id"] in reviews:
                reviews[item["id"]]["stale"] = True
        state.update(changes=changes,run=run,replay=dict(start=offset,count=len(items)-offset-1))
        del state["pending"]
        payload = json.dumps(state,ensure_ascii=False)
        status = "ready"
    except (ruling_ai.Clarify, json.JSONDecodeError):
        status = "clarify"
    except Exception as exc:
        logging.warning("Private overlay check failed (%s)",type(exc).__name__)
        status = "failed"
    with service.transaction() as db:
        db.execute("""UPDATE auto_reviews SET state=?,payload=?,version=version+1
                      WHERE owner=? AND digest=? AND version=? AND state='checking'""",
                   (status,payload,owner,digest,version))
    return True


def start(service):
    setup(service)
    def loop():
        while True:
            try:
                if not work(service):
                    time.sleep(1)
            except Exception as exc:
                logging.warning("Overlay queue unavailable (%s)",type(exc).__name__)
                time.sleep(5)
    threading.Thread(target=loop,name="auto-review",daemon=True).start()
