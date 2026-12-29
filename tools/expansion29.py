"""Reconstruct the 10,639-rule baseline and validate the 15,013-rule extension."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
import re

from consequence_audit import BITS, DIRECTORY, Effect, read_catalog, stronger
from expansion_catalog import BASE, project
from rule_drafts import expression
from validation import ROOT, require

FOLDER = ROOT / "contributions/expansion29"
SOURCE = "8610d0bdc53615bde149b5681db23e6c3c4a7f5d"
PREVIOUS = "6526602137c7c11fd113586c817cd41b3e08dfff"
DIGEST = "c2e057d6506d701b42f5ebe7ea2ff59fe82f34661b34de7d1d655a42a5dd9f47"
PREFIX = "update29."


def delta():
    return json.loads((FOLDER / "delta.json").read_bytes())


def digest(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def restore(drafts):
    """Verify both snapshots including the original examples and input types."""
    change = delta()
    require(change["source"] == SOURCE and change["previous"] == PREVIOUS
            and digest(drafts) == change["newDigest"] == DIGEST,
            "Expected the reviewed 15,013-rule snapshot")
    added, revised = set(change["added"]), change["revised"]
    require(len(added) == len(change["added"]) == 4374 and len(revised) == 20
            and added.isdisjoint(revised) and added.union(revised) <= drafts.keys(), "Invalid change list")
    old = {k:{**d, **revised.get(k,{})} for k,d in drafts.items() if k not in added}
    require(all(old[k] != drafts[k] for k in revised), "Empty revision")
    require(len(old) == 10639 and digest(old) == change["previousDigest"]
            == (DIRECTORY / "expanded.sha256").read_text().strip(), "Cannot restore the earlier snapshot")
    return old


def local(key, effect):
    """A rule-local projection has no shared issue and conveys no priority."""
    mode, atom, reason = project(key, effect)
    if key in OVERRIDES:
        mode, reason = OVERRIDES[key]
    return mode, atom, reason


# Whole-sentence review. E.g. "No permit ... may" and "who may ... may
# not attend" have the opposite polarity to a first-match modal classifier.
REVIEWED = [
    ("forbid", "The effect bars this action, including a passive construction or an initial negation.",
     """R2933936L91 R2933946L317 R2934375L139 R2934375L307 R2975194L144 R2997772L234
     R3022225L296 R3024580L302 R3079189L99 R3085738L148 R3085744L385 R3086841L72
     R3087543L500 R3087778L588 R3088227L979 R3088554L205 R3088554L2207 R3098761L1217
     R3099011L1313 R3099011L85 R3099013L1870 R3099013L713 R3099017L772 R3099028L2002
     R3099028L2008 R3099036L254 R3099036L379 R3104289L291"""),
    ("deny", "No entitlement or standing on the specified ground.",
     "R2934229L222 R2966272L147 R3099036L269"),
    ("excludes", "The tested basis of authority or eligibility does not apply.",
     "R3079007L93 R3085521L133 R3085521L819 R3086841L172 R3088227L3276"),
    ("permit", "The tested action is expressly authorized under the modeled conditions.",
     """R2966307L42 R2966307L466 R2977122L103 R3017649L787 R3038007L1145 R3038007L1273
     R3059001L162 R3059001L193 R3085521L2085 R3085738L664 R3088227L3111 R3088554L310
     R3088554L354 R3099011L1960 R3099011L2303 R3099013L1245 R3099028L2273"""),
    ("duty", "The stated procedure or requirement applies.",
     "R3079007L264 R3099011L1150"),
    ("right", "The text preserves the stated right.", "R3017649L27"),
    ("holds", "The effect states a cap on sanctions, without authorizing one.",
     "R3099028L1936 R3104289L1019"),
    ("holds", "The effect reports a missing record rather than imposing a fresh duty.",
     "R3098761L1077"),
]
OVERRIDES = {k:(mode, reason) for mode,reason,keys in REVIEWED for k in keys.split()}


def rows(path):
    with path.open(encoding="utf-8") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        require(reader.fieldnames == ["key","mode","atom"], f"Unexpected header {path}")
        return [Effect(**row) for row in reader]


def local_modes(drafts):
    modes = defaultdict(set)
    for name in (*BASE, "expansion"):
        for e in rows(DIRECTORY / (name + ".tsv")):
            modes[e.key].add(e.mode)
    for e in rows(FOLDER / "local.tsv"):
        modes[e.key].add(e.mode)
    require(modes.keys() == drafts.keys(), "Missing local consequence")
    return {k:tuple(sorted(v)) for k,v in modes.items()}


def catalog(drafts):
    previous = restore(drafts)
    entries, atoms, links = read_catalog(previous)
    change = delta()
    additions = set(change["added"])
    changed = additions.union(change["revised"])
    require(OVERRIDES.keys() <= additions, "Stale mode correction")
    revised = [e for e in entries if e.key in change["revised"]]
    require({e.key for e in revised} == set(change["revised"]), "Missing revised consequence")
    added = [Effect(k,*local(k,drafts[k]["effect"])[:2]) for k in sorted(additions)]
    require(rows(FOLDER / "local.tsv") == sorted(added + revised), "Unexpected local mapping")
    joins = {}
    for path in sorted(DIRECTORY.glob("*bindings.json")):
        group = json.loads(path.read_bytes())
        require(joins.keys().isdisjoint(group), "Repeated historical binding")
        joins.update(group)
    for e in added:
        require(e.mode in BITS and e.atom not in atoms and
                re.fullmatch(r"[a-z][a-z0-9_]*[.][a-z][a-z0-9_]*", e.atom), f"Bad local issue {e}")
        atoms[e.atom].append(e)
    shared = rows(FOLDER / "shared.tsv")
    for e in shared:
        require(e.key in drafts and e.mode in BITS and re.fullmatch(r"update29\.[a-z][a-z0-9_]*", e.atom),
                f"Bad shared issue {e}")
        atoms[e.atom].append(e)
    newer = json.loads((FOLDER / "links.json").read_bytes())
    bindings = json.loads((FOLDER / "bindings.json").read_bytes())
    require(len(newer) == len(bindings) and {e["atom"] for e in newer} == set(bindings)
            == {e.atom for e in shared}, "Unpaired projection")
    seen = {frozenset([e["winner"],e["loser"]]) for e in links}
    for edge in newer:
        atom = edge["atom"]
        pair = frozenset((edge["winner"],edge["loser"]))
        group = atoms[atom]
        require(len(group) == len(pair) == 2 and {e.key for e in group} == pair
                and pair & changed and pair not in seen, f"Invalid or duplicate pair {atom}")
        seen.add(pair)
        require(not BITS[group[0].mode] & BITS[group[1].mode] and
                frozenset(e.mode for e in group) in ({"holds","excludes"}, {"right","deny"},
                   {"permit","forbid"}, {"duty","forbid"}, {"duty","exempt"}), f"Incompatible domains {atom}")
        require(edge["basis"] in ("express","candidate") and edge["reason"].strip()
                and bindings[atom]["reason"].strip(), f"Missing priority assessment for {atom}")
        facts = {k+"_"+n:t for k in pair for n,t in drafts[k]["facts"].items()}
        for clause in bindings[atom]["conditions"]:
            expression(clause, facts)
        stronger(group, [edge])
    joins.update(bindings)
    return sorted(entries + added + shared), atoms, links + newer, joins


if __name__ == "__main__":
    from interaction_screen import read_all
    entries, atoms, links, joins = catalog(read_all()[0])
    print(len(entries), "consequences", len(atoms), "issues", Counter(e["basis"] for e in links))
