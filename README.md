# Automated System Architecture Design Studio (ASADS)

Local-first platform for designing software architecture, running automated rule/graph analysis,
statically analyzing multi-language codebases, recommending patterns, and generating technical
documentation (PDF). It needs **no external AI or authentication API keys**.

## Features
- Visual architecture designer (React Flow) with versioned workspaces and diagrams
- Rule-based architecture analysis and pattern recommendation engines
- GitHub import: scan any public repository by `owner/repo` or URL (github.com only, size-capped, redirect-checked)
- Static codebase and dependency analyzers (complexity via radon, graphs via networkx)
- Documentation generator (PDF via reportlab) with version history
- Architecture Decision Records (ADRs): per-project decision log with lifecycle (proposed → accepted → deprecated/superseded), supersession links, tags, search and Markdown export
- Security: Argon2 password hashing, TOTP, WebAuthn passkeys, RBAC, CSRF, field encryption, audit log

## Tech stack
FastAPI, SQLAlchemy 2 (async), Alembic, SQLite (dev) / PostgreSQL (prod), React 18, TypeScript, Vite, Tailwind, Zustand.

## Project layout
```
backend/    FastAPI app (api, core, db, engines, models, repositories, schemas, security, services), tests, migrations
frontend/   React + TypeScript SPA (pages, components, stores, api client), unit tests
scripts/    Utilities (LOC counter, DB backup)
```

## Install
Requirements: Python 3.11+, Node.js 20+.

```bash
cp .env.example .env        # then set SECRET_KEY, CSRF_SECRET, FIELD_ENCRYPTION_KEY

cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

cd ../frontend
npm ci
```

## Build
```bash
cd frontend && npm run build        # production bundle in frontend/dist
docker compose build                # optional: backend + frontend + PostgreSQL images
```

## Run
```bash
# Backend (from backend/)
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Frontend (from frontend/)
npm run dev
```
Open http://localhost:5173. The first registered user becomes `super_admin`.
Or run everything with `docker compose up`.

## Test
```bash
cd backend && pytest -v --cov=app      # backend tests + coverage
cd frontend && npm test                 # frontend unit tests
python scripts/loc_counter.py           # production LOC audit
```

## Configuration
All settings are environment variables; see `.env.example`. Never commit `.env`.

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md). Work on feature branches and merge through pull requests.
