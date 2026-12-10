"""Model registry: the one place that says which AI models PubCast can run.

The AI is interchangeable. A model is described by data, not by code:
its alias, how it runs, how much context it can hold, how long a reply may
be, which tier it belongs to and how large a prompt it should receive.
Swapping SmolLM for a Gemma, Mistral or hosted model is a registry change.

Tiers, smallest first:
    offline     no model at all; the scripted characters answer
    tiny_local  phone/laptop class model with no internet (SmolLM2 today)
    local       larger model on the same machine (Gemma, Mistral, ...)
    hosted      a provider over the network (Claude, Gemini, ...)

Prompt profiles:
    full        the complete FCP1 packet rendered for the model
    compact     the same safety, identity and boundary lines, with memories,
                history and reference material trimmed for small models

The built-in table holds only entries that have been verified against a
real file. Add more in data/model_registry.json (or the file named by
PUBCAST_MODEL_REGISTRY); a local entry without a SHA-256 is refused by the
launcher so an unknown file can never be run by accident.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, Optional

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REGISTRY_FILE = ROOT / "data" / "model_registry.json"

TIERS = ("offline", "tiny_local", "local", "hosted")
RUNTIMES = ("launcher", "ollama", "hosted")
PROMPT_PROFILES = ("full", "compact")
_ALIAS_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,63}$")
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")


class ModelRegistryError(ValueError):
    """Raised when a registry entry is malformed or a model is unknown."""


@dataclass(frozen=True)
class ModelSpec:
    alias: str
    display_name: str
    runtime: str
    tier: str
    context_tokens: int
    reply_tokens: int
    prompt_profile: str = "full"
    family: str = ""
    file: str = ""
    sha256: str = ""
    temperature: float = 0.3
    notes: str = ""
    verified: bool = False
    extra: Dict[str, object] = field(default_factory=dict)

    def label(self) -> Dict[str, object]:
        """What every reply carries so the user can see which model answered."""
        return {
            "model_alias": self.alias,
            "model_display_name": self.display_name,
            "model_tier": self.tier,
            "prompt_profile": self.prompt_profile,
        }


# Only facts that were checked against the real file belong here.
# SmolLM2: alias, checksum and context size come from the audited Oct 10
# package (run_smollm.py, SMOLLM_VALIDATION.md).
_BUILTIN = {
    "smollm2": {
        "display_name": "SmolLM2 1.7B Instruct (Q4_K_M)",
        "family": "smollm",
        "runtime": "launcher",
        "tier": "tiny_local",
        "context_tokens": 8192,
        "reply_tokens": 512,
        "prompt_profile": "full",
        "file": "SmolLM2-1.7B-Instruct-Q4_K_M.gguf",
        "sha256": "61b6f90dd515fd3bffbd0f6ba716e87555dde77d9b0573a562c2c5e62afc4909",
        "temperature": 0.3,
        "verified": True,
        "notes": "Baseline offline model. Full prompt profile was the validated setting.",
    },
    # Llama 3.2 3B: file bartowski/Llama-3.2-3B-Instruct-GGUF, Llama-3.2-3B-Instruct-Q4_K_M.gguf
    # (2,019,377,696 bytes); checksum computed from the downloaded file on 2026-11-30 and equal to the
    # one Hugging Face publishes for it. Licence: Meta Llama 3.2 Community License (not reviewed for the
    # product). Used by affect v2 to fill Alex's reading form; see modules/affect_form_filler.py.
    "llama3.2-3b": {
        "display_name": "Llama 3.2 3B Instruct (Q4_K_M)",
        "family": "llama",
        "runtime": "launcher",
        "tier": "tiny_local",
        "context_tokens": 8192,
        "reply_tokens": 512,
        "prompt_profile": "compact",
        "file": "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
        "sha256": "6c1a2b41161032677be168d354123594c0e6e67d2b9227c84f296ad037c728ff",
        "temperature": 0.0,
        "verified": True,
        "notes": "Phone-class reader for affect v2's reading form. Tested only as a form filler, not as Alex's voice.",
    },
    # Gemma 4 (Google DeepMind, Apache 2.0, released 2026-03-31). Temperature 1.0 is Google's standard sampling
    # setting for Gemma 4 (with top_p 0.95, top_k 64) and is what chat uses; it was 0.0 until 2026-12-08, which made
    # Alex's replies identical every time. Alex's reading form sets its own 0.0 (modules/affect_form_filler.py). Checksums equal the ones Hugging Face
    # publishes for these files, and were checked against the downloaded files on 2026-11-30.
    # "uncensored" = huihui-ai's abliterated builds of Google's QAT q4_0 weights (refusal direction removed).
    "gemma4-e2b": {
        "display_name": "Gemma 4 E2B Instruct (Q4_0)", "family": "gemma", "runtime": "launcher",
        "tier": "tiny_local", "context_tokens": 8192, "reply_tokens": 512, "prompt_profile": "compact",
        "file": "gemma-4-E2B-it-Q4_0.gguf",
        "sha256": "8e30dff3ac4c8434c49a7036fa15564bdbb6044e42bf04550bf1a096ad7e6a52",
        "temperature": 1.0, "verified": True,
        "notes": "ggml-org/gemma-4-E2B-it-GGUF. Phone-class (about 2B effective). Tried as affect v2's reader.",
    },
    "gemma4-e2b-q6": {
        "display_name": "Gemma 4 E2B Instruct (Q6_K)", "family": "gemma", "runtime": "launcher",
        "tier": "local", "context_tokens": 8192, "reply_tokens": 512, "prompt_profile": "compact",
        "file": "gemma-4-E2B-it-Q6_K.gguf",
        "sha256": "f7b8980ecc1c115898fd8d9a3d421d90becbac984194a44b478669c26815843d",
        "temperature": 1.0, "verified": True,
        "notes": "unsloth/gemma-4-E2B-it-GGUF. Q6_K: bigger and slower than Q4, closer to the full model. Tried as affect v2's reader.",
    },
    "gemma4-e4b-q2": {
        "display_name": "Gemma 4 E4B Instruct QAT (UD-Q2_K_XL)", "family": "gemma", "runtime": "launcher",
        "tier": "tiny_local", "context_tokens": 8192, "reply_tokens": 512, "prompt_profile": "compact",
        "file": "gemma-4-E4B-it-qat-UD-Q2_K_XL.gguf",
        "sha256": "79dde517866cfbb5c00230b530de17910fc7fc78f8827554d0e14281ce5faf03",
        "temperature": 1.0, "verified": True,
        "notes": "unsloth/gemma-4-E4B-it-qat-GGUF. E4B squeezed to about 2-3 bits from Google's 4-bit-trained (QAT) weights, sized for a 4-6 GB phone. Tried as affect v2's reader.",
    },
    "gemma4-e4b": {
        "display_name": "Gemma 4 E4B Instruct (Q4_0)", "family": "gemma", "runtime": "launcher",
        "tier": "local", "context_tokens": 8192, "reply_tokens": 512, "prompt_profile": "compact",
        "file": "gemma-4-E4B-it-Q4_0.gguf",
        "sha256": "a555b900214b477d8880e7832e0b8925e139b0159640036b09fe472b6f2097f2",
        "temperature": 1.0, "verified": True,
        "notes": "ggml-org/gemma-4-E4B-it-GGUF. About 4B effective. Tried as affect v2's reader.",
    },
    "gemma4-e2b-uncensored": {
        "display_name": "Gemma 4 E2B Instruct, abliterated (Q4_K)", "family": "gemma", "runtime": "launcher",
        "tier": "tiny_local", "context_tokens": 8192, "reply_tokens": 512, "prompt_profile": "compact",
        "file": "Huihui-gemma-4-E2B-it-qat-q4_0-unquantized-abliterated-Q4_K.gguf",
        "sha256": "6bc1f421ba870b01a2efbb6904a28bda0ae3ccde57b18eb5e9203c3db05effe9",
        "temperature": 1.0, "verified": True,
        "notes": "huihui-ai/Huihui-gemma-4-E2B-it-qat-q4_0-unquantized-abliterated-GGUF. Tried as affect v2's reader.",
    },
    "gemma4-e4b-uncensored": {
        "display_name": "Gemma 4 E4B Instruct, abliterated (Q4_K)", "family": "gemma", "runtime": "launcher",
        "tier": "local", "context_tokens": 8192, "reply_tokens": 512, "prompt_profile": "compact",
        "file": "Huihui-gemma-4-E4B-it-qat-q4_0-unquantized-abliterated-Q4_K.gguf",
        "sha256": "64434f2da081f912729e5c4732def7303eb5244d3fee493b9675bc4e9af52d4c",
        "temperature": 1.0, "verified": True,
        "notes": "huihui-ai/Huihui-gemma-4-E4B-it-qat-q4_0-unquantized-abliterated-GGUF. Tried as affect v2's reader.",
    },
}


def _validate(alias: str, raw: Dict[str, object]) -> ModelSpec:
    if not isinstance(raw, dict):
        raise ModelRegistryError(f"{alias}: entry must be an object")
    if not _ALIAS_RE.match(alias):
        raise ModelRegistryError(f"{alias!r}: alias must be lowercase letters, digits, . _ : -")
    known = {f for f in ModelSpec.__dataclass_fields__ if f not in ("alias", "extra")}
    extra = {k: v for k, v in raw.items() if k not in known}
    data = {k: v for k, v in raw.items() if k in known}
    for key in ("display_name", "runtime", "tier", "context_tokens", "reply_tokens"):
        if key not in data:
            raise ModelRegistryError(f"{alias}: missing {key}")
    if data["runtime"] not in RUNTIMES:
        raise ModelRegistryError(f"{alias}: runtime must be one of {RUNTIMES}")
    if data["tier"] not in TIERS or data["tier"] == "offline":
        raise ModelRegistryError(f"{alias}: tier must be one of {TIERS[1:]}")
    profile = data.get("prompt_profile", "full")
    if profile not in PROMPT_PROFILES:
        raise ModelRegistryError(f"{alias}: prompt_profile must be one of {PROMPT_PROFILES}")
    ctx, reply = data["context_tokens"], data["reply_tokens"]
    if not (isinstance(ctx, int) and isinstance(reply, int)) or isinstance(ctx, bool) or isinstance(reply, bool):
        raise ModelRegistryError(f"{alias}: context_tokens and reply_tokens must be integers")
    # 4096 is the reply ceiling enforced by the OpenAI-compatible transport.
    if not (512 <= ctx <= 2_000_000) or not (16 <= reply <= 4096) or reply >= ctx:
        raise ModelRegistryError(f"{alias}: token limits out of range (reply 16-4096 and smaller than context)")
    if data["runtime"] == "launcher":
        file_name = str(data.get("file") or "")
        if not file_name or Path(file_name).name != file_name or not file_name.lower().endswith(".gguf"):
            raise ModelRegistryError(f"{alias}: launcher models need a plain .gguf file name inside models/")
        sha = str(data.get("sha256") or "").lower()
        if sha and not _SHA_RE.match(sha):
            raise ModelRegistryError(f"{alias}: sha256 must be 64 hex characters")
        data["sha256"] = sha
    temperature = data.get("temperature", 0.3)
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or not 0 <= temperature <= 2:
        raise ModelRegistryError(f"{alias}: temperature must be between 0 and 2")
    data["temperature"] = float(temperature)
    data["verified"] = bool(data.get("verified", False))
    return ModelSpec(alias=alias, extra=extra, **data)


def registry_path() -> Path:
    override = os.getenv("PUBCAST_MODEL_REGISTRY", "").strip()
    return Path(override).expanduser() if override else DEFAULT_REGISTRY_FILE


def load_registry(path: Optional[Path] = None) -> Dict[str, ModelSpec]:
    """Built-in entries plus the registry file. File entries may add models
    but may not silently change a verified built-in entry's file or checksum."""
    specs = {alias: _validate(alias, dict(raw)) for alias, raw in _BUILTIN.items()}
    source = path or registry_path()
    if source.is_file():
        try:
            document = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ModelRegistryError(f"cannot read model registry {source}: {exc}") from None
        models = document.get("models") if isinstance(document, dict) else None
        if not isinstance(models, dict):
            raise ModelRegistryError(f"{source}: expected an object with a 'models' map")
        for alias, raw in models.items():
            spec = _validate(str(alias), raw)
            builtin = specs.get(spec.alias)
            if builtin and builtin.verified and (spec.file, spec.sha256) != (builtin.file, builtin.sha256):
                raise ModelRegistryError(
                    f"{spec.alias}: registry file may not change the verified file or checksum; use a new alias")
            specs[spec.alias] = spec
    return specs


