FROM python:3.12-slim-bookworm AS inference
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake ninja-build
RUN CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON -DGGML_METAL=OFF" \
    CMAKE_BUILD_PARALLEL_LEVEL=4 python -m pip wheel --no-cache-dir --no-deps -w /wheel \
    "https://files.pythonhosted.org/packages/d7/0f/b26ceec20294f5d592ac137ccc2f10e91fa1f35bb8555906b5718a625ac1/llama_cpp_python-0.3.19.tar.gz#sha256=6816e4a0a74ae9a356e7a0546e13147543f01f695c86a28d940e4b86519acf13"

FROM python:3.12-slim-bookworm AS weights
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl
RUN curl --fail --silent --show-error --location --retry 4 --proto '=https' \
    "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf" -o /law.gguf \
    && echo "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597  /law.gguf" | sha256sum -c -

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
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgmp10 libstdc++6 libgomp1 gosu \
    && rm -rf /var/lib/apt/lists/* && useradd -r -u 10001 -M -d /tmp intake
ENV PATH="/opt/lean/bin:${PATH}" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 INTAKE_DB=/data/intake.sqlite
WORKDIR /app
COPY intake/requirements.txt intake/
RUN python -m pip install --no-cache-dir -r intake/requirements.txt
COPY --from=inference /wheel /wheel
RUN python -m pip install --no-cache-dir /wheel/*.whl
COPY --from=prover /opt/lean /opt/lean
COPY --from=weights /law.gguf /opt/law.gguf
ENV INTAKE_HEBREW_MODEL=/opt/law.gguf
RUN gosu intake python -c "from llama_cpp import Llama; m = Llama('/opt/law.gguf', n_ctx=512, n_threads=2, verbose=False); assert m.tokenize('חוק'.encode())"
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
COPY intake/receipt_v1 intake/receipt_v1/
COPY tools/Discovered.lean tools/
COPY case_law/decisions.json case_law/gantz-series.json case_law/
RUN gosu intake lean --version && gosu intake python -c "from intake.findings import catalog; import contribute; from intake.validation import lean; assert catalog() and contribute.inventory() and not lean('example : 2 + 2 = 4 := by decide')"
CMD ["sh", "intake/start.sh"]
