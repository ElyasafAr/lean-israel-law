"""Private, draft-bound legal hypotheses. Prose labels findings and never becomes Lean."""
from datetime import date
import hashlib
import json
import logging
import re
import threading
import time

import contribute
from rule_drafts import compile_rule
from . import ROOT, gantz_ai, ruling_ai, local_ai, precedents, provisions
from .service import require
from .validation import lean

EFFECTS = ("require", "exclude", "separate", "note")


def catalog(service):
    keys = {path.stem for path in contribute.DRAFTS.glob("*.json")}
    return [(key, packet["title"].casefold(), packet["label"].casefold(),
             packet["text"].splitlines()[0].lstrip("@ "))
            for key, packet in service.queue.items() if key in keys]


def heading(text):
    return re.sub(r'\s*\(תיקו(?:ן|נים):.*$', '', text).strip()[:150]


def section_details(service, key):
    info, _ = read(service, key)
    lines = service.queue[key]["text"].splitlines()
    # Show the source context separately from the exact quote pinned by the compiler.
    # Keep the list under a definition together when the quote stops before its items.
    excerpt = [info["quote"]]
    for i, line in enumerate(lines):
        if info["quote"] in line and line.strip().endswith(":"):
            children = []
            for following in lines[i+1:]:
                if not following.startswith("::"):
                    break
                children.append(following.lstrip(": "))
            if children and len(children) <= 12 and sum(map(len, children)) <= 1200:
                excerpt = [line.lstrip(":- ")] + children
            break
    return dict(info, heading=heading(lines[0].lstrip("@ ")), excerpt=excerpt)


def search(service, query, section, offset, law=""):
    require(len(query) <= 100 and len(section) <= 30 and offset.isdecimal() and len(offset) <= 6,
            "Check search fields.")
    require(not law or law in service.queue, "Unknown law.", 404)
    scope = service.queue[law]["title"] if law else None
    terms = query.casefold().split()
    # A search for a law can also surface regulations on the same subject.
    subject = terms[1:] if terms[:1] == ["חוק"] and len(terms) > 1 else []
    label = re.sub(r"^(?:סעיף|תקנה|§)\s*", "", section.strip().casefold())
    groups = {}
    for key, title, number, line in service.sections:
        name = service.queue[key]["title"]
        if (scope and name != scope) or (label and number != label):
            continue
        if all(word in title for word in terms):
            rank = 0
        elif subject and title.startswith("תקנות ") and all(word in title for word in subject):
            rank = 1
        elif all(word in title or word in key.casefold() or word in line.casefold() for word in terms):
            rank = 2
        else:
            continue
        group = groups.setdefault(name, dict(key=key, title=name, rank=rank, rows=[]))
        group["rows"].append(dict(key=key, title=name, heading=heading(line), label=number))
    ordered = sorted(groups.values(), key=lambda g: (g["rank"], g["title"]))
    matches = [row for g in ordered for row in g["rows"]]
    laws = [dict(key=g["key"], title=g["title"], count=len(g["rows"]),
                 match=("title", "related", "heading")[g["rank"]]) for g in ordered]
    start = int(offset)
    return dict(total=len(matches), items=matches[start:start+20], laws=laws)


def read(service, key):
    require(isinstance(key, str) and re.fullmatch(contribute.KEY, key) and key in service.queue,
            "Unknown section.", 404)
    path = contribute.DRAFTS / (key + ".json")
    require(path.is_file(), "No draft.", 409)
    raw = path.read_bytes()
    draft = json.loads(raw)
    packet = service.queue[key]
    require(draft["source"] == packet["source"] and draft["quote"] in packet["text"],
            "Source changed.", 409)
    info = dict(target=key, source=packet["source"], draft=hashlib.sha256(raw).hexdigest(),
                title=packet["title"], label=packet["label"], sourceUrl=packet["url"],
                quote=draft["quote"], effect=draft["effect"], limits=draft["limits"])
    return info, draft


