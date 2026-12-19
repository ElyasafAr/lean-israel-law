"""Local contributor queue. Only the explicit claim command and --claim write to GitHub."""
import argparse
from bisect import bisect_right
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess
import sys

from parse import COMMENT, parse_page
from rule_drafts import compile_rule, read_draft, template
from rule_interactions import RULES, interaction_code
from validation import require

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "contributions/sources"
DRAFTS = ROOT / "contributions/drafts"
REPO = "matanpaul/lean-israel-law"
KEY = r"R[1-9][0-9]*L[1-9][0-9]*"


def catalog():
    rows = json.loads((ROOT / "docs/data/laws.json").read_text(encoding="utf-8"))
    revs = json.loads((ROOT / "docs/data/search/manifest.json").read_text(encoding="utf-8"))["revisions"]
    require(len(rows) == len(set(revs)) == len(revs), "Check the site index against its revisions")
    return dict(zip(revs, rows))


def normalized(text):
    return "\n".join(line.rstrip() for line in text.split("\n")).rstrip() + "\n"


def packets(rev, text, row):
    """Keep original line numbers, including gaps from non-numbered items and headings."""
    require(text == normalized(text), "Noncanonical source whitespace. Re-stage from the snapshot")
    inst = parse_page(0, "מקור:" + row[0], text)
    require(inst["title"] == row[1] and (inst["knesset_id"] or 0) == row[2],
            f"Wrong title or Knesset ID for revision {rev}")
    lines = text.split("\n")
    boundaries = sorted(item["line"] for item in inst["sections"] + inst["headings"]) + [len(lines)+1]
    digest = hashlib.sha256(text.encode()).hexdigest()
    result = {}
    for section in inst["sections"]:
        if not section["label"]:
            continue
        start = section["line"]
        end = boundaries[bisect_right(boundaries, start)]
        key = f"R{rev}L{start}"
        result[key] = dict(
            source=f"{key}:{digest}", title=inst["title"], label=section["label"],
            context=section["ctx"], path=section["path"], line=start,
            url=f"https://he.wikisource.org/w/index.php?oldid={rev}",
            text="\n".join(lines[start-1:end-1]).rstrip())
    require(len(result) == row[3], f"Section count mismatch for {rev}")
    return result


def stage(snapshot, page_ids):
    """Add selected laws from a matching tools/fetch.py snapshot without asking agents to download it."""
    rows = catalog()
    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    by_id = {item["pageid"]: item for item in manifest}
    for pid in page_ids:
        require(pid in by_id, f"Unknown page ID {pid}")
        meta = by_id[pid]
        rev = meta["revid"]
        require(rev in rows and meta["title"] == "מקור:" + rows[rev][0], "Wrong snapshot")
        raw = (snapshot / f"pages/{pid}.txt").read_bytes()
        require(len(raw) == meta["bytes"], "Source size mismatch")
        text = normalized(raw.decode("utf-8"))
        batch = packets(rev, text, rows[rev])
        require(batch, "No numbered sections")
        dest = SOURCES / f"{rev}.txt"
        require(not dest.exists() or dest.read_text(encoding="utf-8") == text,
                "Source file already exists with different content")
        SOURCES.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        print(f"{rev}: {len(batch)} sections · {rows[rev][0]}")


def inventory():
    rows = catalog()
    result = {}
    for path in sorted(SOURCES.glob("*.txt")):
        rev = int(path.stem)
        require(rev in rows and path.name == f"{rev}.txt", f"Unknown source revision {path}")
        result.update(packets(rev, path.read_text(encoding="utf-8"), rows[rev]))
    require(result, "No staged sources")
    return result


def gh(*args):
    proc = subprocess.run(["gh", *args], cwd=ROOT, capture_output=True, text=True, timeout=45)
    require(proc.returncode == 0, "GitHub unavailable. Check your connection or use start --offline. "
            "If a claim was interrupted, check existing issues before retrying.")
    return proc.stdout.strip()


def live_claims(issues, now):
    """Earliest still-live issue wins. Abandoned reservations expire without a bot."""
    active = {}
    for row in sorted(issues, key=lambda x: x["number"]):
        match = re.fullmatch(r"\[Lean\] (" + KEY + ")", row["title"])
        if not match or "pull_request" in row or row["state"] != "open":
            continue
        created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
        if created + timedelta(days=7) > now:
            active.setdefault(match[1], row)
    return active


def claims():
    lines = gh("api", "--paginate", f"repos/{REPO}/issues?state=open&per_page=100",
               "--jq", '.[] | select(has("pull_request") | not) | {number,title,state,created_at,owner:.user.login} | @json')
    return live_claims([json.loads(line) for line in lines.splitlines()], datetime.now(timezone.utc))


