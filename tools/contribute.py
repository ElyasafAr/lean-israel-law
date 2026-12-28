"""Local contributor queue. Only claim, start --claim and submit write to GitHub."""
import argparse
from bisect import bisect_right
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
from itertools import groupby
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
SIZES = (1, 5, 10)
DEFAULT_SIZE = 5
KEY = r"R[1-9][0-9]*L[1-9][0-9]*"
# The corpus parser stops at the first period. Keep the full schedule number
# for volunteer packets without changing corpus references or line-based keys.
DOTTED_HEAD = re.compile(r"^@\s*(\d+(?:\.\d+)+[א-ת]*)\.?(?=\s|$)")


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
    # The permit regulations put the parts of schedule 2 at the same heading
    # level as the schedule itself. Restore their parent in the task packet.
    headings = iter(inst["headings"])
    heading = next(headings, None)
    schedule = None
    result = {}
    for section in inst["sections"]:
        if not section["label"]:
            continue
        start = section["line"]
        while heading and heading["line"] < start:
            if "schedule_ctx" in heading:
                schedule = heading
            elif schedule and heading["level"] <= schedule["level"] and not (
                    heading["level"] == schedule["level"] and heading["text"].startswith("חלק ")):
                schedule = None
            heading = next(headings, None)
        context, path = section["ctx"], section["path"]
        if context == "body" and schedule:
            context, path = schedule["schedule_ctx"], [schedule["text"], *path]
        if schedule and schedule["text"] in path:
            # The Traffic Regulations nest schedule headings below the final
            # body part in the markup. Start the packet at the schedule itself.
            path = path[path.index(schedule["text"]):]
            path[0] = path[0].replace("__NOTOC__", "").strip()
        if context == "body" and path and path[0].startswith("לוח "):
            # National Insurance tables restart numbering independently of
            # the main sections. Keep the printed table and part together.
            path = [re.sub(r"__NOTOC__|<עוגן [^>]+>", "", name).strip() for name in path]
            context = path[0]
        end = boundaries[bisect_right(boundaries, start)]
        key = f"R{rev}L{start}"
        dotted = DOTTED_HEAD.match(lines[start-1])
        result[key] = dict(
            source=f"{key}:{digest}", title=inst["title"],
            label=dotted.group(1) if dotted else section["label"],
            context=context, path=path, line=start,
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
            "Check existing issues and PRs before retrying a public action.")
    return proc.stdout.strip()


def claim_keys(title):
    if not title.startswith("[Lean] "):
        return []
    keys = title[len("[Lean] "):].split(" ")
    if (len(keys) not in SIZES or len(set(keys)) != len(keys)
            or not all(re.fullmatch(KEY, k) for k in keys)
            or len({k.split("L")[0] for k in keys}) != 1):
        return []
    return keys


def live_claims(issues, now):
    """Earliest still-live issue wins per key. Never reserve half a batch."""
    active = {}
    for row in sorted(issues, key=lambda x: x["number"]):
        keys = claim_keys(row["title"])
        if not keys or "pull_request" in row or row["state"] != "open":
            continue
        created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
        if created + timedelta(days=7) > now and active.keys().isdisjoint(keys):
            active.update(dict.fromkeys(keys, row))
    return active


def claims():
    lines = gh("api", "--paginate", f"repos/{REPO}/issues?state=open&per_page=100",
               "--jq", '.[] | select(has("pull_request") | not) | {number,title,state,created_at,owner:.user.login} | @json')
    return live_claims([json.loads(line) for line in lines.splitlines()], datetime.now(timezone.utc))


def batch_heading(queue, key):
    item = queue[key]
    return key.split("L")[0], item["context"], item["path"]


def batch_labels(queue, keys):
    """Keep repeated numbers distinct even when only one of them is claimed."""
    heading = batch_heading(queue, keys[0])
    counts = Counter(item["label"] for k, item in queue.items()
                     if batch_heading(queue, k) == heading)
    labels = []
    for key in keys:
        item = queue[key]
        label = item["label"]
        if counts[label] > 1:
            label += f" (L{item['line']})"
        labels.append(label)
    return ", ".join(labels)


