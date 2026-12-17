# inference-server

OpenVINO-backed inference server. Runs on the Windows host (not in Docker) and serves all LLM, embedding, reranking, and transcription workloads via an Ollama-compatible API on port 11434.

## What it does

- Serves generation, embedding, reranking, and Whisper transcription from a single process
- Uses OpenVINO GenAI for GPU/NPU/CPU model dispatch
- Exposes an Ollama-compatible REST API so all Docker services work unchanged
- Loads model registry from `models.yaml` — add or swap models without code changes

## Model assignments

| Model | Device | Role |
|-------|--------|------|
| qwen2.5:14b | Arc GPU (INT4) | Email decomposition, financial extraction, primary agent |
| qwen2.5:3b | AUTO:GPU,CPU (INT4) | Fast classification, Pass 1 extraction, triage |
| qwen2.5:32b | GPU,CPU (INT4) | Deep extraction (Pass 3, opt-in) |
| OpenVINO/Qwen4-35B-A3B-int4-ov | GPU (INT4, VLM export) | Concept audit (nightly), deep extraction, deep-reasoning chat — 38 GB export |
| ~~OpenVINO/Qwen3.6-35B-A3B-int4-ov~~ | — | **Commented out in `models.yaml`.** Same role as Qwen 4, and only one 35B fits on the GPU at a time |
| nomic-embed-text | NPU | Semantic embeddings (768-dim) |
| ms-marco-reranker | NPU (INT8) | Cross-encoder reranking of search candidates |
| whisper-small | CPU | Speech-to-text transcription |

The NPU handles embedding and reranking without competing with the GPU for LLM inference — low-latency semantic search at effectively zero GPU cost.

## Starting

```bat
cd inference-server
start.bat
```

For 32b model support (requires 96 GB RAM):
```bat
start_32b.bat
```

## The two failures Qwen 4 had to clear

Qwen 4 loads and serves now, and Qwen 3.6 is commented out: the two hold the
same role and only one 35B fits on the GPU at a time. Getting there meant
clearing two failures. Both are kept here because neither is obvious from the
error it prints — the first belongs to the export, the second was ours.

The first was not memory:

```
[registry] ✗ Failed to load OpenVINO/Qwen4-35B-A3B-int4-ov:
  Opset opset17 doesn't contain the operation with type: QSAPrepare
```

`QSAPrepare` appears ten times in `openvino_language_model.xml` and once in
`openvino_mtp_model.xml`, so it is core to the checkpoint, not an optional
extra that could be skipped. The export was produced on 13–14 December with a
runtime newer than the one the server runs on.

`read_model` on the small MTP submodel settles which runtimes know the op —
deserialization only, no device compile, so it can be run against a live
server without disturbing it:

| environment | openvino | reads `QSAPrepare` |
|---|---|---|
| system python — **what `start.bat` uses** | 2026.4.0 | ✗ |
| `C:\Users\Glenn\openvino_env` | 2026.3.0 | ✗ |
| `C:\Users\Glenn\openvino_nightly_env` | **2027.0.0** | **✓** |

The nightly reads **all seven** registered models, Qwen 4 included (20,947
ops), each in under a second — so moving the server onto it costs nothing on
the opset front. What it does cost: that environment is missing
`python-multipart`, without which FastAPI refuses to start a route that takes
an upload, so `src.server` will not even import there until it is installed.

**How it was settled:** the system environment was upgraded in place rather
than the server moved to the nightly one. Bare `python` — which is what
`start.bat` calls — now resolves `openvino` 2027.0.0.dev20261216 and
`openvino_genai` 2027.0.0.0, and the opset error is gone with `start.bat`
unchanged. Read the version table above as history: when an export refuses to
deserialise, the thing to check is which runtime the server's own `python`
resolves to, not which environments exist on the machine.

The system environment is also an inconsistent pair worth knowing about —
`openvino` 2026.4.0 against an `openvino_genai` that imports as 2027.0.0.0,
with `importlib.metadata` reporting a third version again (2026.2.0.0) from an
older dist-info. Two installs, and the newer one wins on import.

### Then the second failure: a GPU property on the CPU plugin

With the nightly runtime the opset error goes away and a different one
arrives:

```
[registry] ✗ Failed to load OpenVINO/Qwen4-35B-A3B-int4-ov:
  NotFound: Unsupported property GPU_QUEUE_THROTTLE by CPU plugin.
```

This one is ours. `load_registry` attached `GPU_QUEUE_THROTTLE` whenever
`device.startswith("GPU")`, which is not enough to know the property is safe:
a pipeline built from a multi-submodel export compiles each submodel in turn,
and `openvino_genai` places some on CPU whatever device was asked for. The CPU
plugin rejects an unknown property outright rather than ignoring it, so the
whole model fails.

