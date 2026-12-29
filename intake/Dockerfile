FROM python:3.12-slim-bookworm AS prover
WORKDIR /build
COPY lean-toolchain .
# Linux x86_64 release. Update the checksum with the toolchain pin.
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl zstd \
    && version="$(sed -n 's|^leanprover/lean4:v||p' lean-toolchain)" \
    && curl --fail --silent --show-error --location --retry 4 --proto '=https' \
        "https://github.com/leanprover/lean4/releases/download/v${version}/lean-${version}-linux.tar.zst" -o lean.tar.zst \
    && echo "7b808df6098591a7f3ce1d473e7a6d55043683fc9fb35242db744ce871f25a43  lean.tar.zst" | sha256sum -c - \
    && mkdir /opt/lean && tar -xf lean.tar.zst -C /opt/lean --strip-components=1

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgmp10 libstdc++6 gosu \
    && rm -rf /var/lib/apt/lists/* && useradd -r -u 10001 -M -d /tmp intake
ENV PATH="/opt/lean/bin:${PATH}" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 INTAKE_DB=/data/intake.sqlite
WORKDIR /app
COPY intake/requirements.txt intake/
RUN python -m pip install --no-cache-dir -r intake/requirements.txt
COPY --from=prover /opt/lean /opt/lean
COPY tools/contribute.py tools/parse.py tools/rule_drafts.py tools/rule_interactions.py tools/RuleInteractions.lean tools/Gantz.lean tools/Rolling.lean tools/validation.py tools/
COPY docs/data/laws.json docs/data/
COPY docs/data/search/manifest.json docs/data/search/
COPY docs/data/results.json docs/data/
COPY docs/data/evidence docs/data/evidence/
COPY tools/finding_categories.json tools/
COPY contributions/sources contributions/sources/
COPY contributions/drafts contributions/drafts/
COPY site-src/mark.svg site-src/reading.webp site-src/
COPY site-src/fonts site-src/fonts/
COPY lean-toolchain LICENSE NOTICE.md ./
COPY intake/*.py intake/start.sh intake/
COPY intake/static intake/static/
COPY tools/Discovered.lean tools/
COPY case_law/decisions.json case_law/gantz-series.json case_law/
RUN gosu intake lean --version && gosu intake python -c "from intake.findings import catalog; import contribute; from intake.validation import lean; assert catalog() and contribute.inventory() and not lean('example : 2 + 2 = 4 := by decide')"
CMD ["sh", "intake/start.sh"]
