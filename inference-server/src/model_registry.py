"""Load and manage OpenVINO model pipelines keyed by Ollama-style model name."""
import os
import yaml
import numpy as np
import openvino as ov
import openvino_genai as ov_genai
from pathlib import Path
from transformers import AutoTokenizer

import threading

REGISTRY_PATH = Path(__file__).parent.parent / "models.yaml"
_generate_pipelines: dict = {}
_embed_models: dict = {}
_embed_tokenizers: dict = {}
_rerank_models: dict = {}
_rerank_tokenizers: dict = {}
_whisper_pipelines: dict = {}
_vlm_pipelines: dict = {}
_vlm_tokenizers: dict = {}   # model name -> AutoTokenizer, for chat-template rendering (enable_thinking)
_ovms_models: dict[str, str] = {}   # model name -> OVMS base URL
_config: dict = {}
# Per-model locks — CompiledModel.__call__ is not thread-safe on NPU/GPU
_model_locks: dict[str, threading.Lock] = {}


def load_registry():
    global _config
    with open(REGISTRY_PATH) as f:
        _config = yaml.safe_load(f)

    for name, cfg in _config.get("models", {}).items():
        model_type = cfg.get("type", "generate")

        # OVMS-routed models have no local IR to load — the actual model
        # lives wherever OVMS points at it, entirely outside this process.
        # Just record where to proxy requests for this name; see
        # src/ovms_proxy.py for why some models (VLM exports with a
        # decoupled embeddings/decoder submodel) go this route instead of
        # openvino_genai directly.
        if model_type == "ovms":
            ovms_url = cfg.get("ovms_url", os.environ.get("OVMS_BASE_URL", "http://localhost:8000"))
            _ovms_models[name] = ovms_url
            print(f"[registry] ✓ {name} registered as OVMS-routed ({ovms_url})")
            continue

        path = cfg["path"]
        device = cfg.get("device", "CPU")

        if not Path(path).exists():
            print(f"[registry] Skipping {name} — path not found: {path}")
            continue

        # GPU throttle: LOW=most throttled, MEDIUM=balanced, HIGH=full speed
        throttle = os.environ.get("GPU_QUEUE_THROTTLE", "MEDIUM")

        # `device` starting with GPU is not enough to know the property is
        # safe. A pipeline built from a multi-submodel export compiles each
        # submodel in turn, and openvino_genai places some of them on CPU
        # whatever device was asked for — the CPU plugin then rejects a
        # GPU-only property outright and the whole model fails to load:
        #
        #   Unsupported property GPU_QUEUE_THROTTLE by CPU plugin
        #
        # Qwen 4 is the first export here to hit it, because it ships an
        # ngram-embeddings and a multi-token-prediction submodel for
        # speculative decoding that Qwen 3.6 does not, and those are the parts
        # that land on CPU. So a model may opt out with `gpu_throttle: false`.
        # Default true, which is what every other entry has always done.
        #
        # Note this was already silently true of `AUTO:GPU` models —
        # "AUTO:GPU".startswith("GPU") is False, so qwen2.5:14b has never had
        # the throttle applied. The opt-out makes the intent sayable instead
        # of a side effect of how the device string is spelled.
        wants_throttle = device.startswith("GPU") and cfg.get("gpu_throttle", True)
        gpu_props = {"GPU_QUEUE_THROTTLE": throttle} if wants_throttle else {}

        try:
            if model_type == "generate":
                print(f"[registry] Loading {name} on {device} (throttle={throttle})...")
                pipe = ov_genai.LLMPipeline(path, device, **gpu_props)
                _generate_pipelines[name] = pipe
                print(f"[registry] ✓ {name} ready")

            elif model_type == "embedding":
                print(f"[registry] Loading embedding {name} on {device}...")
                core = ov.Core()
                ov_model = core.read_model(f"{path}/openvino_model.xml")
                if device == "NPU":
                    # NPU requires fully static shapes — no dynamic dimensions
                    max_len = cfg.get("max_length", 512)
                    static_shapes = {inp.any_name: [1, max_len] for inp in ov_model.inputs}
                    ov_model.reshape(static_shapes)
                    print(f"[registry]   Reshaped to static [1, {max_len}] for NPU")
                compiled = core.compile_model(ov_model, device)
                tokenizer = AutoTokenizer.from_pretrained(path)
                _embed_models[name] = compiled
                _embed_tokenizers[name] = tokenizer
                _model_locks[name] = threading.Lock()
                print(f"[registry] ✓ {name} embedding ready")

            elif model_type == "rerank":
                print(f"[registry] Loading reranker {name} on {device}...")
                core = ov.Core()
                ov_model = core.read_model(f"{path}/openvino_model.xml")
                if device == "NPU":
                    max_len = cfg.get("max_length", 512)
                    static_shapes = {inp.any_name: [1, max_len] for inp in ov_model.inputs}
                    ov_model.reshape(static_shapes)
                    print(f"[registry]   Reshaped to static [1, {max_len}] for NPU")
                compiled = core.compile_model(ov_model, device)
                tokenizer = AutoTokenizer.from_pretrained(path)
                _rerank_models[name] = compiled
                _rerank_tokenizers[name] = tokenizer
                _model_locks[name] = threading.Lock()
                print(f"[registry] ✓ {name} reranker ready")

            elif model_type == "whisper":
                print(f"[registry] Loading whisper {name} on {device}...")
                pipe = ov_genai.WhisperPipeline(path, device)
                _whisper_pipelines[name] = pipe
                print(f"[registry] ✓ {name} whisper ready")

            elif model_type == "vlm":
                # VLM export (separate vision-embeddings + language-model
                # submodels). VLMPipeline.generate() runs text-only fine when
                # called with no image argument — confirmed working directly,
                # no need to route through a separate OVMS process for this.
                print(f"[registry] Loading VLM {name} on {device}...")
                pipe = ov_genai.VLMPipeline(path, device, **gpu_props)
                _vlm_pipelines[name] = pipe
                # Loaded separately from the pipeline itself — needed to render
                # the model's real chat_template.jinja with enable_thinking
                # on/off. The pipeline only takes a plain prompt string; the
                # thinking/no-thinking branch lives in the Jinja template, not
                # anywhere openvino_genai's own API surface controls directly.
                try:
                    _vlm_tokenizers[name] = AutoTokenizer.from_pretrained(path, trust_remote_code=True)
                except Exception as e:
                    print(f"[registry]   (no chat-template tokenizer for {name}: {e} — thinking toggle unavailable, falls back to flat prompt)")
                print(f"[registry] ✓ {name} (vlm, text-only) ready")

        except Exception as e:
            print(f"[registry] ✗ Failed to load {name}: {e}")