Qwen 4 is the first export here to hit it, because its ngram-embeddings and
multi-token-prediction submodels are the parts that land on CPU and Qwen 3.6
has neither. A model can now opt out with **`gpu_throttle: false`**, which the
Qwen 4 entry sets; the default stays true, which is what every other entry has
always done.

Worth knowing: this was already silently true of `AUTO:GPU` models.
`"AUTO:GPU".startswith("GPU")` is `False`, so `qwen2.5:14b` has never had the
throttle applied at all. The opt-out makes that intent sayable instead of a
side effect of how the device string happens to be spelled.

### What the model card's snippet implies

Qwen 4's own usage example drives an OpenAI client at `localhost:8000/v1` —
that is **OVMS**, not `openvino_genai`, and it passes
`extra_body={"chat_template_kwargs": {"reasoning_effort": "high"}}` with levels
`xhigh`/`high`/`low`/`off`. Qwen 4's `chat_template.jinja` does branch on
`reasoning_effort` (15 references) as well as the older `enable_thinking` (10);
Qwen 3.6's template has only `enable_thinking`.

That graded control is **not reachable through the current path**.
`VLMPipeline.generate()` renders the chat template internally and exposes no
kwargs hook — pre-rendering it here double-applies the template, which is what
produced a duplicated response the first time it was tried (see
`_render_vlm_prompt`). So this server drives thinking with the in-band
`/think` / `/no_think` convention instead, and only `off`/`on` is expressible.

Reaching `reasoning_effort` means the `type: ovms` route. Note before taking
it: there is **no OVMS on this machine** — nothing listening on 8000, nothing
installed, no container — and `src/ovms_proxy.py` sends only `model`,
`messages`, `max_tokens`, `temperature` and `stream`, so it would need
`chat_template_kwargs` plumbed through before the card's snippet would work
as written.

## A separate fault found in passing: transcription

`/v1/audio/transcriptions` returns **HTTP 500 to everything** — silence, a
tone, 16 kHz and 44.1 kHz, mono and stereo, both `json` and `text` formats,
both whisper models. The route writes the upload to a temp `.wav` and calls:

```python
result = pipe.generate(tmp_path, config)
```

`WhisperPipeline.generate` does not take a path. Its own signature says
`raw_speech_input: Sequence[SupportsFloat]`, documented as "inputs in the form
of list of floats. Required to be normalized to near [-1, 1] range and have
16k Hz sampling rate". A `str` satisfies `Sequence` and fails inside, which is
why the format of the audio never mattered.

Fixing it means decoding the upload to a 16 kHz float array first, and
`librosa` and `soundfile` are both missing from the server's environment.

## Model preparation

Models must be converted with `optimum-cli` before first use:

```powershell
# Embeddings (NPU)
optimum-cli export openvino --model nomic-ai/nomic-embed-text-v1.5 --task feature-extraction C:\models\embed-ov

# Reranker (NPU, INT8)
optimum-cli export openvino --model cross-encoder/ms-marco-MiniLM-L-6-v2 --task text-classification --weight-format int8 C:\models\reranker-ov

# LLMs (GPU, INT4)
optimum-cli export openvino --model Qwen/Qwen2.5-14B-Instruct --weight-format int4 C:\models\qwen2.5-14b-ov
optimum-cli export openvino --model Qwen/Qwen2.5-3B-Instruct --weight-format int4 C:\models\qwen2.5-3b-ov
```

Update `models.yaml` to point to the converted paths.

## NPU shape requirement

OpenVINO NPU requires fully static input shapes. Models on NPU are reshaped to `[1, max_length]` at startup in `src/model_registry.py`. If you see `ZE_RESULT_ERROR_INVALID_ARGUMENT` during model load, verify that `max_length` in `models.yaml` matches the tokenizer's expected sequence length.

## VLM exports used text-only — no OVMS needed

`OpenVINO/Qwen3.6-35B-A3B-int4-ov` is a Mixture-of-Experts checkpoint whose only registered `optimum-intel` export task is `image-text-to-text` — it's packaged as a vision-language model, split into separate `openvino_language_model.xml`/`openvino_vision_embeddings_model.xml` submodels rather than a monolithic `input_ids`-in graph. `LLMPipeline(path, device)` fails on it with `Port for tensor name input_ids was not found` since it expects that plain-LLM graph shape.

The fix is much smaller than it first looks: `openvino_genai.VLMPipeline(path, device).generate(prompt_string, ...)` runs text-only perfectly well with **no image argument at all** — confirmed directly, not assumed. `model_registry.py` has a `type: vlm` entry that loads it via `VLMPipeline` exactly like `type: generate` loads `LLMPipeline`, just a different pipeline class:

