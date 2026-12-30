"""Apply an inferred condition to a versioned remedy. No submitted text enters Lean."""
import hashlib
import itertools
import json

from . import receipts, ROOT, gantz, opinions, ruling_ai
from .service import require

EXAMPLE = dict(court="בית המשפט העליון", case="ע״א 1405/19", date="2020-11-16",
               citation="השופט עמית, פסקאות 9, 12–16", reference="https://psikan.com/rulings/עא-1405-19",
               passage="", opinion="לדעתי ההגנה מכוח הלכת גנז לא תחול אם הרוכש השני לא בדק את מרשם המקרקעין בסמוך לעסקה וגם התעלם מהערת אזהרה סותרת.")
PARENT = "CA 2643/97, CA 7113/11"
REMEDY = "A ground under Gantz to deny the first buyer enforcement against the second buyer (assuming no fault by the second buyer)."


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def template():
    return (ROOT / "tools/Rolling.lean").read_text(encoding="utf-8")


def context(service):
    if not getattr(service, "gantz", None):
        return None
    key = digest([service.gantz["digest"], PARENT, REMEDY, template()])
    return dict(parent=key, target=opinions.KEY, example=EXAMPLE)


def example_parent(service, record, linked):
    if not all(record[k] == EXAMPLE[k] for k in ("court", "case", "date", "reference")):
        return None
    chain = context(service)
    if (chain and record["target"] == chain["target"]
            and any(x.get("aliases") == ["גנז"] for x in linked)
            and all(x["case"] in ("ע״א 2643/97", "ע״א 7113/11") for x in linked)):
        return chain["parent"]
    return None


def check(service, record):
    chain = context(service)
    require(chain and record["target"] == chain["target"], "Reload the earlier decisions.", 409)
    if record["parent"] != chain["parent"]:
        previous = gantz.previous_digest(service)
        require(previous and record["parent"] == digest([previous, PARENT, REMEDY, template()]),
                "Reload the earlier decisions.", 409)
    require(record["date"] > "2014-02-27", "Select a decision after the earlier cases.")


def scenarios(plan):
    n = len(plan["conditions"])
    yes, no = [True] * n, [False] * n
    # Exhaust the known inputs, then remove each finding from the matching case.
    for values in itertools.product((True, False), repeat=n):
        matched = all(values) if plan["logic"] == "all" else any(values)
        if matched or not any(values):
            result = "notEstablished" if matched == (plan["effect"] == "exclude") else "barSupported"
        else:
            result = "needsFinding"
        yield "yes", list(values), result
    for i in range(n):
        base = yes if plan["logic"] == "all" else no
        yield "yes", base[:i] + [None] + base[i+1:], "needsFinding"
    allowed = no if plan["effect"] == "exclude" else yes
    yield "no", allowed, "notEstablished"
    yield "unknown", allowed, "needsFinding"


def candidate(service, record, plan):
    check(service, record)
    if plan["effect"] not in ("require", "exclude"):
        raise ruling_ai.Clarify("scope")
    program, _ = gantz.compile_candidate(service)
    exclude = str(plan["effect"] == "exclude").lower()
    conjunction = str(plan["logic"] == "all").lower()
    variables = [f"x{i}" for i in range(len(plan["conditions"]))]
    lines = [template(), "open Rolling",
             f"def proposed (d : Deal) (r : Record) (f {' '.join(variables)} : Finding) : Result :=",
             f"  applyReading (afif d r f) {exclude} {conjunction} [{', '.join(variables)}]"]
    cases = []
    literal = {True: ".yes", False: ".no", None: ".unknown"}
    previous = dict(yes="barSupported", no="notEstablished", unknown="needsFinding")
    for faith, values, result in scenarios(plan):
        args = " ".join(literal[v] for v in values)
        lines.append(f"example : afif ordinary findings .{faith} = ⟨false, .{previous[faith]}⟩ := by decide +kernel")
        lines.append(f"example : proposed ordinary findings .{faith} {args} = ⟨false, .{result}⟩ := by decide +kernel")
        cases.append(dict(faith=faith, values=values, previous=previous[faith], result=result))
    # A procedural development is a scope check, never an automatic reversal.
    lines.extend(["example (f : Finding) (xs : List Finding) :",
                  "    (applyReading (afif { ordinary with secondRegistered := true } findings f)",
                  f"      {exclude} {conjunction} xs).enforcementAgainstSecond = .outsideSlice := by",
                  "  rfl", ""])
    code = "\n".join(lines)
    program += code
    inputs = [program, cases, plan, receipts.fields(record), EXAMPLE]
    receipt = receipts.comparison("rolling", inputs, record.get("proposal"))
    return program, dict(digest=receipt, cases=cases, plan=plan, code=code)
