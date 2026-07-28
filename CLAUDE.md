# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Architecture

This is a **combined FastAPI server** that serves two things from one process:

1. **Personal homepage** (`index.html`) — cinematic single-page site with particle canvas, glass morphism, film grain effects, contact info, TOC sidebar
2. **WeRead Dashboard SPA** — React app at `/books` showing the user's WeChat Reading data (bookshelf, highlights, reviews, stats, knowledge graph)

```
deploy/
├── server.py              ← Single FastAPI entry point (production)
├── index.html             ← Personal homepage (served at /)
├── assets/                ← Homepage static assets (images, cute_pic/)
├── lib/                   ← WeRead skill libraries
│   ├── knowledge_base.py  ← SQLite data layer (schema + CRUD)
│   ├── sync.py            ← WeRead API → SQLite incremental sync
│   ├── embedding.py       ← Semantic search (cosine similarity over stored vectors)
│   └── ...                ← Utility scripts
├── web/
│   ├── server.py          ← Standalone dashboard server (dev/local use, richer API)
│   ├── llm.py             ← LLM integration (summaries, concept extraction)
│   ├── frontend/          ← React + Vite + Tailwind + Recharts SPA
│   │   ├── dist/          ← Pre-built production bundle (tracked in git for Railway)
│   │   └── src/           ← React source
│   └── standalone/        ← Standalone packaging toolchain
├── data/                  ← Runtime data (gitignored): knowledge.db, api_key, llm.json
└── requirements.txt       ← fastapi, uvicorn, jieba
```

## Key architectural details

- **Single server, dual purpose**: `server.py` checks the request path — `/` returns `index.html`, `/api/*` hits the WeRead API, and everything else falls through to the SPA (`web/frontend/dist/index.html`).
- **Two asset directories conflict**: `server.py` mounts `assets/` (homepage images) at `/assets`. The SPA's Vite build also outputs JS/CSS to `/assets/`. When the SPA's `index.html` requests `/assets/index-xxx.js`, FastAPI's mount for homepage assets wins → 404. **This is a known unresolved bug.**
- **Data layer**: The WeRead skill syncs from `i.weread.qq.com/api/agent/gateway` to a local SQLite database (`data/knowledge.db`). The server reads this DB directly — no separate backend process.
- **Deployment**: Railway auto-deploys on `git push` to the `main` branch. `Procfile` runs `python server.py`.
- **web/server.py vs server.py**: The standalone `web/server.py` has a much richer API (timeline, echoes, insight, graph, backfill, etc.) and is used for local development. The deploy `server.py` has a minimal API subset. They share the same `lib/` code.

## Commands

```bash
# Run locally
cd deploy
pip install -r requirements.txt
python server.py                          # → http://localhost:8765

# Run the richer standalone dashboard server (dev)
cd deploy/web
pip install -r requirements.txt
python server.py                          # → http://localhost:8765

# Frontend dev mode (with hot reload, proxies /api to :8765)
cd deploy/web/frontend
npm install
npm run dev                               # → http://localhost:5173

# Frontend production build
cd deploy/web/frontend
npm run build                             # outputs to dist/

# Sync WeRead data
cd deploy
PYTHONIOENCODING=utf-8 python lib/sync.py           # incremental
PYTHONIOENCODING=utf-8 python lib/sync.py --force   # full re-sync

# Initialize/check database
cd deploy
python lib/knowledge_base.py

# Embedding status / backfill
python lib/embedding.py --status
python lib/embedding.py --backfill

# Deploy (auto-deploys on Railway)
git add -A && git commit -m "..." && git push
```

## Environment variables

| Variable | Purpose |
|----------|---------|
| `WEREAD_API_KEY` | WeRead API key (stored in `data/api_key` file, or Railway env var) |
| `WEREAD_DATA_DIR` | Override default `data/` directory path |
| `WEREAD_KB_PATH` | Override SQLite database path |
| `PORT` | Server port (default 8765) |

## Data schema (SQLite)

- `books` — book metadata + reading progress
- `highlights` — personal highlights with book/chapter references
- `reviews` — personal annotations/comments
- `concepts` — LLM-extracted concept tags linking highlights cross-book
- `summaries` — cached daily/book-completion summaries
- `sync_state` — incremental sync cursors
- `embeddings` — float32 vector BLOBs for semantic search

## Frontend SPA routes

| Route | Page |
|-------|------|
| `/books` | Bookshelf with search/filter/sort |
| `/books/:id` | Book detail (highlights by chapter, reviews) |
| `/knowledge` | Full-text keyword search |
| `/echoes` | Cross-book semantic echoes |
| `/insight` | Reading insights (connections, reread, themes) |
| `/graph` | Concept knowledge graph |
| `/write` | Writing desk with AI-assisted exploration |
| `/stats` | Reading statistics dashboard |

## Important notes

- The repo root for git is `deploy/`. All paths in this file are relative to `deploy/`.
- `data/` is gitignored — sensitive files (api_key, knowledge.db, llm.json) should never be committed.
- `web/frontend/dist/` IS tracked in git (added with `-f`), so Railway can serve the pre-built SPA.
- The homepage `index.html` uses relative paths (`/books`, `/assets/...`) — not absolute URLs — for deployment portability.
- On Windows, always set `PYTHONIOENCODING=utf-8` when running Python scripts that handle CJK text.