def reserve(key, packet, who):
    link = gh("issue", "create", "--repo", REPO, "--title", f"[Lean] {key}",
              "--body", f"{packet['title']} · §{packet['label']} · {packet['url']}\n\n"
              "AI-assisted draft in progress. Reservation expires seven days after opening.")
    print(f"Public reservation: {link}", file=sys.stderr)
    winner = claims().get(key)
    require(winner and winner["owner"] == who and link.endswith("/" + str(winner["number"])),
            "Reservation not confirmed. Check this issue before working. Close a duplicate you opened "
            "and run start again if an earlier claim won.")
    return winner


def candidates(queue, existing, taken):
    # Only the first period ends the label. A later sentence can precede an editorial note.
    # Ignore amendment comments for selection only. Keep the original packet for quotes.
    notice = re.compile(r"^@[^.\n]*\.\s*(?:\(תיקון[^)]*\)\s*)?:?\s*\(\(")
    return [key for key, item in queue.items() if key not in existing and key not in taken
            and not notice.search(COMMENT.sub("", item["text"]))]


def choose(queue, existing, taken, who):
    for key, row in taken.items():
        if who and key in queue and key not in existing and row["owner"] == who:
            return key
    available = candidates(queue, existing, taken)
    require(available, "No tasks left in this wave. Ask a maintainer to stage more laws.")
    return random.SystemRandom().choice(available)


def confirm_claim(queue, key):
    require(key in queue and (DRAFTS / f"{key}.json").is_file(), "Choose your draft key")
    who = gh("api", "user", "--jq", ".login")
    issue = claims().get(key)
    if not issue:
        issue = reserve(key, queue[key], who)
    require(issue["owner"] == who, f"Already taken in issue #{issue['number']}. Do not publish a duplicate.")
    print(f"Reservation https://github.com/{REPO}/issues/{issue['number']}")


def start(queue, existing, offline, claim):
    taken = {} if offline else claims()
    who = gh("api", "user", "--jq", ".login") if claim else None
    key = choose(queue, existing, taken, who)
    packet = queue[key]
    issue = taken.get(key)
    if claim and not issue:
        issue = reserve(key, packet, who)
    if issue:
        print(f"Reservation https://github.com/{REPO}/issues/{issue['number']}")
    else:
        print("Unreserved local draft. Check open issues before publishing.")
    path = DRAFTS / f"{key}.json"
    DRAFTS.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with path.open("x", encoding="utf-8") as out:
            out.write(json.dumps(template(packet), ensure_ascii=False, indent=2) + "\n")
    print(f"Draft: {path.relative_to(ROOT)}\nSource: contributions/sources/{key[1:].split('L')[0]}.txt")
    print(json.dumps(packet, ensure_ascii=False, indent=2))
    print(f"Check: python3 tools/contribute.py check {key}")


def replay(name, code):
    path = ROOT / "build" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(code, encoding="utf-8")
    print(f"Checking {path.relative_to(ROOT)}", flush=True)
    subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", str(path)],
                   cwd=ROOT, check=True, timeout=120)


def check(queue, keys):
    require(keys, "No drafts found")
    for start_at in range(0, len(keys), 50):
        chunks = ["import Std\n"]
        for key in keys[start_at:start_at+50]:
            require(key in queue, f"Unknown or stale source key {key}")
            try:
                data = read_draft(DRAFTS / f"{key}.json")
                chunks.append(compile_rule(key, queue[key], data))
            except ValueError as exc:
                raise ValueError(f"{key}: {exc}") from exc
        code = "\n".join(chunks)
        replay(f"drafts-{keys[start_at]}.lean", code)
    if set(keys).intersection(key for key, _ in RULES.values()):
        replay("RuleInteractions.lean", interaction_code(queue, DRAFTS))
    print(f"Lean checked {len(keys)} draft(s). Human interpretation review is still open.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    modes = actions.add_parser("start").add_mutually_exclusive_group()
    modes.add_argument("--offline", action="store_true", help="No GitHub access or reservation")
    modes.add_argument("--claim", action="store_true", help="Open or resume one PUBLIC GitHub issue")
    actions.add_parser("claim", help="Reserve an existing draft in a PUBLIC GitHub issue").add_argument("key")
    actions.add_parser("check").add_argument("keys", nargs="*")
    actions.add_parser("status")
    pack = actions.add_parser("stage")
    pack.add_argument("pages", type=int, nargs="+")
    pack.add_argument("--snapshot", type=Path, default=ROOT / "source/wikisource")
    args = parser.parse_args()
    if args.action == "stage":
        return stage(args.snapshot, args.pages)
    queue = inventory()
    existing = {p.stem for p in DRAFTS.glob("*.json")}
    if args.action == "start":
        return start(queue, existing, args.offline, args.claim)
    if args.action == "claim":
        return confirm_claim(queue, args.key)
    if args.action == "check":
        return check(queue, args.keys or sorted(existing))
    print(f"{len(queue)} staged numbered sections · {len(existing & queue.keys())} local drafts · "
          f"{len(candidates(queue, existing, {}))} selectable (before reservations)")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
