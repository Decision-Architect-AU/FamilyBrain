# FamilyBrain Port Map

## Docker services

| Port | Service | Profile | Notes |
|------|---------|---------|-------|
| 5432 | Postgres | core (always) | PostgreSQL 16 + AGE 1.6 + pgvector |
| 3000 | Dashboard | core (always) | Next.js UI + Cypher console |
| 4000 | Audit Logger | core (always) | HTTP endpoint — all agents POST events here |
| 4001 | Ingestor | core (always) | Webhooks: `/ingest/email` `/ingest/event` `/ingest/message` `/ingest/observation`; `GET /scan` to trigger immediate file scan |
| 3002 | WhatsApp Bridge | normal | QR scanner at `/qr`; session persists in Docker volume |
| 4002 | WhatsApp Agent | normal | Knowledge graph query API — `/query`, `/health` |
| 5678 | n8n | normal | Workflow orchestration |
| 4003 | Graph API | normal | Family Brain Graph API — `/graph/*`, `/ingest/*`, `/quality/*`, `/templates/*`, `/schemas/*`; docs at `/docs` |
| 4004 | CommentOS | normal | ED-framework comment dashboard — analyze/reframe comments, campaigns, channels, publish queue, knowledge crosswalk; React UI at `/`, API at `/api/*` |
| 5173 | Graph Explorer | normal | Family Brain Graph Explorer (React/Vite) — graph canvas, ingestor, quality lab, templates |
| 8888 | AGE Viewer | normal | Legacy graph viewer — connect: host=`postgres` db=`openclaw` user=`geoff` flavor=`Apache AGE` |
| 9000 | Whisper (STT) | podcast | OpenAI-compatible ASR: `POST /asr` |
| 5500 | Piper (TTS) | podcast | Text-to-speech synthesis |

## Windows host (not Docker)

| Port | Service | Notes |
|------|---------|-------|
| 11434 | FamilyBrain Inference Server | Native Windows, FastAPI, OpenVINO on the GPU. Ollama-compatible `/api/generate`, `/api/chat`, `/api/embeddings`, `/api/rerank`, `/api/tags`, `/api/ps`, plus `/api/metrics` and OpenAI-compatible `/v1/audio/transcriptions`. **One server, one port** — it answers for the chat models, the embedder, the reranker and whisper alike, and `/api/tags` is the list of what it has. |

## Internal only (no exposed port)

| Service | Profile | Internal address |
|---------|---------|-----------------|
| Scraper | normal | `familybrain-scraper` |
| Agents | normal | `familybrain-agents` |
| Email Sync | normal | `familybrain-email-sync` |
| Podcast Agents | podcast | `familybrain-podcast-agents` |

## Notes

- No port conflicts between normal and podcast profiles.
- Ollama and the OpenVINO Inference Server both run natively on Windows; services inside Docker reach them via the WSL2 host bridge IP (typically `172.23.96.1` — check with `ip route show default` in WSL2).
- To find the current WSL2 bridge IP: `ip route show default | awk '{print $3}'` (run in WSL2).
