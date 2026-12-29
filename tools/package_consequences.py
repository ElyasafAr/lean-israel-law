"""Publish verified consequences, structural screen, examples and mutation checks together."""
from concurrent.futures import ThreadPoolExecutor
import json
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from consequence_audit import DIRECTORY, SOURCE_COMMIT
from interaction_cases import verify
from interaction_screen import read_all
from rule_drafts import compile_rule
from validation import ROOT, require


def replay_examples(main):
    drafts, packets = read_all()
    keys = list(drafts)
    proofs = []
    for start in range(0, len(keys), 400):
        path = main / f"Rules{len(proofs)+1:02}.lean"
        lines = [compile_rule(k, packets[k], drafts[k]) for k in keys[start:start+400]]
        path.write_text("import Std\n" + "\n".join(lines), encoding="utf-8")
        proofs.append(path)

    def verify_shard(path):
        subprocess.run(["lean", "-DwarningAsError=true", str(path)], cwd=ROOT, check=True, timeout=600)
        print(path.name, "checked", flush=True)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(verify_shard, proofs))
    return proofs


def run_screen(name, command):
    subprocess.run(command, cwd=ROOT, check=True)
    if name == "corpus_interactions":
        subprocess.run([sys.executable, "-u", str(ROOT/"tools/opponent_search.py")], cwd=ROOT, check=True)


def package():
    main = ROOT / "build/consequences"
    extra = ROOT / "build/collision"
    mutations = main / "discovery"
    main.mkdir(parents=True, exist_ok=True)

    # Fresh runs only. Do not publish any files if one of the checks fails.
    with ThreadPoolExecutor(max_workers=3) as pool:
        runs = []
        # Z3 uses a global context. Run the independent solver jobs in separate processes.
        for name in ("corpus_interactions", "consequence_audit", "interaction_screen",
                     "reference_screen", "interaction_triples", "revision_screen", "discover"):
            args = {"discover": ["--output", str(mutations)],
                    "interaction_screen": ["--revision", SOURCE_COMMIT]}.get(name, [])
            runs.append(pool.submit(run_screen, name, [sys.executable, "-u", str(ROOT/"tools"/(name+".py")), *args]))
        proofs = replay_examples(main)
        for task in runs:
            task.result()
    verify(extra)
    dest = ROOT / "site-src"
    report = main / "audit.json"
    payload = json.loads(report.read_text(encoding="utf-8"))
    structural = json.loads((extra/"screen.json").read_text())
    discovery = json.loads((mutations/"discovery.json").read_text())
    require(structural["revision"] == SOURCE_COMMIT and structural["drafts"] == len(payload["rules"])
            and discovery["rules"].keys() == payload["rules"].keys(), "Audit snapshots disagree")
    candidates = json.loads((ROOT/"build/candidates/candidates.json").read_text())
    refs = json.loads((ROOT/"build/references/references.json").read_text())
    triples = json.loads((ROOT/"build/triples/triples.json").read_text())
    require(refs["digest"] == payload["digest"] and refs["coverage"].keys() == payload["rules"].keys(),
            "Reference snapshot differs")
    # Keep the detailed four-way models in the ZIP. Index each candidate under
    # the rule that nominated it so that every draft has an inspectable path.
    for row in candidates["pairs"]:
        for key, label, score in row["selected"]:
            entry = payload["rules"][key]
            record = dict(peer=next(k for k in row["keys"] if k != key),
                          proof=row["proof"], kind=label, score=score, terms=row["signals"],
                          links=row["links"], modes=row["opposing"],
                          possible=[state for state,value in row["models"].items() if value is not None])
            entry.setdefault("comparisons", []).append(record)
    for key, rule in payload["rules"].items():
        require(rule.get("comparisons"), "Missing candidate coverage")
        edges = refs["coverage"][key]
        rule["references"] = {f:edges[f] for f in ("incoming","outgoing") if edges[f]}
    revisions = json.loads((ROOT/"build/revisions/revisions.json").read_bytes())
    require(set(payload["wave"]["revised"]) == revisions["rules"].keys(), "Revision cohort drift")
    payload["wave"]["differences"] = revisions["summary"]
    for key, record in revisions["rules"].items():
        payload["rules"][key]["revisionTest"] = {k:v for k,v in record.items() if k!="models"}
    reviewed = [r for r in refs["pairs"] if r["bridge"]]
    payload.update(screen=structural, discovery=discovery["summary"], candidates=candidates["summary"],
                   references=refs["summary"], bridges=reviewed, triples=triples)
    from pair_review import integrate
    integrate(payload, candidates, refs, main)
    import opponent_search
    opponent_search.integrate(payload, ROOT/"build/opponents/opponents.json")
    import overlap_review
    overlap_review.integrate(payload, ROOT/"build/overlaps")
    import legal_risks
    risk_files = legal_risks.integrate(payload, ROOT/"build/risks")
    import gap_review
    risk_files.extend(gap_review.integrate(payload, ROOT/"build/gap-review"))
    report.write_text(json.dumps(payload,ensure_ascii=False,separators=(",",":"))+"\n", encoding="utf-8")
    files = [report, main/"PairReview.lean", main/"pair-controls.json", main/"Consequences.lean", ROOT/"lean-toolchain", ROOT/"NOTICE.md", ROOT/"LICENSE"]
    files.extend(proofs)
    files.extend(risk_files)
    for folder, proof in (("overlaps","OverlapReview"),("opponents","OpponentSearch"),("revisions","Revisions"),("candidates","Candidates"),("references","References"),("triples","Triples")):
        files.extend([ROOT/"build"/folder/(folder+".json"), ROOT/"build"/folder/(proof+".lean")])
    files.extend(extra / name for name in ("Pairs.lean", "Scenarios.lean", "cases.json", "screen.json",
                                           "pairs.csv", "restrictions.json", "factors.json"))
    files.extend(mutations / name for name in ("discovery.json", "examples.json", "Discovery.lean",
                                               "Interactions.lean", "Inactive.lean", "Requirements.lean"))
    for pattern in ("*.tsv", "*.json", "*.sha256", "README.md"):
        files.extend(sorted(DIRECTORY.glob(pattern)))
    archive = main / "consequences-evidence.zip"
    with ZipFile(archive, "w") as z:
        for file in files:
            z.writestr(ZipInfo(file.name), file.read_bytes(), compress_type=ZIP_DEFLATED)
    shutil.copyfile(archive, dest / archive.name)
    shutil.copyfile(report, dest / "consequences-data.json")


if __name__ == "__main__":
    package()
