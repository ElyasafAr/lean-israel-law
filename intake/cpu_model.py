"""Isolated CPU inference. Read one JSON request on stdin and exit after one answer."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

REVISION = "qwen3-4b-instruct-2507:3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
LOCK = threading.Lock()


def configured():
    path = os.environ.get("INTAKE_HEBREW_MODEL")
    return path and Path(path).is_file()


def infer(instructions, data):
    from rule_drafts import unique_fields
    with LOCK:
        proc = subprocess.run(
            [sys.executable, "-IB", __file__, os.environ["INTAKE_HEBREW_MODEL"]],
            input=json.dumps([instructions, data], ensure_ascii=False).encode(),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=130,
            env={"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": "/tmp",
                 "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "4"})
    return json.loads(proc.stdout.decode(), object_pairs_hook=unique_fields)


def complete(model, instructions, data):
    # Qwen3 Instruct ChatML. No user content can introduce a role token.
    source = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    prompt = ("<|im_start|>system\n" + instructions + "<|im_end|>\n"
              "<|im_start|>user\n" + source + "<|im_end|>\n<|im_start|>assistant\n{")
    tokens = model.tokenize(prompt.encode(), add_bos=False, special=True)
    if len(tokens) > model.n_ctx() - 300:
        return '{"effect":"clarify"}'
    out = model(tokens, max_tokens=290, temperature=0, stop=["<|im_end|>"])
    return "{" + out["choices"][0]["text"].strip()


if __name__ == "__main__":
    from llama_cpp import Llama
    engine = Llama(model_path=sys.argv[1], n_ctx=4096, n_gpu_layers=0, n_threads=4,
                   n_threads_batch=4, verbose=False, seed=1)
    print(complete(engine, *json.load(sys.stdin.buffer)))