def reserve(keys, queue, who):
    packet = queue[keys[0]]
    labels = batch_labels(queue, keys)
    link = gh("issue", "create", "--repo", REPO, "--title", "[Lean] " + " ".join(keys),
              "--body", f"{packet['title']} · §{labels} · {packet['url']}\n\n"
              "AI-assisted draft in progress. Reservation expires seven days after opening.")
    print(f"Public reservation: {link}", file=sys.stderr)
    active = claims()
    require(all(k in active and active[k]["owner"] == who and
                link.endswith("/" + str(active[k]["number"])) for k in keys),
            "Reservation not confirmed. Check this issue before working. Close a duplicate you opened "
            "and run start again if an earlier claim won.")
    return active[keys[0]]


def candidates(queue, existing, taken):
    # Strip only the leading label and metadata. A later sentence may end in a note.
    label = re.compile(r"^@[^.\n]*\.")
    # Some consolidations put the former section number (e.g. [127מז(ב)])
    # before the amendment date. Do not consume a Wikisource link [[...]].
    notice = re.compile(r"\s*(?:<עוגן [^>\n]+>\s*)?(?:\[\d+[א-ת]*(?:\([א-ת]+\))?\]\s*)?"
                        r"(?:\(תיקון[^)]*\)\s*)?:?\s*\(\(")

    def is_notice(text):
        text = COMMENT.sub("", text)
        head = DOTTED_HEAD.match(text) or label.match(text)
        return head and notice.match(text, head.end())

    return [key for key, item in queue.items() if key not in existing and key not in taken
            and not is_notice(item["text"])]


def batches(queue, available, size):
    """Slide over adjacent numbered entries. A gap, heading or schedule ends a run."""
    require(size in SIZES, "Choose 1, 5 or 10 sections")
    eligible = set(available)

    def group(key):
        if key in eligible:
            return batch_heading(queue, key)

    for heading, run in groupby(queue, group):
        if heading is not None:
            keys = list(run)
            for i in range(len(keys) - size + 1):
                yield keys[i:i + size]


def choose(queue, existing, taken, who, size=DEFAULT_SIZE):
    # Local files can be the result of a previous successful start, even if
    # that run stopped partway through writing the templates.
    if who:
        for keys in batches(queue, candidates(queue, set(), {}), size):
            issue = taken.get(keys[0])
            if issue and issue["owner"] == who and claim_keys(issue["title"]) == keys:
                return keys
    available = list(batches(queue, candidates(queue, existing, taken), size))
    require(available, "No tasks left in this wave. Ask a maintainer to stage more laws." if size == 1
            else f"No available run of {size} related sections. Try a smaller size or start --size 1.")
    return random.SystemRandom().choice(available)


def validate_batch(queue, keys):
    require(keys in batches(queue, candidates(queue, set(), {}), len(keys)),
            "Use 1, 5 or 10 adjacent selectable sections under one heading, in source order")
    for key in keys:
        path = DRAFTS / f"{key}.json"
        require(path.is_file() and not path.is_symlink(), f"Missing local draft for {key}")


def owned_issue(keys, taken, who):
    for key in keys:
        issue = taken.get(key)
        if issue:
            require(issue["owner"] == who and claim_keys(issue["title"]) == keys,
                    f"Already taken in issue #{issue['number']}. Do not publish a duplicate.")
            return issue


def check_upstream(keys):
    # The contents API caps a directory listing at 1,000 files. Check one
    # complete Git tree so every key is tested against the same main commit.
    result = json.loads(gh("api", f"repos/{REPO}/git/trees/main?recursive=1"))
    require(result.get("truncated") is False and result.get("tree"),
            "Upstream main tree is incomplete. Cannot verify this assignment.")
    paths = {item["path"] for item in result["tree"]}
    landed = [key for key in keys if f"contributions/drafts/{key}.json" in paths]
    require(not landed, f"Already on main: {', '.join(landed)}. Update your checkout and reselect.")


