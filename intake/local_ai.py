"""One offline model process per private submission, shared by the legal workflows."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".intake-state"
PYTHON = LOCAL / "gantz-mlx/bin/python"
WEIGHTS = LOCAL / "gantz-model"
REVISION = "50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b"


def revision():
    if os.environ.get("INTAKE_HEBREW_MODEL"):
        from . import cpu_model
        return cpu_model.REVISION
    return REVISION


def available():
    return PYTHON.is_file() and (WEIGHTS / "model.safetensors").is_file()


def infer(instructions, data):
    if os.environ.get("INTAKE_HEBREW_MODEL"):
        from . import cpu_model
        return cpu_model.infer(instructions, data)
    env = {k: os.environ[k] for k in ("HOME", "PATH", "TMPDIR", "LANG") if k in os.environ}
    env.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
    result = subprocess.run([str(PYTHON), "-I", "-B", __file__],
                            input=json.dumps([instructions, data], ensure_ascii=False).encode(),
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=90, check=True, cwd=ROOT, env=env)
    from rule_drafts import unique_fields
    return json.loads(result.stdout.decode().strip(), object_pairs_hook=unique_fields)


def generate(model, tokenizer, instructions, data):
    from mlx_lm import generate as complete
    content = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    prompt = tokenizer.apply_chat_template([{"role": "system", "content": instructions},
                                            {"role": "user", "content": content}],
                                           tokenize=False, add_generation_prompt=True)
    return complete(model, tokenizer, prompt=prompt, max_tokens=450, verbose=False)


if __name__ == "__main__":
    from mlx_lm import load
    instructions, data = json.load(sys.stdin.buffer)
    model, tokenizer = load(str(WEIGHTS), trust_remote_code=False)
    print(generate(model, tokenizer, instructions, data))