def get_model(alias: str, registry: Optional[Dict[str, ModelSpec]] = None) -> ModelSpec:
    specs = registry if registry is not None else load_registry()
    spec = specs.get(str(alias or "").strip().lower())
    if spec is None:
        raise ModelRegistryError(f"unknown model {alias!r}; known: {', '.join(sorted(specs))}")
    return spec


# The local model PubCast starts when nobody picks one. Josie, 2026-11-30: "Okay, E2B Q4 it is. Until we find something
# better." Swap it with run_smollm.py --model <alias>, or change this one line.
from .default_model import DEFAULT_MODEL_ALIAS as DEFAULT_LOCAL_MODEL  # noqa: E402  one source of truth


def launcher_alias() -> str:
    """The model the local launcher was started with (set by run_smollm.py).

    When the launcher did not say, the default is the one chosen in modules/default_model.py."""
    from .default_model import default_alias
    return os.getenv("PUBCAST_LOCAL_MODEL_ALIAS", "").strip().lower() or default_alias()


def launcher_model() -> ModelSpec:
    spec = get_model(launcher_alias())
    if spec.runtime != "launcher":
        raise ModelRegistryError(f"{spec.alias} is not a launcher model")
    return spec


def describe(spec: ModelSpec) -> Dict[str, object]:
    out = asdict(spec)
    out.pop("extra", None)
    return out