def get_generate_pipeline(model_name: str):
    """Resolve a model name to a loaded pipeline, or None.

    A TAGGED name must match exactly. The old prefix match compared against
    the family alone, so "qwen2.5:32b" — a checkpoint that is not loaded —
    silently got served by whichever qwen2.5 pipeline came first in the dict.
    A request for a 32B model was answered by the 3B in 0.75s, and the metrics
    recorded the GPU time against a model that had never run. Silently
    substituting a different size is worse than failing: the caller cannot
    tell, and every number downstream is then fiction.

    An UNTAGGED name ("qwen2.5") is still a legitimate alias for whatever
    build of that family is loaded, so that keeps working.
    """
    if model_name in _generate_pipelines:
        return _generate_pipelines[model_name]
    if ":" not in model_name:
        for key in _generate_pipelines:
            if key.split(":")[0] == model_name:
                return _generate_pipelines[key]
    return None


def get_embed_model(model_name: str):
    if model_name in _embed_models:
        return _embed_models[model_name], _embed_tokenizers[model_name]
    # Fall back to first available embedding model
    if _embed_models:
        key = next(iter(_embed_models))
        return _embed_models[key], _embed_tokenizers[key]
    return None, None


def get_ovms_url(model_name: str) -> str | None:
    return _ovms_models.get(model_name)


def list_ovms_model_names() -> list[str]:
    return list(_ovms_models.keys())


def get_vlm_pipeline(model_name: str):
    return _vlm_pipelines.get(model_name)


