"""Local discovery → evidence-backed hypotheses → kernel-checked comparisons."""
import argparse
import json
import os
from pathlib import Path
from types import SimpleNamespace

from . import ROOT, auto_read, auto_chain, discovery, layers, local_ai, receipts, rolling, ruling_ai
from .service import require
import contribute


def setup(db):
    db.executescript("""
      CREATE TABLE IF NOT EXISTS auto_plans (
        doc TEXT, section TEXT, cited TEXT, pin TEXT, plan TEXT,
        PRIMARY KEY(doc,section,cited),
        FOREIGN KEY(doc,section) REFERENCES hits(doc,section) ON DELETE CASCADE);
      CREATE TABLE IF NOT EXISTS auto_checks (
        section TEXT, cited TEXT, digest TEXT, verified TEXT,
        PRIMARY KEY(section,cited));
    """)


def group(db, service, section, cited):
    info, draft = layers.read(service,section)
    ctx = auto_read.context(info,cited)
    require(not cited or ctx["target"] != info["effect"],"Unknown prior ground.",409)
    rows = sorted(auto_read.candidates(db,info,cited),
                  key=lambda r:(r["day"] or "9999",r["key"]))
    sources = receipts.discovery_sources(Path(__file__).read_text(), Path(ruling_ai.__file__).read_text())
    engine = rolling.digest([ctx,info,local_ai.REVISION,*sources,Path(auto_read.__file__).read_text(),
                             Path(auto_chain.__file__).read_text(),auto_chain.CORE.read_text(),
                             (ROOT/"tools/Gantz.lean").read_text() if cited==auto_read.GANTZ else ""])
    for r in rows:
        r["pin"] = rolling.digest([engine,r["key"],r["fingerprint"],r["day"],r["court"],
                                   r["dockets"],r["offset"],r["excerpt"],r["analysis"]])
    return info,draft,ctx,rows


def plans(items, changes):
    # Recompute duplicates on every replay. A repeated condition must become
    # active if the earlier instance is removed or replaced.
    seen = {}
    polarity = {}
    out = []
    for i,item in enumerate(items):
        p = dict(changes.get(item["id"],item["plan"]))
        if p["condition"]:
            key = (p["effect"],discovery.normalize(p["condition"]),p.get("result",""))
            if key[0] in ("require","exclude"):
                if key[1] in polarity and polarity[key[1]]!=key[0]:
                    if changes:
                        raise ruling_ai.Clarify("conflicting conditions")
                    p.update(effect="unclear",condition="")
                else:
                    polarity[key[1]] = key[0]
            if key in seen:
                p.update(effect="keep",repeat=seen[key])
            else:
                seen[key] = i
        out.append(p)
    return out


def load(db, rows, section, cited):
    items = []
    for r in rows:
        row = db.execute("SELECT plan FROM auto_plans WHERE doc=? AND section=? AND cited=? AND pin=?",
                         (r["key"],section,cited,r["pin"])).fetchone()
        if not row:
            return None
        items.append(dict(id=r["pin"],case=r["dockets"][0],date=r["day"],court=r["court"],
                          plan=json.loads(row[0])))
    return items


def generate_group(db,service,section,cited,generate,archive=None,public=None):
    setup(db)
    info,draft,ctx,rows = group(db,service,section,cited)
    if not rows:
        return None
    todo = [r for r in rows if not load(db,[r],section,cited)]
    texts = auto_read.bodies(todo,archive or discovery.DEFAULT.with_name("cases.parquet"))
    for r in todo:
        body = texts.get(r["fingerprint"]) or (public or {}).get(r["fingerprint"])
        passages = auto_read.extracts(r,ctx,body)
        plan = auto_read.interpret(ctx,passages,generate)
        if not r["day"]:
            plan.update(effect="unclear",condition="")
        with db:
            db.execute("INSERT OR REPLACE INTO auto_plans VALUES(?,?,?,?,?)",
                       (r["key"],section,cited,r["pin"],json.dumps(plan,ensure_ascii=False)))
        print(r["dockets"][0],plan["effect"],flush=True)
    items = load(db,rows,section,cited)
    identity = rolling.digest(items)
    if not db.execute("SELECT 1 FROM auto_checks WHERE section=? AND cited=? AND digest=?",
                      (section,cited,identity)).fetchone():
        result = auto_chain.verify(service,info,draft,cited,plans(items,{}))
        with db:
            db.execute("INSERT OR REPLACE INTO auto_checks VALUES(?,?,?,?)",
                       (section,cited,identity,json.dumps(result)))
    return snapshot(db,service,section,cited)


def snapshot(db,service,section,cited):
    require(db.execute("SELECT 1 FROM sqlite_master WHERE name='auto_checks'").fetchone(),
            "Run discovery first.",409)
    info,draft,ctx,rows = group(db,service,section,cited)
    items = load(db,rows,section,cited)
    require(items,"Discovery has changed. Rerun screening.",409)
    digest = rolling.digest(items)
    check = db.execute("SELECT verified FROM auto_checks WHERE section=? AND cited=? AND digest=?",
                       (section,cited,digest)).fetchone()
    require(check,"Recheck the examples.",409)
    return info,draft,ctx,items,digest,json.loads(check[0])


def screen(db,queue,section,generate,cited="",archive=None,public=None):
    """A section run covers all screened hits and any screened parent groups."""
    service = SimpleNamespace(queue=queue)
    parents = {discovery.normalize(cited)}
    if not cited:
        for row in discovery.records(db,section,queue[section]["source"]):
            parents.update(name for name,role in (row["analysis"] or {}).get("later",{}).items()
                           if role in ("applies","limits"))
    for parent in sorted(parents):
        result = generate_group(db,service,section,parent,generate,archive,public)
        if result:
            print(section,parent,len(result[3]),"decisions,",result[5]["checks"],"checked outcomes")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--section",required=True)
    parser.add_argument("--cites",default="")
    parser.add_argument("--batch",action="store_true")
    parser.add_argument("--lean",action="store_true",help="Write checked source to build/AutoOverlay.lean")
    args = parser.parse_args()
    service = SimpleNamespace(queue=contribute.inventory())
    db = discovery.connect(discovery.DEFAULT)
    cited = discovery.normalize(args.cites)
    generate = discovery.batch_model() if args.batch else local_ai.infer
    s = generate_group(db,service,args.section,cited,generate)
    if s:
        info,draft,ctx,items,digest,run = s
        proposed = plans(items,{})
        print(len(items),"decisions,",run["checks"],"checked outcomes",digest[:12])
        if args.lean:
            code,_ = auto_chain.build(service,info,draft,cited,proposed)
            assert run["program"] == rolling.digest(code)
            (ROOT/"build").mkdir(exist_ok=True)
            (ROOT/"build/AutoOverlay.lean").write_text(code)
    db.close()


if __name__=="__main__":
    main()
