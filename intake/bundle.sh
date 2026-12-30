#!/usr/bin/env bash
# Export only the runtime inputs from a committed revision. No .git, local files or credentials.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev="$(git rev-parse --verify "${1:-HEAD}^{commit}")"
out="$(mktemp -d "${TMPDIR:-/tmp}/lean-intake.XXXXXXXX")"
git archive "$rev" -- \
  case_law/decisions.json case_law/gantz-series.json tools/Discovered.lean intake/Dockerfile intake/start.sh intake/requirements.txt 'intake/*.py' intake/static intake/receipt_v1 \
  tools/contribute.py tools/parse.py tools/rule_drafts.py tools/rule_interactions.py \
  tools/validation.py tools/RuleInteractions.lean tools/Gantz.lean tools/Rolling.lean lean-toolchain \
  docs/data/laws.json docs/data/search/manifest.json contributions/sources contributions/drafts \
  docs/data/evidence docs/data/results.json tools/finding_categories.json \
  site-src/mark.svg site-src/reading.webp site-src/fonts LICENSE NOTICE.md | tar -x -C "$out"
cp "$out/intake/Dockerfile" "$out/Dockerfile"
printf '%s\n' "$out"
