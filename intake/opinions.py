"""Private legal feedback. Never enqueue it in the GitHub worker."""
import hashlib
import json
import re
import secrets

import contribute
from . import layers, gantz_ai, precedents, provisions
from .service import require, Error

KEY = "R2962156L47"
SOURCE = KEY + ":43672b2844eca54d0caaabad9b76e43d1a60d10a71f61a20825cc9044c5522c3"
DRAFT = "d75465261b9d17cc39287237127bf89666ad9abefefb9eba62589cf6ebc81818"
CASE = "CA 2643/97"
QUESTION = "land-9-v1"
OPTIONS = {"statute": ("accurate", "omission", "overreach", "uncertain"),
           "judgment": ("translate", "separate", "qualify", "unchanged", "uncertain")}
PINS = ("Barak 1", "Barak 26", "Barak 27", "Strasberg-Cohen 8", "Order")
ACTIONS = ("clarify", "retain", "model_review")


def setup(service):
    with service.transaction() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS opinion_staff(owner INTEGER PRIMARY KEY);
            CREATE INDEX IF NOT EXISTS opinion_owner ON opinions(owner);
            CREATE INDEX IF NOT EXISTS opinion_queue ON opinions(state,updated);
        """)
        precedents.setup(db)


def first_reviewer(service, digest):
    """Provision a new account once. Revoked staff rows still prevent a restart from granting access."""
    if not digest:
        return
    if not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("Expected a legal reviewer key digest")
    with service.transaction() as db:
        if db.execute("SELECT 1 FROM opinion_staff LIMIT 1").fetchone():
            return
        # Never promote an existing contributor, even if a digest was accidentally reused.
        row = db.execute("INSERT INTO accounts(digest,credit) VALUES(?, '')", (digest,))
        db.execute("INSERT INTO opinion_staff VALUES(?)", (row.lastrowid,))


def invite(service):
    setup(service)
    owner, token = service.invite()
    with service.transaction() as db:
        db.execute("INSERT INTO opinion_staff VALUES(?)", (owner,))
    return owner, token


def context(service):
    packet = service.queue.get(KEY)
    path = contribute.DRAFTS / (KEY + ".json")
    require(packet and packet["source"] == SOURCE and path.is_file(),
            "Section changed. Recheck the question.", 409)
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DRAFT, "Draft changed. Recheck the question.", 409)
    draft = json.loads(raw)
    require(draft["source"] == SOURCE and draft["quote"] in packet["text"], "Stale section.", 409)
    return dict(id=QUESTION, source=SOURCE, draft=DRAFT, quote=draft["quote"],
                sourceUrl=packet["url"], case=CASE, date="2003-02-05",
                judgmentUrl="https://www.court.org.il/din/damage/damage24.htm")


def clean(data, key, limit, required=False):
    value = data.get(key)
    require(isinstance(value, str) and len(value) <= limit and (value.strip() or not required),
            "Check the text and its length.")
    return value.strip()


def validate(data):
    if data.get("track") == "statute" and "operation" in data:
        fields = {k: v for k, v in data.items() if k not in ("operation", "condition")}
        require(data["operation"] in ("require", "exclude") and data.get("position") in ("omission", "overreach"),
                "Check correction type.")
        return dict(validate(fields), operation=data["operation"], condition=clean(data, "condition", 600, True))
    require(set(data) == {"target", "track", "position", "opinion", "citation", "pins", "language"},
            "Unexpected opinion fields.")
    require(data["target"] == QUESTION, "Refresh the question.", 409)
    track = clean(data, "track", 12)
    require(track in OPTIONS and data["position"] in OPTIONS[track], "Choose a position.")
    require(data["language"] in ("he", "en"), "Unknown language.")
    pins = data["pins"]
    require(isinstance(pins, list) and len(pins) <= len(PINS) and all(p in PINS for p in pins)
            and len(pins) == len(set(pins)), "Check the citations.")
    require(track == "judgment" or not pins, "Judgment pin on statutory review.")
    opinion = clean(data, "opinion", 5000, True)
    citation = clean(data, "citation", 500)
    return dict(data, opinion=opinion, citation=citation, source=SOURCE, draft=DRAFT,
                case=CASE if track == "judgment" else None,
                date="2003-02-05" if track == "judgment" else None)


def eligible(record):
    return (record["track"] == "judgment" and record["position"] == "separate"
            and record["case"] == CASE and record["date"] == "2003-02-05"
            and record["source"] == SOURCE and record["draft"] == DRAFT
            and record["target"] == QUESTION)


def structured(record):
    return "operation" in record or (record["track"] in ("link", "opinion") and record["position"] != "note")


def comparison(service, record):
    if record["position"] == "translate":
        if "interpretation" not in record:
            return None
        return gantz_ai.candidate(service, record)[1]
    if record["track"] == "link" and record["position"] == "note":
        info, _ = layers.read(service, record["target"])
        require(all(record[k] == info[k] for k in ("source", "draft")), "Stale draft.", 409)
        fields = {k: v for k, v in record.items() if k not in ("proposal", "confirmation")}
        return dict(noteOnly=True, digest=precedents.digest(fields))
    if structured(record):
        return layers.candidate(service, record)[1]
    if eligible(record):
        context(service)
        from . import gantz
        model = getattr(service, "gantz", None)
        proposal = record.get("proposal")
        if model and proposal and proposal != model["digest"] and proposal == gantz.previous_digest(service):
            return dict(model, digest=proposal)
        return model


def unpack(service, db, row, staff=False):
    identifier, version, payload, state, feedback, updated = row
    original = json.loads(payload)
    record = dict(original, id=identifier, version=version, state=state,
                  feedback=feedback, updated=updated)
    record.pop("proposedBy", None)
    if record["position"] == "infer":
        record.pop("interpretation", None)
    model = getattr(service, "gantz", None)
    if "history" in record:
        record.pop("history")
        result = precedents.receipt(db, identifier, original)
        if result is None:
            record.pop("confirmation", None)
            record["stale"] = True
            return record
        record["precedents"] = result
    if "relations" in record:
        record["relationDetails"] = []
        for change in record["relations"]:
            try:
                record["relationDetails"].append(layers.section_details(service, change["target"]))
            except Error:
                record["stale"] = True
                record.pop("confirmation", None)
                return record
    if "proposal" in record:
        try:
            model = comparison(service, original)
        except (Error, OSError, ValueError, KeyError):
            model = None
        if not model or record["proposal"] != model["digest"]:
            record.pop("confirmation", None)
            record["stale"] = True
        else:
            record["comparison"] = model
    elif staff and model and state == "model_review" and eligible(record):
        record["preview"] = model
    return record


def listing(service, owner, staff=False, before="", section=""):
    with service.transaction() as db:
        where, args = "owner=?", [owner]
        if staff:
            require(db.execute("SELECT 1 FROM opinion_staff WHERE owner=?", (owner,)).fetchone(),
                    "Reviewer access required.", 403)
            where = "owner<>? AND id IN (SELECT id FROM submitted_opinions)"
        if section:
            require(section in service.queue, "Unknown section.", 404)
            where += """ AND (target=? OR (target=? AND track='judgment') OR EXISTS
                (SELECT 1 FROM json_each(payload,'$.relations') rel WHERE json_extract(rel.value,'$.target')=?))"""
            args.extend([section, QUESTION if section == KEY else "", section])
        if before:
            require(before.isdecimal() and len(before) < 19, "Invalid page.")
            where += " AND rowid<?"
            args.append(int(before))
        rows = db.execute("SELECT rowid,id,version,payload,state,feedback,updated FROM opinions WHERE "
                          + where + " ORDER BY rowid DESC LIMIT 51", args).fetchall()
        return dict(items=[unpack(service, db, row[1:], staff) for row in rows[:50]],
                    next=str(rows[49][0]) if len(rows) > 50 else "")


def write(service, owner, data, identifier=None, action=None, *, imported=None):
    now = int(service.now())
    with service.transaction() as db:
        if identifier:
            row = db.execute("SELECT owner,version,state,target,payload FROM opinions WHERE id=?",
                             (identifier,)).fetchone()
            if action in ("triage", "propose", "verify"):
                require(db.execute("SELECT 1 FROM opinion_staff WHERE owner=?", (owner,)).fetchone(),
                        "Reviewer access required.", 403)
                require(row and row[0] != owner, "Cannot review this opinion.", 403)
                current = json.loads(row[4])
                if current["track"] in ("opinion", "link"):
                    require(current.get("confirmation", {}).get("answer") == "match"
                            and (action == "triage" or (current["track"] == "link" and action == "verify")),
                            "Confirm before review.", 403)
            else:
                require(row and row[0] == owner, "Opinion unavailable.", 404)
            require(type(data.get("version")) is int and data.pop("version") == row[1],
                    "This opinion changed. Refresh before continuing.", 409)
            if action == "withdraw":
                require(not data, "Unexpected fields.")
                precedents.remove(db, identifier)
                db.execute("DELETE FROM opinions WHERE id=?", (identifier,))
                return {"withdrawn": True}
        linked = (json.loads(row[4]) if identifier else data).get("track") in ("link", "opinion")
        if not linked:
            require(not identifier or row[3] == QUESTION, "This question has changed.", 409)
            context(service)
        if action == "relations":
            record = json.loads(row[4])
            require(record["track"] == "link" and record["position"] == "infer" and row[2] != "checking",
                    "No linked interpretation to correct.", 409)
            if "history" in record:
                require(precedents.receipt(db, identifier, record), "Recheck earlier decisions.", 409)
            record["relations"] = provisions.correction(service, record, data, clean)
            for field in ("proposal", "confirmation", "clarification", "interpretation",
                          "linksOnly", "courtTarget", "parent", "proposedBy", "blockedReading", "generatedRelations"):
                record.pop(field, None)
            # The text and any historical evidence remain unchanged. Revoke
            # approval and sharing until this new version is checked and sent.
            db.execute("UPDATE court_decisions SET reviewed=0, shared=0 WHERE submission=?", (identifier,))
            db.execute("""UPDATE opinions SET state='checking', feedback='', reviewer=NULL, payload=?,
                          version=version+1, updated=? WHERE id=?""",
                       (json.dumps(record, ensure_ascii=False), now, identifier))
        elif action == "verify":
            record = json.loads(row[4])
            require(set(data) == {"digest"} and "history" in record and row[2] == "model_review"
                    and record.get("confirmation", {}).get("answer") == "match"
                    and data["digest"] == record["proposal"], "Confirmation required.", 409)
            report = precedents.receipt(db, identifier, record)
            require(report and not report["reviewed"] and not report["partial"] and not report["missing"] and
                    not any(x["relation"] == "uncertain" for x in report["links"]),
                    "Resolve the history before approval.", 409)
            require(comparison(service, record)["digest"] == record["proposal"], "Recheck the model.", 409)
            db.execute("UPDATE court_decisions SET reviewed=1, shared=? WHERE submission=?",
                       (int(record.get("sharePassage", False)), identifier))
            db.execute("UPDATE opinions SET reviewer=?,version=version+1,updated=? WHERE id=?",
                       (owner, now, identifier))
        elif action in ("propose", "respond"):
            record = json.loads(row[4])
            require(row[2] == "model_review" and (action == "propose" or "proposal" in record),
                    "No outstanding proposal.", 409)
            if "history" in record:
                require(precedents.receipt(db, identifier, record), "Recheck earlier decisions.", 409)
            try:
                model = comparison(service, record)
            except (OSError, KeyError, ValueError) as exc:
                raise Error(409, "Recheck this candidate.") from exc
            require(model and (action == "respond" or eligible(record)) and
                    data.get("digest") == model["digest"], "Recheck this candidate.", 409)
            if action == "propose":
                require(set(data) == {"digest"} and "proposal" not in record,
                        "Already proposed or invalid request.", 409)
                record["proposal"] = model["digest"]
                record["proposedBy"] = owner
            else:
                require(record.get("proposal") == model["digest"] and "confirmation" not in record,
                        "No outstanding proposal.", 409)
                if record["track"] in ("opinion", "link"):
                    answers = ("match",)
                else:
                    answers = ("required", "evidence", "revise") if eligible(record) else ("match", "revise")
                require(set(data) == {"digest", "answer", "why"} and data["answer"] in answers,
                        "Choose whether these examples match.")
                record["confirmation"] = dict(answer=data["answer"],
                                              why=clean(data, "why", 2000, data["answer"] == "revise"))
            db.execute("UPDATE opinions SET payload=?,version=version+1,updated=? WHERE id=?",
                       (json.dumps(record, ensure_ascii=False), now, identifier))
        elif action == "triage":
            require(set(data) == {"action", "feedback"} and data["action"] in ACTIONS, "Choose a review action.")
            feedback = clean(data, "feedback", 3000, True)
            record = json.loads(row[4])
            require(row[2] != "checking", "Please wait for the current check.", 409)
            if "history" in record:
                precedents.index(db, identifier, record)
                for field in ("history", "linksOnly", "courtTarget"):
                    record.pop(field, None)
            for field in ("proposal", "confirmation", "proposedBy", "clarification"):
                record.pop(field, None)
            db.execute("""UPDATE opinions SET state=?,feedback=?,reviewer=?,version=version+1,
                          payload=?,updated=? WHERE id=?""",
                       (data["action"], feedback, owner, json.dumps(record, ensure_ascii=False), now, identifier))
        else:
            if data.get("track") == "opinion":
                record = layers.section_opinion(service, data, clean)
            else:
                record = layers.validate(service, data, clean) if data.get("track") == "link" else validate(data)
            if imported:
                record["imported"] = imported
            elif identifier and record["track"] == "link":
                original = json.loads(row[4])
                if "imported" in original and all(record.get(k) == original.get(k) for k in
                        ("court", "case", "date", "citation", "reference", "passage")):
                    record["imported"] = original["imported"]
            state = "pending"
            if record["position"] == "translate":
                require(getattr(service, "gantz_ai", False), "Local model unavailable.", 409)
                require(any("א" <= c <= "ת" for c in record["opinion"]), "Enter a Hebrew opinion.")
                state = "checking"
            elif record["track"] == "link" and record["position"] == "note":
                # Citation-only notes still need an explicit, version-bound send.
                record["proposal"] = comparison(service, record)["digest"]
                state = "model_review"
            elif structured(record):
                state = "checking"
            elif eligible(record) and getattr(service, "gantz", None):
                record["proposal"] = service.gantz["digest"]
                state = "model_review"
            payload = json.dumps(record, ensure_ascii=False)
            if identifier:
                require(record["target"] == row[3], "Cannot change section.", 409)
                require(db.execute("SELECT track FROM opinions WHERE id=?", (identifier,)).fetchone()[0]
                        == record["track"], "Cannot move an opinion between tracks.")
                db.execute("""UPDATE opinions SET payload=?,state=?,feedback='',reviewer=NULL,
                              version=version+1,updated=? WHERE id=?""", (payload, state, now, identifier))
            else:
                identifier = secrets.token_hex(16)
                db.execute("INSERT INTO opinions VALUES(?,?,1,?,?,?,?,?,'',NULL)",
                           (identifier, owner, record["target"], record["track"], now, payload, state))
            precedents.index(db, identifier, record)
        return unpack(service, db, db.execute("SELECT id,version,payload,state,feedback,updated FROM opinions WHERE id=?",
                                 (identifier,)).fetchone(), action in ("triage", "propose", "verify"))