def section_opinion(service, data, clean):
    require(getattr(service, "section_ai", False), "Opinion model unavailable.", 409)
    require(set(data) == {"track", "target", "source", "draft", "language", "opinion"}
            and data["language"] in ("he", "en"), "Check opinion fields.")
    info, _ = read(service, data["target"])
    require(all(data[k] == info[k] for k in ("source", "draft")), "Reload the section.", 409)
    text = clean(data, "opinion", 3000, True)
    require(re.search("[א-ת]", text), "Paste a Hebrew opinion.")
    return dict(data, opinion=text, title=info["title"], label=info["label"], position="infer",
                passage="", citation="", pins=[])


def validate(service, data, clean):
    fields = ("target", "track", "source", "draft", "language", "court", "case", "date",
              "citation", "position", "condition", "consequence", "opinion")
    automatic = data.get("position") == "infer"
    if automatic:
        if "sharePassage" in data:
            require(type(data["sharePassage"]) is bool, "Check sharing preference.")
            fields += ("sharePassage",)
        if "parent" in data:
            fields += ("parent",)
        require(getattr(service, "ruling_ai", False), "Local model unavailable.", 409)
        fields = tuple(k for k in fields if k not in ("condition", "consequence")) + ("passage", "reference")
    require(set(data) == set(fields) and data["language"] in ("he", "en")
            and (automatic or data["position"] in EFFECTS), "Check ruling fields.")
    info, _ = read(service, data["target"])
    require(all(info[k] == data[k] for k in ("source", "draft")), "Reload the section.", 409)
    record = dict(data, title=info["title"], label=info["label"], pins=[])
    for key, limit in (("court", 150), ("case", 100), ("date", 10), ("citation", 500),
                       ("condition", 600), ("consequence", 600), ("opinion", 5000)):
        if key in fields:
            record[key] = clean(data, key, limit, key not in ("condition", "consequence", "opinion"))
    try:
        day = date.fromisoformat(record["date"])
        require(day.isoformat() == record["date"] and day <= date.today(), "Check decision date.")
    except ValueError:
        require(False, "Check decision date.")
    if automatic:
        if "parent" in record:
            from . import rolling
            rolling.check(service, record)
        record["passage"] = clean(data, "passage", 8000)
        require(not record.get("sharePassage") or record["passage"], "Provide the public passage to share.")
        record["reference"] = clean(data, "reference", 800)
        require(not record["reference"] or re.fullmatch(r"https://[a-zA-Z0-9.-]+(?:/[^\s]*)?", record["reference"]),
                "Use a public HTTPS reference.")
        require(re.search("[א-ת]", record["passage"] + record["opinion"]), "Paste Hebrew text.")
        return record
    require(bool(record["condition"]) == (data["position"] != "note")
            and bool(record["consequence"]) == (data["position"] == "separate")
            and (record["condition"] or record["opinion"]), "Describe the relevant finding or note.")
    return record


# The findings have a legal meaning only in conjunction with the pinned opinion.
# A negative answer means this particular route does not establish the conclusion.
OPERATORS = {
    "require": "if original then finding else some false",
    "exclude": "if original then finding.map Bool.not else some false",
    "separate": "finding",
    "keep": "some original",
}


def candidate(service, record):
    if "relations" in record:
        return provisions.compare(service, record)
    key = record["source"].split(":")[0]
    info, draft = read(service, key)
    require(all(record[k] == info[k] for k in ("source", "draft")), "Stale draft.", 409)
    if record["position"] == "infer":
        if record.get("linksOnly"):
            return None, precedents.review_model(record)
        return ruling_ai.candidate(service, record, info, draft)
    effect = record.get("operation", record["position"])
    baseline = compile_rule(key, service.queue[key], draft)
    params = " ".join(f"(f{i} : {kind})" for i, kind in enumerate(draft["facts"].values()))
    args = " ".join(f"f{i}" for i in range(len(draft["facts"])))
    arg = "_finding" if effect == "keep" else "finding"
    lines = ["import Std", baseline, "namespace Proposed",
             f"def overlay {params} ({arg} : Option Bool) : Bool × Option Bool :=",
             f"  let original := Draft.{key}.supports {args}",
             f"  (original, {OPERATORS[effect]})",
             f"theorem preserved {params} (finding : Option Bool) :",
             f"    (overlay {args} finding).1 = Draft.{key}.supports {args} := rfl"]
    cases = []
    literal = {True: "some true", False: "some false", None: "none"}
    # Prefer a pair where a single input changes the statutory result.
    positive, negative = min(
        ((x["input"], y["input"]) for x in draft["examples"] if x["supports"]
         for y in draft["examples"] if not y["supports"]),
        key=lambda pair: sum(pair[0][k] != pair[1][k] for k in draft["facts"]))
    for supported, inputs in ((True, positive), (False, negative)):
        values = " ".join(str(inputs[k]).lower() for k in draft["facts"])
        for finding in ((None,) if effect == "keep" else (True, False, None)):
            result = supported if effect == "keep" else finding
            if effect not in ("separate", "keep"):
                if not supported:
                    result = False
                elif effect == "exclude" and finding is not None:
                    result = not finding
            lines.append(f"example : overlay {values} ({literal[finding]}) = "
                         f"({str(supported).lower()}, {literal[result]}) := by decide +kernel")
            cases.append(dict(original=supported, finding=finding, result=result))
    source = "\n".join([*lines, "end Proposed", ""])
    identity = [source, cases, {k: v for k, v in record.items() if k not in ("proposal", "confirmation")},
                (ROOT / "intake/static/layers.js").read_text(encoding="utf-8")]
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    return source, dict(digest=digest, cases=cases, effect=info["effect"], operation=effect,
                        examples=[positive, negative])


