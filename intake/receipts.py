"""Legal comparison identities. Never read the editor or trust a client-supplied receipt."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def content(kind, inputs):
    """Version the legal comparison format independently of its presentation."""
    return _digest(["legal-comparison-v2", kind, inputs])


def fields(record):
    return {k: v for k, v in record.items() if k not in ("proposal", "confirmation")}


@lru_cache(maxsize=None)
def _snapshot(name):
    # Immutable, non-executable input to the original serialization. Bundled
    # separately so restored backups also work after any number of UI releases.
    return (Path(__file__).with_name("receipt_v1") / (name + ".txt")).read_text(encoding="utf-8")


def legacy(kind, inputs):
    values = list(inputs)
    # The rolling format put its example after the old display text.
    if kind == "rolling":
        values.insert(-1, _snapshot(kind))
    else:
        values.append(_snapshot(kind))
    return _digest(values)


def comparison(kind, inputs, proposal):
    current = content(kind, inputs)
    if proposal and proposal != current and proposal == legacy(kind, inputs):
        return proposal
    return current


def provisions(inputs, layer_inputs, proposal):
    payload, program, sections = inputs
    current = content("provisions", inputs)
    if not proposal or proposal == current:
        return current, sections

    # Old multi-section receipts included a v1 receipt inside every section.
    old_sections = [dict(section, digest=legacy("layers", layer))
                    for section, layer in zip(sections, layer_inputs, strict=True)]
    for kind in ("provisions", "provisions_before_autosave"):
        if proposal == legacy(kind, [payload, program, old_sections]):
            return proposal, old_sections
    return current, sections


def discovery_sources(automatic, ruling_ai):
    # Local discovery pinned both Python files verbatim. This exact refactor
    # leaves discovery unchanged. Keep existing plans and corrections attached,
    # but let any future inference code change invalidate them as before.
    if _digest([automatic, ruling_ai]) == "479360b13aadef9ca5c484ec56052a3b13698f88e1f0f0ab99c60ebd59495df4":
        return _snapshot("automatic"), _snapshot("ruling_ai")
    return automatic, ruling_ai
