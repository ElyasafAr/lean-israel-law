"""Local case comparison. Candidate snapshots and lawyer responses never edit a rule."""
import json
from contextlib import closing
import sqlite3

from . import ROOT, discovery, gantz, opinions, receipts, rolling
from .service import require
from .validation import lean

DATA = ROOT / "case_law/gantz-series.json"
CORE = ROOT / "tools/TreatmentSeries.lean"
STEPS = {"keep", "knowledge", "inquiry", "estoppel"}
ACTIONS = ("agree", "revise", "defer")

# Expected answers are independent of the Lean implementation. Each step is
# checked against the same test suite, including cases not selected for display.
# (Lean fixed inputs, statutory support, initial Gantz result, later overrides)
BRANCH = ("deal := { ordinary with secondActedInGoodFaith := false }, "
          "freeOfDisqualifyingKnowledge := .no, estoppelInScope := .yes, "
          "attributableRepresentation := .yes, reasonableReliance := .yes, detrimentalChange := ")
TESTS = {
    "ordinary": ("", False, "barSupported", {}),
    "creditor": ("deal := { ordinary with conflictingUndertakingToAnother := false }", False, "outsideSlice", {}),
    "registered": ("deal := { ordinary with secondRegistered := true }", True, "outsideSlice", {}),
    "gift": ("deal := { ordinary with secondGaveConsideration := false }", False, "outsideSlice", {}),
    "knowledge": ("freeOfDisqualifyingKnowledge := .no", False, "barSupported", {"knowledge":"notEstablished"}),
    "knowledgeOpen": ("freeOfDisqualifyingKnowledge := .unknown", False, "barSupported", {"knowledge":"needsFinding"}),
    "inadequate": ("inquiryAdequate := .no", False, "barSupported", {"inquiry":"notEstablished"}),
    "inquiryOpen": ("inquiryAdequate := .unknown", False, "barSupported", {"inquiry":"needsFinding"}),
    "causation": ("record := { findings with causedConflictWithoutSecondFault := .no }", False, "notEstablished", {}),
    "noPossession": ("record := withoutPossession", False, "notEstablished", {}),
    "reliance": (BRANCH+".yes", False, "outsideSlice", {"estoppel":"consider"}),
    "noChange": (BRANCH+".no", False, "outsideSlice", {"estoppel":"unsupported"}),
    "relianceOpen": (BRANCH+".unknown", False, "outsideSlice", {"estoppel":"incomplete"}),
}


def sources(path):
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        result = {}
        for row in discovery.records(db, opinions.KEY, opinions.SOURCE, 'ע"א 2643/97'):
            if row["source"] != discovery.ARCHIVE or not row["analysis"]:
                continue
            if row["analysis"].get("later", {}).get('ע"א 2643/97') != "applies":
                continue
            for label in row["dockets"]:
                if label.startswith('ע"א '):
                    result[(label.split()[-1], row["day"])] = row["fingerprint"]
        return result


def build(service, items, index):
    program = gantz.compile_candidate(service)[0] + rolling.template() + "\n"
    lines = [CORE.read_text(), "open TreatmentSeries"]
    steps, snapshots, ids = [], [], []
    for name, (args, *_) in TESTS.items():
        lines.append(f"def sample_{name} : Facts := {{ {args} }}")
    for number in range(len(items)+1):
        if number:
            item = items[number-1]
            step = item["step"]
            require(step in STEPS and item["case"] not in ids, "Invalid review set.", 409)
            require(not ids or items[number-2]["date"] < item["date"], "Review chronology.", 409)
            require((item["case"],item["date"]) in index, "Source unavailable.", 409)
            ids.append(item["case"])
            steps.append(step)
        path = "[]" if not steps else f"version{number-1} ++ [.{steps[-1]}]"
        lines.append(f"def version{number} : List Step := {path}")
        answers = {}
        for name, (_, priority, initial, changes) in TESTS.items():
            bar = initial
            branch = "unmodeled"
            for op in steps:
                if op == "estoppel":
                    branch = changes.get(op, "outside")
                else:
                    bar = changes.get(op, bar)
            answers[name] = dict(priority=priority,bar=bar,branch=branch)
            lines.append(f"example : run sample_{name} version{number} = "
                         f"(⟨{str(priority).lower()}, .{bar}⟩, .{branch}) := by decide +kernel")
        snapshots.append(answers)
    source = program + "\n".join(lines) + "\n"
    return source, snapshots