def claim_assignment(queue, keys, taken, who):
    issue = owned_issue(keys, taken, who)
    check_upstream(keys)
    if not issue:
        issue = reserve(keys, queue, who)
    print(f"Reservation https://github.com/{REPO}/issues/{issue['number']}")


def confirm_claim(queue, keys):
    validate_batch(queue, keys)
    who = gh("api", "user", "--jq", ".login")
    claim_assignment(queue, keys, claims(), who)


def start(queue, existing, offline, claim, size=DEFAULT_SIZE):
    taken = {} if offline else claims()
    who = gh("api", "user", "--jq", ".login") if claim else None
    keys = choose(queue, existing, taken, who, size)
    if claim:
        claim_assignment(queue, keys, taken, who)
    else:
        print("Unreserved local work. Check open issues before publishing.")
    DRAFTS.mkdir(parents=True, exist_ok=True)
    for key in keys:
        packet = queue[key]
        path = DRAFTS / f"{key}.json"
        if not path.exists():
            with path.open("x", encoding="utf-8") as out:
                out.write(json.dumps(template(packet), ensure_ascii=False, indent=2) + "\n")
        print(f"Draft: {path.relative_to(ROOT)}\nSource: contributions/sources/{key[1:].split('L')[0]}.txt")
        print(json.dumps(packet, ensure_ascii=False, indent=2))
    args = " ".join(keys)
    print(f"Check: python3 tools/contribute.py check {args}")
    print(f"Test examples with Z3 locally or in CI. Run python3 tools/review_drafts.py {args}")
    if not claim:
        print(f"After approval: python3 tools/contribute.py claim {args}")
    print(f"Push only these drafts to codex/rule-{keys[0]} after approval.")
    print(f"Open one public PR after approval: python3 tools/contribute.py submit {args}")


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


def submit(queue, keys):
    """Open one PR from an already pushed branch. Never stage, commit or push files."""
    validate_batch(queue, keys)
    who = gh("api", "user", "--jq", ".login")
    branch = f"codex/rule-{keys[0]}"
    head = branch if who == REPO.split("/")[0] else f"{who}:{branch}"
    paths = [f"contributions/drafts/{key}.json" for key in keys]

    def draft_hashes():
        return subprocess.check_output(["git", "hash-object", "--no-filters", *paths],
                                       cwd=ROOT, text=True).splitlines()

    hashes = draft_hashes()
    check(queue, keys)
    issue = owned_issue(keys, claims(), who)
    require(issue, "Claim the complete assignment before submitting")
    diff = json.loads(gh("api", f"repos/{REPO}/compare/main...{head}"))
    files = diff["files"]
    require(diff["status"] == "ahead" and len(files) == len(keys)
            and {f["filename"]: f["sha"] for f in files if f["status"] == "added"} == dict(zip(paths, hashes)),
            f"Refresh main and push only the checked new drafts to {head} before submitting")
    packet = queue[keys[0]]
    labels = batch_labels(queue, keys)
    body = [f"Closes #{issue['number']}", packet["url"],
            "AI-assisted drafts. Lean checked the implications and examples. Human review is open."]
    for key in keys:
        draft = read_draft(DRAFTS / f"{key}.json")
        detail = f"{draft['effect']}\nLimits: {draft['limits']}"
        body.append(f"§{queue[key]['label']} · {key}\n\n" +
                    "\n".join("    " + line for line in detail.splitlines()))
    require(hashes == draft_hashes(), "Local drafts changed during validation. Check them again")
    require(len("\n\n".join(body).encode()) <= 65536,
            "PR summary too long. Shorten draft effects and limits or open the PR manually")
    print(gh("pr", "create", "--repo", REPO, "--base", "main", "--head", head,
             "--title", f"{packet['title']} · §{labels}", "--body", "\n\n".join(body)))


