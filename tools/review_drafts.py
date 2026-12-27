"""Test proposed rules against independent cases and changes their examples miss."""
import argparse
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys

try:
    import z3
except ModuleNotFoundError:
    sys.exit("Install the review dependencies with python3 -m pip install -r tools/requirements-discovery.txt")

import contribute
from discovery_solver import translate
import rule_drafts
import translation_reference as reference
from validation import ROOT, require

DIRECTORY = "contributions/drafts"
CASES = ROOT / "contributions/review-cases.json"
TIMEOUT_MS = 2000


def load_cases(queue, path=CASES):
    """Reviewer expectations belong to the trusted checkout, separate from the draft."""
    suite = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=rule_drafts.unique_fields)
    for key, entry in suite.items():
        require(key in queue and entry["source"] == queue[key]["source"], f"Refresh review cases for {key}")
        require(isinstance(entry["cases"], list) and entry["cases"], f"No cases for {key}")
        for case in entry["cases"]:
            require(case.keys() == {"given", "supports", "reason"} and type(case["supports"]) is bool
                    and isinstance(case["reason"], str) and case["reason"].strip()
                    and isinstance(case["given"], dict) and case["given"]
                    and all(re.fullmatch(r"[a-z][A-Za-z0-9_]{0,63}", name)
                            and (type(v) is bool or (type(v) is int and 0 <= v <= 10**9))
                            for name, v in case["given"].items()), f"Invalid review case for {key}")
    return {key: entry["cases"] for key, entry in suite.items()}


def finding(code, field, message, *, level="error", **details):
    return dict(code=code, field=field, message=message, level=level, **details)


def ignored_guards(draft):
    """Force all occurrences of a guard to a constant, including comparisons."""
    text = draft["when"]

    def guard(node):
        return isinstance(node, ast.Compare) or (
            isinstance(node, ast.Name) and draft["facts"][node.id] == "Bool")

    class Replace(ast.NodeTransformer):
        def __init__(self, target, fixed):
            self.target = target
            self.fixed = fixed

        def visit(self, node):
            if guard(node) and ast.unparse(node) == self.target:
                # The reference language has comparisons but no Boolean literals.
                return ast.parse("0 == 0" if self.fixed else "0 != 0", mode="eval").body
            return super().visit(node)

    targets = dict.fromkeys(ast.unparse(n) for n in ast.walk(ast.parse(text, mode="eval")) if guard(n))
    for target in targets:
        for fixed in (False, True):
            variant = Replace(target, fixed).visit(ast.parse(text, mode="eval"))
            yield f"always treat {target} as {str(fixed).lower()}", ast.unparse(variant)


def gap(case):
    # A valid Nat witness may exceed the example format. Don't demand an impossible test.
    large = any(v > 10**9 for v in case["input"].values())
    kind = case["kind"]
    change = "if we " + kind if kind.startswith("always treat") else f"after a {kind} change"
    action = ("Witness exceeds the example limit. Review the model bounds." if large else
              "Check this input against the source, then correct the rule or add a distinguishing test.")
    return finding("coverage", "examples", f"All examples still pass {change}. {action}",
                   level="warning" if large else "error", input=case["input"],
                   current=case["supports"], alternative=case["mutant"], variant=case["when"])


def scope_checks(draft, cases):
    """A partial case must hold under every completion over the declared fact types."""
    facts = draft["facts"]
    symbols = {name: (z3.Bool if kind == "Bool" else z3.Int)(f"v{i}")
               for i, (name, kind) in enumerate(facts.items())}
    solver = z3.Solver()
    solver.set(timeout=TIMEOUT_MS)
    solver.add(*(x >= 0 for x in symbols.values() if z3.is_int(x)))
    when = translate(draft["when"], facts, symbols)

    def possible(*constraints):
        status = solver.check(*constraints)
        require(status != z3.unknown, "Solver inconclusive. Ask a reviewer to inspect this condition.")
        return status == z3.sat

    def witness():
        model = solver.model()
        inputs = {}
        for name, sym in symbols.items():
            value = model.eval(sym, model_completion=True)
            inputs[name] = z3.is_true(value) if z3.is_bool(sym) else value.as_long()
        return inputs

    for case in cases:
        given, expected = case["given"], case["supports"]
        changed = [n for n, v in given.items() if facts.get(n) != ("Bool" if type(v) is bool else "Nat")]
        if changed:
            yield finding("case-mapping", "facts", "Ask a reviewer to remap missing or retyped inputs: "
                          + ", ".join(changed), given=given)
            continue
        if possible(when != expected, *(symbols[n] == v for n, v in given.items())):
            inputs = witness()
            actual = reference.evaluate(draft["when"], facts, inputs)
            require(actual != expected, "Reviewer case did not reproduce in the reference evaluator")
            yield finding("review-case", "when", case["reason"] + " Correct the rule or explain the "
                          "scope change to a reviewer.", input=inputs, expected=expected, actual=actual)

    necessary = translate(draft["requires"], facts, symbols)
    if not possible(z3.Not(necessary)):
        yield finding("vacuous-requirement", "requires", "This holds for every input. "
                      "Choose a necessary condition that could actually fail.")
    for name, x in symbols.items():
        # If two Nat values differ in outcome, some adjacent pair does too.
        other = z3.Not(x) if z3.is_bool(x) else x + 1
        if not possible(when != z3.substitute(when, (x, other))):
            yield finding("inactive-fact", "when", f"Changing {name} alone can never change support. "
                          "Check the guard or explain why this is intentional.", level="warning")


