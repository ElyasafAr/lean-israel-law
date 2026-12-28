"""Select one ordinary volunteer batch from a complete base-to-merge tree diff.

Run from a trusted archive of the merge commit's first parent. The output is
only a list of section IDs. Approval still requires Rule review and Lean.
"""
import argparse
from pathlib import Path
import re
import subprocess

import contribute
from rule_interactions import RULES


ADDITION = re.compile(rb":000000 100644 (?:0{40} [0-9a-f]{40}|0{64} [0-9a-f]{64}) A")
DRAFT = re.compile(rb"contributions/drafts/(" + contribute.KEY.encode("ascii") + rb")\.json")
LINKED = {key for key, _ in RULES.values()}


def additions(raw):
    """An empty result requests the full suite. Paths stay NUL-delimited bytes."""
    records = raw.split(b"\0")
    if records.pop() or len(records) not in {2 * size for size in contribute.SIZES}:
        return set()
    keys = set()
    for meta, path in zip(records[::2], records[1::2]):
        match = DRAFT.fullmatch(path)
        if not match or not ADDITION.fullmatch(meta):
            return set()
        keys.add(match[1].decode("ascii"))
    if len(keys) != len(records) // 2 or keys & LINKED:
        return set()
    return keys


def batch(repo, base, head):
    # No path filter or rename detection. A move must expose its deletion as well.
    diff = subprocess.check_output(
        ["git", "-C", str(repo), "diff", "--raw", "-z", "--no-renames", "--no-abbrev",
         "--no-ext-diff", "--no-textconv", "--ignore-submodules=none", base, head, "--"],
        timeout=30)
    keys = additions(diff)
    if not keys:
        return []
    queue = contribute.inventory()
    available = keys.intersection(contribute.candidates(queue, set(), {}))
    # batches checks adjacency, source and heading. Return source order, not Git's.
    return next(contribute.batches(queue, available, len(keys)), [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("base")
    parser.add_argument("head")
    args = parser.parse_args()
    try:
        keys = batch(args.repo, args.base, args.head)
    except (ValueError, OSError, subprocess.SubprocessError):
        # Missing history or a broken index can never opt a change into fast CI.
        keys = []
    if keys:
        print("keys=" + " ".join(keys))


if __name__ == "__main__":
    main()