def pr_status(number):
    result = json.loads(gh("pr", "view", str(number), "--repo", REPO, "--json",
                           "url,state,isDraft,reviewDecision,comments,reviews,headRefOid,statusCheckRollup"))
    # Use the current head's job ID, never a URL supplied in a comment or an older run.
    result["ruleReview"] = []
    for check in result.pop("statusCheckRollup", None) or []:
        if check.get("name") != "Rule review" or check.get("workflowName") != "CI":
            continue
        job = re.fullmatch(rf"https://github\.com/{REPO}/actions/runs/[0-9]+/job/([0-9]+)",
                           check.get("detailsUrl") or "")
        if not job:
            continue
        entry = dict(url=check["detailsUrl"], status=check["status"],
                     conclusion=check.get("conclusion"), annotations=[])
        if check["status"] == "COMPLETED":
            try:
                annotations = gh("api", "--paginate", f"repos/{REPO}/check-runs/{job[1]}/annotations",
                                 "--jq", ".[] | {path, line: .start_line, level: .annotation_level, message} | @json")
                entry["annotations"] = [json.loads(line) for line in annotations.splitlines()]
            except (ValueError, subprocess.TimeoutExpired):
                entry["error"] = "Annotations unavailable. Open the linked job for details."
        result["ruleReview"].append(entry)
    # gh pr view returns review summaries, but inline findings live on threads.
    owner, name = REPO.split("/")
    query = """
    query($owner: String!, $name: String!, $number: Int!, $endCursor: String) {
      repository(owner: $owner, name: $name) {
        pullRequest(number: $number) {
          reviewThreads(first: 50, after: $endCursor) {
            pageInfo { hasNextPage endCursor }
            nodes {
              path line originalLine isOutdated isResolved
              comments(first: 100) {
                totalCount
                nodes { author { login } body createdAt url }
              }
            }
          }
        }
      }
    }"""
    lines = gh("api", "graphql", "--paginate", "-f", f"query={query}",
               "-f", f"owner={owner}", "-f", f"name={name}", "-F", f"number={number}",
               "--jq", ".data.repository.pullRequest.reviewThreads.nodes[] | @json")
    result["reviewThreads"] = [json.loads(line) for line in lines.splitlines()]
    for thread in result["reviewThreads"]:
        comments = thread["comments"]
        if comments["totalCount"] > len(comments["nodes"]):
            thread["moreRepliesAt"] = result["url"] + "/files"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    begin = actions.add_parser("start", help="Prepare one section or a related batch for one PR")
    begin.add_argument("--size", type=int, choices=SIZES, default=DEFAULT_SIZE,
                       help="Consecutive sections under one heading in one law (default %(default)s)")
    modes = begin.add_mutually_exclusive_group()
    modes.add_argument("--offline", action="store_true", help="No GitHub access or reservation")
    modes.add_argument("--claim", action="store_true", help="Open or resume one PUBLIC GitHub issue")
    actions.add_parser("claim", help="Reserve one assignment in a PUBLIC GitHub issue").add_argument("keys", nargs="+")
    actions.add_parser("check").add_argument("keys", nargs="*")
    actions.add_parser("submit", help="Open one PUBLIC PR from the pushed branch").add_argument("keys", nargs="+")
    status = actions.add_parser("status")
    status.add_argument("--pr", type=int, help="Read a GitHub PR and its review feedback")
    pack = actions.add_parser("stage")
    pack.add_argument("pages", type=int, nargs="+")
    pack.add_argument("--snapshot", type=Path, default=ROOT / "source/wikisource")
    args = parser.parse_args()
    if args.action == "stage":
        return stage(args.snapshot, args.pages)
    if args.action == "status" and args.pr is not None:
        require(args.pr > 0, "Choose a positive PR number")
        print(json.dumps(pr_status(args.pr), ensure_ascii=False, indent=2))
        return
    queue = inventory()
    existing = {p.stem for p in DRAFTS.glob("*.json")}
    if args.action == "start":
        return start(queue, existing, args.offline, args.claim, args.size)
    if args.action == "claim":
        return confirm_claim(queue, args.keys)
    if args.action == "submit":
        return submit(queue, args.keys)
    if args.action == "check":
        return check(queue, args.keys or sorted(existing))
    print(f"{len(queue)} staged numbered sections · {len(existing & queue.keys())} local drafts · "
          f"{len(candidates(queue, existing, {}))} selectable (before reservations)")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