```yaml
OpenVINO/Qwen3.6-35B-A3B-int4-ov:
  path: C:\Users\Glenn\qwen3.6-int4-ov2
  type: vlm
  device: GPU
```

**Two gotchas found integrating it, both handled in `server.py`:**
- **Never pre-render the chat template yourself.** `VLMPipeline.generate()` applies its own chat-template formatting internally on a plain string — feeding it an already-templated string (via `tokenizer.apply_chat_template(...)`) double-applies the template and produces a duplicated response. Pass plain text, always.
- **It reasons regardless of any thinking flag.** Neither `enable_thinking=False` (the textbook Qwen3 chat-template control) nor the in-band `/no_think` convention suppresses this checkpoint's "Thinking Process:" preamble. The token budget (`_VLM_MIN_MAX_TOKENS`, 8192) is applied unconditionally for `type: vlm` models rather than only when thinking is requested on, since the reasoning happens either way. See [`wa-agent`'s README](../wa-agent/README.md#model-selection-and-the-thinking-toggle) for how the actual answer gets separated from the reasoning trace (a positive `<answer>` tag instruction, not suppression).

**`src/ovms_proxy.py` still exists** for a genuinely different case: a model whose export task has *no* text-generation-shaped path through `openvino_genai` at all (not just "packaged as a VLM" — actually requiring multimodal input to produce any output). None of the models currently in `models.yaml` need it, but the `type: ovms` mechanism is there if one shows up — see git history for the original writeup if reviving it.

## Docker services connect via

```
OLLAMA_URL=http://172.23.96.1:11434
```

`172.23.96.1` is the WSL2 host gateway address — the Windows-side IP reachable from inside containers.

## Observability — queue depth, backlog, latency

Every generation path serialises on one lock: the GPU runs a single pipeline at
a time. FastAPI's sync endpoints run in a threadpool, so concurrent callers
don't fail — they **queue**, each holding a thread while it waits. That makes a
backlog invisible from outside the process: `/api/tags` answers instantly (it
needs no lock) while every `/api/generate` call sits behind the queue until the
caller gives up with a read timeout.

That failure mode happened for real: a bulk email re-triage queued hundreds of
requests, 272 threads ended up parked on the lock, and from the outside the
server looked alive but every service that needed a model silently stalled —
email triage, email decomposition and calendar enrichment all at once.

So `src/metrics.py` measures **the wait separately from the inference**:

| Field | Meaning |
|---|---|
| `queue_depth` | callers parked on the lock right now |
| `in_flight` / `current` | what holds the model, and for how long |
| `wait_s` | time a request spent queued before it started |
| `caller` | which service/workload asked (see below) |
| `infer_s` | time the model itself took |
| `oldest_wait_s` | longest-waiting caller still queued |

A big `wait_s` with a normal `infer_s` means the queue is the problem, not the
model — the distinction that matters when deciding whether to throttle callers
or pick a smaller model.

```
GET /api/metrics[?history=180]
```

Returns the counters above plus `latency` (wait/infer p50 and p95 over the last
200 calls), `by_model` totals, `recent` calls, a sampled `history` series, and
`events`. The endpoint deliberately takes no lock, so it still answers while
the server is saturated — if even this times out, the process is wedged rather
than merely backlogged.

### Who is asking — caller attribution

Every service reaches this server through the same WSL2 gateway address, so the
source IP is identical for all of them and cannot attribute anything. Callers
therefore label themselves:

```
X-FB-Caller: service/purpose     e.g. email-sync/triage, ingestor/concepts
```

`purpose` is the workload, not the function name — what the request is *for*,
in the terms you'd use when deciding what to throttle. Each service has a small
`llm_caller.py` (`caller_headers(purpose)`, and `caller_client(purpose)` where
the `ollama` client is used) and takes its service name from `FB_SERVICE`.

The header is advisory: anything that doesn't send one is grouped as
`unattributed` and still counted, so adding it to a service is an improvement
rather than a requirement. Labels are sanitised server-side (character
allow-list, 48 chars) so a stray header can't invent endless series or inject
control characters into the logs.

`by_caller` reports GPU time held and its share, not just call counts — a
caller making few slow 14B calls can own the queue while another makes hundreds
of fast ones. `queued_by_caller` names who is waiting right now, and
`backlog_started` records both the holder and everyone stuck behind it, which
is the question worth answering after the fact: *whose workload caused this.*

Note that embeddings and reranks are counted through a lock-free path
(`metrics.observe`), since they run on their own small models and never
serialised on the generation lock. Putting them behind it merely to count them
would make every embedding wait out whatever generation is in flight — turning
the instrumentation into the stall it is meant to reveal.

**Events** answer "when did it get backlogged, and when did it come good":

- `backlog_started` — `queue_depth` reached `INFERENCE_BACKLOG_DEPTH`, recording
  what was holding the model and for how long
- `backlog_cleared` — the queue drained, with how long the backlog lasted and
  its peak depth
- `backlog_deepened` — the queue doubled while already backlogged. Without
  this a backlog that never cleared recorded nothing after its first event,
  which is how the queue reached 39 in silence
- `load_shed` — the first refusal of a backlog episode, naming the caller
- `generation_slow` — one generation has held the model past
  `INFERENCE_STUCK_SECS` (the caller has long since timed out)
- `server_started` — the process restarted and the counters reset, noting
  whether a backlog was still open at the time. Without it, a backlog that was
  open when the server was killed leaves a `backlog_started` with nothing after
  it, and the timeline reads as though it never recovered.

Each event names the caller involved, so the log reads "ingestor/concepts held
the model for 120s, blocking email-sync/triage ×2" rather than just a depth.

Events append to `inference_events.jsonl` and are reloaded at startup, so the
history survives a restart. They also print to the console as `[metrics] ...`
lines, alongside one `[http]` line per non-polling request carrying model,
status, total time and the queue depth at completion.

The dashboard renders all of this at **/inference** (queue-over-time chart,
backlog events, wait-vs-infer percentiles, per-model and recent calls), reading
it through `dashboard/src/app/api/inference/route.ts`.

### Admission control: the only limit that holds

Asking each caller to check before sending does not work. One service that
forgets undoes it for everyone, and that is what happened: the queue reached
**39 deep** while the only guarded service was email-sync, with CommentOS and
the dashboard calling straight through — the dashboard without even a caller
header, so it was invisible as well as unguarded.

Every request passes through this server, so this is the one place a limit can
be enforced. Beyond `INFERENCE_SHED_QUEUE` queued callers, work that is not
essential is refused with **429 and a `Retry-After`**; beyond
`INFERENCE_HARD_QUEUE`, nothing new is accepted at all, whoever is asking,
because the box has to stay usable. A refusal costs the GPU nothing: it
happens before the request is queued or counted.

"Essential" is the family's mail being read and sorted — triage, the relevance
gate, routing, extraction, categorisation (`INFERENCE_ESSENTIAL_PURPOSES`).
Enrichment, asset summaries, CommentOS pipelines and backfills are not.
**An unattributed caller is never essential**: identify yourself to get
priority. `shed_total` and `shed_by_caller` report what was refused.

Callers must treat a 429 as "come back later", not as a failure — in
particular it must not count against an email's decomposition attempt budget,
or a busy server would exhaust the budget of every queued email and abandon
mail that was never read.

### Pacing: never sit at 100%

Caller-side back-pressure only stops services *adding* to a queue; it cannot
stop a single request pinning the GPU on its own. On this host a GPU at 100%
drops the network connection, so throughput is not the binding constraint —
staying below saturation is.

`INFERENCE_COOLDOWN_SECS` (default 5) holds the GPU deliberately idle for that
long between generations. The pause is taken **while holding the generation
lock**, so nothing slips in during it, and it is recorded as `paced_s` rather
than as queue wait — otherwise every call on an idle system would report a
multi-second "wait" and the queue signal would be meaningless. `paced_s_total`
is the running total, shown on the dashboard as "Paced".

Embeddings and reranks are not paced: they never take the generation lock, and
they are small and short.

### Tuning

| Env var | Default | Purpose |
|---|---|---|
| `INFERENCE_BACKLOG_DEPTH` | `3` | waiting callers that count as a backlog |
| `INFERENCE_STUCK_SECS` | `300` | warn about one generation holding this long |
| `INFERENCE_SAMPLE_SECS` | `10` | history sampling cadence |
| `INFERENCE_SAMPLE_RETAIN` | `2160` | samples kept (6h at 10s) |
| `INFERENCE_EVENT_LOG` | `inference_events.jsonl` | backlog event log path |
| `INFERENCE_COOLDOWN_SECS` | `5` | forced idle gap between generations; `0` disables |
| `INFERENCE_SHED_QUEUE` | `4` | queued callers beyond which optional work is refused |
| `INFERENCE_HARD_QUEUE` | `12` | queued callers beyond which nothing is accepted |
| `INFERENCE_ESSENTIAL_PURPOSES` | triage, gate, routing, extraction… | caller purposes exempt from shedding |
| `INFERENCE_RETRY_AFTER_SECS` | `60` | `Retry-After` sent with a refusal |
