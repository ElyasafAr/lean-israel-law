"""GitHub is the reservation ledger and the human review surface. No merge operation."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode

import contribute
from . import ROOT, findings
from .auth import AppToken, request_json
from .validation import canonical


class Conflict(Exception):
    """The assignment can no longer be published safely."""


def source_sha(path):
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def assigned(job):
    return "[Lean] " + " ".join(job["keys"])


def after_write():
    """GitHub's issue and pull listings can briefly lag a successful write."""
    yield
    for delay in (0.5, 1, 2):
        time.sleep(delay)
        yield


class GitHub:
    demo = False

    def __init__(self, repo, login, secret):
        if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo) or not login:
            raise ValueError("Configure a repository and the service account login")
        self.repo, self.login = repo, login
        self.secret = secret if isinstance(secret, AppToken) else Path(secret)
        self.sources = {str(p.relative_to(ROOT)): source_sha(p) for p in
                        (ROOT / "contributions/sources").glob("*.txt")}
        self.sources.update({f: source_sha(ROOT / f) for f in
                             ("tools/rule_drafts.py", "tools/rule_interactions.py",
                              "tools/contribute.py", "lean-toolchain")})

    def api(self, path, method="GET", data=None, *, missing=False):
        app = isinstance(self.secret, AppToken)
        token = self.secret.get() if app else self.secret.read_text(encoding="utf-8").strip()
        if not token:
            raise RuntimeError("Missing publisher credential")
        for attempt in range(2):
            try:
                return request_json("repos/" + self.repo + "/" + path, token, method, data)
            except HTTPError as exc:
                if missing and exc.code == 404:
                    return None
                if not app or attempt or exc.code != 401:
                    raise
                token = self.secret.get(rejected=token)

    def pages(self, path, **params):
        for i in range(1, 101):
            rows = self.api(path + "?" + urlencode(dict(params, per_page=100, page=i)))
            yield from rows
            if len(rows) < 100:
                return
        raise RuntimeError("Incomplete GitHub pagination")

    def snapshot(self):
        commit = self.api("commits/main")
        tree = self.api("git/trees/" + commit["commit"]["tree"]["sha"] + "?recursive=1")
        if tree.get("truncated") is not False or not tree["tree"]:
            raise RuntimeError("Incomplete main tree")
        paths = {row["path"]: row["sha"] for row in tree["tree"] if row["type"] == "blob"}
        if any(paths.get(path) != sha for path, sha in self.sources.items()) or any(
                p.startswith("contributions/sources/") and p.endswith(".txt") and p not in self.sources
                for p in paths):
            raise RuntimeError("Redeploy the current sources and rule compiler")
        existing = {Path(p).stem for p in paths if p.startswith("contributions/drafts/")}
        rows = [dict(number=i["number"], title=i["title"], owner=i["user"]["login"],
                     state=i["state"], created_at=i["created_at"], body=i["body"] or "")
                for i in self.pages("issues", state="open") if "pull_request" not in i]
        return commit["sha"], existing, contribute.live_claims(rows, datetime.now(timezone.utc))

    def reserve(self, job, title):
        keys = job["keys"]
        marker = "<!-- intake:" + job["id"] + " -->"

        def inspect():
            _, existing, held = self.snapshot()
            if existing.intersection(keys):
                raise Conflict("A section has already landed. Pick another assignment.")
            issue = next((held[k] for k in keys if k in held), None)
            if issue and (issue["owner"] != self.login or marker not in issue["body"]
                          or issue["title"] != assigned(job)):
                raise Conflict("Another volunteer reserved one of these sections. Pick again.")
            return issue

        issue = inspect()
        if not issue:
            created = self.api("issues", "POST", dict(title=assigned(job), body=(
                f"{marker}\n{title}\n\nVolunteer reservation. Expires seven days after opening.")))
            try:
                for _ in after_write():
                    issue = inspect()
                    if issue:
                        break
            except Conflict:
                self.api(f"issues/{created['number']}", "PATCH", {"state": "closed"})
                raise
            if not issue or issue["number"] != created["number"]:
                raise RuntimeError("Unconfirmed reservation")
        return issue["number"], int(datetime.fromisoformat(
            issue["created_at"].replace("Z", "+00:00")).timestamp()) + 7 * 86400

    def publish(self, job, title):
        """Fast-forward our own branch. Recover safely after a lost API response."""
        main, existing, held = self.snapshot()
        if existing.intersection(job["keys"]):
            raise Conflict("A section has already landed. Ask a maintainer to reconcile this submission.")
        for key in job["keys"]:
            reservation = held.get(key)
            if not reservation and job["pr"]:
                continue  # A requested revision may outlive the initial seven days.
            if not reservation or reservation["number"] != job["issue"] or reservation["owner"] != self.login:
                raise Conflict("This assignment is no longer reserved for you.")
        branch = "codex/intake-" + job["id"]
        owner = self.repo.split("/")[0]

        def find_pull():
            pulls = list(self.pages("pulls", state="all", head=owner + ":" + branch))
            pr = pulls[0] if pulls else None
            if len(pulls) > 1 or (pr and (pr["state"] != "open" or pr["base"]["ref"] != "main"
                    or pr["user"]["login"] != self.login or pr["head"]["repo"]["full_name"] != self.repo)):
                raise Conflict("The reviewer changed or closed this submission. Contact the maintainer.")
            return pr

        pr = find_pull()
        if job["pr"] and (not pr or pr["number"] != job["pr"]):
            raise Conflict("Review no longer matches this assignment.")
        files = [{"path": f"contributions/drafts/{key}.json", "type": "blob", "mode": "100644",
                  "content": canonical(job["drafts"][key])} for key in job["keys"]]
        digest = hashlib.sha256(json.dumps(files).encode()).hexdigest()
        message = f"Volunteer submission {job['id']} revision {job['version']}\n\nIntake: {digest}"
        ref = self.api("git/ref/heads/" + branch, missing=True)
        head = ref["object"]["sha"] if ref else None
        if head != job["head"]:
            # No force pushes. Only reuse the precise commit from an interrupted attempt.
            prior = self.api("git/commits/" + head) if head else None
            if not prior or prior["message"] != message or (job["head"] and
                    [p["sha"] for p in prior["parents"]] != [job["head"]]):
                raise Conflict("A maintainer edited this branch. Your work is saved for reconciliation.")
        else:
            parent = head or main
            base = self.api("git/commits/" + parent)["tree"]["sha"]
            tree = self.api("git/trees", "POST", {"base_tree": base, "tree": files})
            commit = self.api("git/commits", "POST", dict(message=message, tree=tree["sha"], parents=[parent]))
            head = commit["sha"]
            if ref:
                self.api("git/refs/heads/" + branch, "PATCH", {"sha": head, "force": False})
            else:
                self.api("git/refs", "POST", {"ref": "refs/heads/" + branch, "sha": head})
        if not pr:
            credit = "Contributor: " + job["credit"] if job["credit"] else "Anonymous contribution"
            body = (f"Closes #{job['issue']}\n\n{credit}\n\n"
                    "Submitted through volunteer intake. May include AI assistance. "
                    "Lean checked the rules and examples. Human interpretation review remains open.\n\n"
                    + "\n".join(f"- [{key}](https://github.com/{self.repo}/blob/{branch}/contributions/drafts/{key}.json)"
                                for key in job["keys"]))
            pr = self.api("pulls", "POST", dict(title=title[:245], body=body, base="main", head=branch))
        # A successful ref update does not mean the reviewer sees the new commit yet.
        # If visibility lags beyond this window the durable worker retries the same
        # revision, recovering the existing commit by its message and parent above.
        for _ in after_write():
            visible = find_pull()
            if visible and visible["number"] == pr["number"] and visible["head"]["sha"] == head:
                return pr["number"], head
        raise RuntimeError("Unconfirmed review revision")

    def finding_review(self, job):
        """Publish once per report/version and sync the human review on that same issue."""
        number, version = job["issue"], job["version"]
        marker = findings.marker(job, 1)

        def ours(row, prefix=marker):
            return row["user"]["login"] == self.login and (row.get("body") or "").startswith(prefix)

        if number:
            issue = self.api(f"issues/{number}")
            if issue["number"] != number or "pull_request" in issue or not ours(issue):
                raise Conflict("The original report changed. Contact a maintainer.")
        else:
            # Recover a write interrupted after GitHub received it, including an already closed issue.
            since = datetime.fromtimestamp(job["created"] - 300, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            matches = [i for i in self.pages("issues", state="all", creator=self.login, since=since)
                       if "pull_request" not in i and ours(i)]
            if len(matches) > 1:
                raise Conflict("Multiple reviews found. Contact a maintainer.")
            if matches:
                issue = matches[0]
            else:
                title = f"[finding-{job['finding']['type']}] {job['finding']['title']} · row {job['finding']['line']}"
                issue = self.api("issues", "POST", dict(title=title[:240], body=findings.message(job, self.repo)))
            number = issue["number"]

        comments = list(self.pages(f"issues/{number}/comments"))
        boundary = 0
        if version > 1:
            prefix = findings.marker(job, version)
            posted = next((c for c in comments if ours(c, prefix)), None)
            if not posted:
                if issue["state"] != "open" or issue.get("locked") or job["state"] != "publishing":
                    raise Conflict("The review changed. Your latest edit could not be confirmed.")
                posted = self.api(f"issues/{number}/comments", "POST", {"body": findings.message(job, self.repo)})
            boundary = posted["id"]

        feedback = [dict(author=c["user"]["login"], text=c["body"][:4000], key="",
                         at=c["created_at"], current=c["id"] > boundary) for c in comments
                    if c.get("author_association") in ("OWNER", "MEMBER", "COLLABORATOR")
                    and c["user"]["login"] != self.login and c.get("body")]
        if issue["state"] == "closed":
            state = "resolved" if issue.get("state_reason") == "completed" else "closed"
        else:
            state = "feedback" if any(c["current"] for c in feedback) else "in_review"
        return number, state, feedback[-80:]

    def review(self, job):
        n = job["pr"]
        pr = self.api(f"pulls/{n}")
        feedback = []
        decisions = {}
        for path in (f"issues/{n}/comments", f"pulls/{n}/comments", f"pulls/{n}/reviews"):
            for row in self.pages(path):
                if row.get("author_association") not in ("OWNER", "MEMBER", "COLLABORATOR"):
                    continue
                if row["user"]["login"] == self.login:
                    continue
                current = row.get("commit_id", job["head"]) == job["head"]
                if current and row.get("state") in ("CHANGES_REQUESTED", "APPROVED", "DISMISSED"):
                    decisions[row["user"]["login"]] = row["state"]
                if row.get("body"):
                    feedback.append(dict(author=row["user"]["login"], text=row["body"][:4000],
                                         key=Path(row.get("path", "")).stem,
                                         at=row.get("submitted_at") or row.get("created_at", ""),
                                         current=current))
        feedback.sort(key=lambda r: r["at"])
        if pr["merged_at"]:
            state = "merged"
        elif pr["state"] == "closed":
            state = "closed"
        else:
            state = "changes_requested" if "CHANGES_REQUESTED" in decisions.values() else "in_review"
        return state, feedback[-80:]
