"""Publish the three verified runs together, keeping the Lean files standalone."""
import json
import shutil
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from consequence_audit import DIRECTORY, SOURCE_COMMIT, run
from interaction_cases import verify
from interaction_screen import replay_pairs, run as screen
from validation import ROOT


def package():
    main = ROOT / "build/consequences"
    extra = ROOT / "build/collision"
    # A failed replay must never be packaged from stale build output.
    run(main)
    verify(extra)
    screen(extra, revision=SOURCE_COMMIT)
    replay_pairs(extra)
    dest = ROOT / "site-src"
    report = main / "audit.json"
    payload = json.loads(report.read_text(encoding="utf-8"))
    print(payload["summary"])
    files = [report, main / "Consequences.lean", ROOT / "lean-toolchain", ROOT / "NOTICE.md", ROOT / "LICENSE"]
    files.extend(extra / name for name in ("Pairs.lean", "Scenarios.lean", "cases.json", "screen.json",
                                           "pairs.csv", "restrictions.json"))
    files.extend(sorted(DIRECTORY.glob("*.tsv")))
    files.extend(sorted(DIRECTORY.glob("*.json")))
    files.extend([DIRECTORY / "README.md", DIRECTORY / "snapshot.sha256"])
    archive = main / "consequences-evidence.zip"
    with ZipFile(archive, "w") as z:
        for file in files:
            z.writestr(ZipInfo(file.name), file.read_bytes(), compress_type=ZIP_DEFLATED)
    shutil.copyfile(archive, dest / archive.name)
    shutil.copyfile(report, dest / "consequences-data.json")


if __name__ == "__main__":
    package()
