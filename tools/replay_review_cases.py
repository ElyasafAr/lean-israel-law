"""Prove each saved review case for all omitted inputs using the Lean compiler."""
from concurrent.futures import ThreadPoolExecutor
import subprocess

import review_drafts as review
from validation import ROOT


def proof(key, record, index, case):
    args, params = [], []
    for i, (name, kind) in enumerate(record["facts"].items()):
        if name in case["given"]:
            args.append(str(case["given"][name]).lower())
        else:
            params.append(f"(x{i} : {kind})")
            args.append(f"x{i}")
    fn = f"Draft.{key}.supports"
    value = str(case["supports"]).lower()
    tactic = f"unfold {fn}\n  grind" if params else "decide +kernel"
    return (f"theorem review_{key}_{index} {' '.join(params)} :\n"
            f"    {fn} {' '.join(args)} = {value} := by\n  {tactic}\n")


def main():
    queue = review.contribute.inventory()
    cases = review.load_cases(queue)
    root = ROOT / "build" / "review-cases"
    root.mkdir(exist_ok=True, parents=True)
    files = []
    keys = sorted(cases)
    for start in range(0, len(keys), 200):
        lines = ["import Std"]
        for key in keys[start:start + 200]:
            record = review.rule_drafts.read_draft(review.contribute.DRAFTS / (key + ".json"))
            lines.append(review.rule_drafts.compile_rule(key, queue[key], record))
            for index, case in enumerate(cases[key], 1):
                for name, value in case["given"].items():
                    if record["facts"].get(name) != ("Bool" if type(value) is bool else "Nat"):
                        raise ValueError(f"Remap {key} input {name} before replay")
                lines.append(proof(key, record, index, case))
        path = root / f"Review{len(files)+1:02}.lean"
        path.write_text("\n".join(lines), encoding="utf-8")
        files.append(path)

    def verify(path):
        subprocess.run(["lean", "-DwarningAsError=true", str(path)], check=True,
                       timeout=300, cwd=ROOT)
        print(path.name, "verified", flush=True)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(verify, files))
    print(f"Lean checked {sum(map(len, cases.values()))} cases over {len(keys)} drafts.")


if __name__ == "__main__":
    main()