def prepare(service):
    index = sources(service.discovery_index)
    items = json.loads(DATA.read_text(encoding="utf-8"))
    source, snapshots = build(service,items,index)
    if lean(source):
        raise ValueError("A proposed case comparison failed Lean.")
    pins = {(r["case"],r["date"]):index[(r["case"],r["date"])] for r in items}
    inputs = [source, items, list(pins.values()), opinions.SOURCE, opinions.DRAFT]
    digest = receipts.content("series", [*inputs, snapshots])
    previous = receipts.legacy("series", inputs)
    for i,item in enumerate(items):
        item["examples"] = [dict(test=test, before=snapshots[i][test], after=snapshots[i+1][test])
                            for test in item["tests"]]
        item["url"] = "https://psikan.com/rulings/עא-" + item["case"].replace("/", "-")
    with service.transaction() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS series_reviews(
          owner INTEGER, digest TEXT, docket TEXT, answer TEXT, note TEXT,
          version INTEGER, updated INTEGER, PRIMARY KEY(owner,digest,docket))""")
        # Move only reviews for this verified set of sources and examples.
        db.execute("UPDATE OR IGNORE series_reviews SET digest=? WHERE digest=?", (digest, previous))
    return dict(digest=digest,items=items,checks=len(snapshots)*len(TESTS),
                pins=pins,source=source,baseline=opinions.context(service))


def route(service, owner, data=None, staff=False):
    series = getattr(service, "series", None)
    require(series, "Comparison is unavailable.", 409)
    opinions.context(service)
    current = sources(service.discovery_index)
    require(all(current.get(key)==pin for key,pin in series["pins"].items()), "Recheck the sources.", 409)
    digest = series["digest"]
    with service.transaction() as db:
        if staff:
            require(db.execute("SELECT 1 FROM opinion_staff WHERE owner=?", (owner,)).fetchone(),
                    "Reviewer access required.",403)
            require(data is None, "Read only.",403)
        if data is not None:
            required = {"digest","case","answer","note","version"}
            require(isinstance(data,dict) and set(data)==required and type(data["version"]) is int,
                    "Check review fields.")
            require(data["digest"] == digest,"Recheck this version.",409)
            case, answer = data["case"], data["answer"]
            require(case in [r["case"] for r in series["items"]] and answer in (*ACTIONS,"withdraw"),
                    "Check this answer.")
            note = opinions.clean(data,"note",3000,answer=="revise")
            key = (owner,digest,case)
            where = " WHERE owner=? AND digest=? AND docket=?"
            prior = db.execute("SELECT version FROM series_reviews"+where,key).fetchone()
            version = prior[0] if prior else 0
            require(version==data["version"],"Reopen this case.",409)
            if answer == "withdraw":
                require(prior, "No review to withdraw.", 409)
                db.execute("DELETE FROM series_reviews"+where,key)
            else:
                db.execute("INSERT OR REPLACE INTO series_reviews VALUES(?,?,?,?,?,?,?)",
                           (*key,answer,note,version+1,int(service.now())))
        rows = db.execute("SELECT docket,answer,note,version FROM series_reviews WHERE digest=?"+
                          ("" if staff else " AND owner=?")+" ORDER BY updated DESC",
                          (digest,) if staff else (digest,owner)).fetchall()
    return dict(digest=digest, items=series["items"],checks=series["checks"], baseline=series["baseline"],
                reviews=[dict(case=k,answer=a,note=n,version=v) for k,a,n,v in rows])


if __name__ == "__main__":
    from types import SimpleNamespace
    import contribute
    service = SimpleNamespace(queue=contribute.inventory())
    items = json.loads(DATA.read_text())
    program, _ = build(service,items,sources(discovery.DEFAULT))
    print(program, end="")