def get_vlm_tokenizer(model_name: str):
    return _vlm_tokenizers.get(model_name)


def get_whisper_pipeline(model_name: str):
    if model_name in _whisper_pipelines:
        return _whisper_pipelines[model_name]
    # Fall back to any whisper model
    if _whisper_pipelines:
        return next(iter(_whisper_pipelines.values()))
    return None


def list_models() -> list[dict]:
    models = []
    for name in _generate_pipelines:
        cfg = _config["models"].get(name, {})
        models.append({"name": name, "modified_at": "2026-01-01T00:00:00Z",
                        "size": 0, "digest": name, "details": {"family": "openvino", "device": cfg.get("device")}})
    for name in _embed_models:
        cfg = _config["models"].get(name, {})
        models.append({"name": name, "modified_at": "2026-01-01T00:00:00Z",
                        "size": 0, "digest": name, "details": {"family": "openvino-embed", "device": cfg.get("device")}})
    for name in _rerank_models:
        cfg = _config["models"].get(name, {})
        models.append({"name": name, "modified_at": "2026-01-01T00:00:00Z",
                        "size": 0, "digest": name, "details": {"family": "openvino-rerank", "device": cfg.get("device")}})
    for name in _whisper_pipelines:
        cfg = _config["models"].get(name, {})
        models.append({"name": name, "modified_at": "2026-01-01T00:00:00Z",
                        "size": 0, "digest": name, "details": {"family": "openvino-whisper", "device": cfg.get("device")}})
    for name in _ovms_models:
        models.append({"name": name, "modified_at": "2026-01-01T00:00:00Z",
                        "size": 0, "digest": name, "details": {"family": "ovms", "device": "OVMS"}})
    for name in _vlm_pipelines:
        cfg = _config["models"].get(name, {})
        models.append({"name": name, "modified_at": "2026-01-01T00:00:00Z",
                        "size": 0, "digest": name, "details": {"family": "openvino-vlm", "device": cfg.get("device")}})
    return models


def rerank_pairs(model_name: str, query: str, passages: list[str]) -> list[float]:
    """Score each (query, passage) pair. Returns a relevance score per passage."""
    if model_name not in _rerank_models:
        # Fall back to first available reranker
        if not _rerank_models:
            raise ValueError("No rerank model loaded")
        model_name = next(iter(_rerank_models))
    model = _rerank_models[model_name]
    tokenizer = _rerank_tokenizers[model_name]
    cfg = _config.get("models", {}).get(model_name, {})
    max_len = cfg.get("max_length", 512)
    padding = "max_length" if cfg.get("device") == "NPU" else True

    lock = _model_locks.get(model_name)
    scores = []
    for passage in passages:
        inputs = tokenizer(
            query, passage,
            return_tensors="np",
            padding=padding,
            truncation=True,
            max_length=max_len,
        )
        model_keys = {inp.any_name for inp in model.inputs}
        filtered = {k: v for k, v in dict(inputs).items() if k in model_keys}
        with lock or threading.Lock():
            result = model(filtered)
        # ms-marco models output logits shape [1, 1] — raw relevance score
        logit = float(list(result.values())[0].flat[0])
        scores.append(logit)
    return scores


def embed_text(model_name: str, text: str) -> list[float]:
    model, tokenizer = get_embed_model(model_name)
    if model is None:
        raise ValueError(f"No embedding model available for {model_name}")
    cfg = _config.get("models", {}).get(model_name, {})
    max_len = cfg.get("max_length", 512)
    # NPU uses static shapes — must pad to exactly max_len
    padding = "max_length" if cfg.get("device") == "NPU" else True
    inputs = tokenizer(text, return_tensors="np", padding=padding, truncation=True, max_length=max_len)
    model_keys = {inp.any_name for inp in model.inputs}
    filtered = {k: v for k, v in dict(inputs).items() if k in model_keys}
    lock = _model_locks.get(model_name)
    with lock or threading.Lock():
        result = model(filtered)
    vec = list(result.values())[0][0].mean(axis=0)
    # Normalize
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec.tolist()