def review(key, packet, draft, cases):
    rule_drafts.compile_rule(key, packet, draft)
    try:
        result = reference.analyze(draft, timeout_ms=TIMEOUT_MS, extra_variants=ignored_guards(draft))
    except reference.Counterexample as exc:
        return [finding("assertion", exc.field, str(exc) + " Check the rule against the source.",
                        input=exc.inputs, expected=exc.expected, actual=exc.actual)]
    findings = list(scope_checks(draft, cases))
    findings.extend(gap(case) for case in result["gaps"])
    return findings


def changed_drafts(repo, base, head):
    """Inspect blobs, never the submitted working tree, filters, links or programs."""
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], timeout=30)

    base, head = [git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()
                  for ref in (base, head)]
    raw = git("diff", "--raw", "--no-ext-diff", "--no-renames", "--no-abbrev", "-z",
              base, head, "--", DIRECTORY)
    items = iter(raw.split(b"\0")[:-1])
    for meta in items:
        path = next(items)
        _, mode, _, oid, status = meta.split()
        if status == b"D":
            continue
        match = re.fullmatch(rf"{DIRECTORY}/({contribute.KEY})\.json", path.decode("utf-8"))
        require(match and mode == b"100644", "Expected ordinary contributions/drafts/KEY.json files")
        require(int(git("cat-file", "-s", oid)) <= 32768, f"{match[1]} exceeds 32 KiB")
        yield match[1], git("cat-file", "blob", oid)


def local_drafts(keys):
    for key in keys:
        require(re.fullmatch(contribute.KEY, key), "Expected a section key such as R2934042L109")
        path = contribute.DRAFTS / (key + ".json")
        require(not path.is_symlink() and path.is_file() and path.stat().st_size <= 32768,
                f"{key} must be an ordinary file of at most 32 KiB")
        yield key, path.read_bytes()


def inspect(drafts, queue, suite):
    for key, raw in drafts:
        try:
            require(key in queue, "Unknown source key. Check the pinned source in the base branch.")
            draft = json.loads(raw.decode("utf-8"), object_pairs_hook=rule_drafts.unique_fields)
            findings = review(key, queue[key], draft, suite.get(key, []))
        except (ValueError, RecursionError, OverflowError) as exc:
            findings = [finding("invalid", "draft", str(exc)[:500])]
        for issue in findings:
            match = re.search(rb'"' + issue["field"].encode() + rb'"\s*:', raw)
            issue["line"] = raw.count(b"\n", 0, match.start()) + 1 if match else 1
        yield dict(key=key, file=f"{DIRECTORY}/{key}.json", cases=len(suite.get(key, [])),
                   findings=findings, command=f"python3 tools/review_drafts.py {key}")


def describe(issue):
    details = {k: issue[k] for k in ("input", "expected", "actual", "current", "alternative", "variant")
               if k in issue}
    suffix = " " + json.dumps(details, ensure_ascii=True) if details else ""
    return f"[{issue['code']}] {issue['message']}{suffix}"


def report(rows, github=False):
    summary = ["## Rule review", "", "Passing checks still require human review of the Hebrew.", ""]
    for row in rows:
        summary.append(f"### {row['key']} · {row['cases']} reviewer cases on file")
        for issue in row["findings"]:
            text = describe(issue)
            location = f"{row['file']}:{issue['line']}"
            if github:
                escaped = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
                print(f"::{issue['level']} file={row['file']},line={issue['line']}::{escaped} {row['command']}")
            else:
                print(f"{location} {issue['level']} {text}")
            summary.extend(["", "    " + issue["level"] + " " + " ".join(issue["message"].splitlines())])
            for label in ("input", "expected", "actual", "current", "alternative", "variant"):
                if label in issue:
                    summary.append(f"    {label} = {json.dumps(issue[label])}")
        summary.extend(["", "    " + row["command"], ""])
    if github:
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
            stream.write("\n".join(summary)[:200000] + "\n")
    print(f"Tested {len(rows)} draft(s). Human interpretation review remains open.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keys", nargs="*")
    parser.add_argument("--diff", nargs=2, metavar=("BASE", "HEAD"))
    parser.add_argument("--repo", type=Path, default=ROOT)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true")
    mode.add_argument("--github", action="store_true")
    args = parser.parse_args()
    if bool(args.keys) == bool(args.diff):
        parser.error("Pass draft keys or --diff BASE HEAD")
    drafts = changed_drafts(args.repo, *args.diff) if args.diff else local_drafts(args.keys)
    queue = contribute.inventory()
    rows = list(inspect(drafts, queue, load_cases(queue)))
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        report(rows, args.github)
    return int(any(i["level"] == "error" for r in rows for i in r["findings"]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