def work(service):
    # Read only the private queue. Do not hold a database lock during proof checking.
    with service.transaction() as db:
        row = db.execute("SELECT id,version,payload FROM opinions WHERE state='checking' "
                         "ORDER BY updated,rowid LIMIT 1").fetchone()
    if not row:
        return False
    identifier, version, payload = row
    state = "unchecked"
    report = None
    try:
        record = json.loads(payload)
        if "relations" in record:
            source, model = candidate(service, record)
        elif record["position"] == "infer":
            require(getattr(service, "ruling_ai", False), "Local model unavailable.")
            info, draft = read(service, record["target"])
            require(all(record[k] == info[k] for k in ("source", "draft")), "Stale draft.", 409)
            if record["track"] == "opinion" or "parent" in record:
                # An opinion alone is not a judgment. Older clients may also pin a parent.
                source, model = precedents.infer(service, record, info, draft, {}, None)
            else:
                with service.transaction() as db:
                    pool = precedents.candidates(db, identifier, record)
                if getattr(service, "section_ai", False) or getattr(service, "scope_ai", False):
                    record["scope"] = provisions.discover(service, record)
                report = precedents.discover(pool, record)
                source, model = precedents.infer(service, record, info, draft, pool, report)
        elif record["position"] == "translate":
            require(getattr(service, "gantz_ai", False), "Local model unavailable.")
            raw = gantz_ai.infer(record["opinion"])
            if gantz_ai.extract(record["opinion"], raw):
                record.update(interpretation=raw, extractor=gantz_ai.REVISION)
                source, model = gantz_ai.candidate(service, record)
            else:
                state = "clarify"
        else:
            source, model = candidate(service, record)
        if state != "clarify" and (model.get("linksOnly") or not lean(source)):
            payload = json.dumps(dict(record, proposal=model["digest"]), ensure_ascii=False)
            state = "model_review"
    except ruling_ai.Clarify as exc:
        state = "clarify"
        saved = dict(json.loads(row[2]), clarification=str(exc))
        if "scope" in record:
            saved["scope"] = record["scope"]
            if "blockedReading" in record:
                saved["blockedReading"] = record["blockedReading"]
            if "history" in record:
                saved["history"] = record["history"]
        payload = json.dumps(saved, ensure_ascii=False)
    except Exception as exc:
        logging.warning("Opinion check unavailable (%s)", type(exc).__name__)
    with service.transaction() as db:
        written = db.execute("""UPDATE opinions SET payload=?,state=?,version=version+1,updated=?
                      WHERE id=? AND version=? AND state='checking'""",
                   (payload, state, int(service.now()), identifier, version))
        if written.rowcount and report and state in ("model_review", "clarify"):
            precedents.save(db, identifier, report)
    return True


def start(service):
    def run():
        while True:
            try:
                if not work(service):
                    time.sleep(1)
            except Exception as exc:
                logging.warning("Private opinion queue unavailable (%s)", type(exc).__name__)
                time.sleep(5)
    threading.Thread(target=run, name="legal-checks", daemon=True).start()
