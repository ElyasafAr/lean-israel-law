#!/usr/bin/env bash
# Export only the runtime inputs from a committed revision. No .git, local files or credentials.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev="$(git rev-parse --verify "${1:-HEAD}^{commit}")"
out="$(mktemp -d "${TMPDIR:-/tmp}/lean-intake.XXXXXXXX")"
git archive "$rev" -- \
  intake/Dockerfile intake/start.sh intake/requirements.txt 'intake/*.py' intake/static \
  tools/contribute.py tools/parse.py tools/rule_drafts.py tools/rule_interactions.py \
  tools/validation.py tools/RuleInteractions.lean lean-toolchain \
  docs/data/laws.json docs/data/search/manifest.json contributions/sources \
  docs/data/evidence docs/data/results.json tools/finding_categories.json \
  site-src/mark.svg site-src/reading.webp site-src/fonts LICENSE NOTICE.md | tar -x -C "$out"
cp "$out/intake/Dockerfile" "$out/Dockerfile"
# The production queue reads accepted section IDs live from main. Only the
# cross-section proofs need draft contents baked into the image.
python3 -I -B - "$out" "$rev" <<'PY'
import pathlib, subprocess, sys
root = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(root / "tools"))
from rule_interactions import RULES

for key, _ in RULES.values():
    name = f"contributions/drafts/{key}.json"
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(subprocess.check_output(["git", "show", f"{sys.argv[2]}:{name}"]))
PY
printf '%s\n' "$out"
