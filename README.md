# NovaShop: E-commerce Support Agent

A multi-agent customer support assistant for an online store.

```
UI (Next.js) ──► FastAPI ──► Managing Agent ──┬─► Order Agent   → cart queries (append) · order queries (.xlsx)
                                              └─► Support Agent → FAQ knowledge base (RAG, ChromaDB) · Gmail escalation
```

## Repository layout

```
frontend/   Next.js 16 UI (chat, orders, cart, FAQs, escalation). See frontend/README.md
backend/    FastAPI + CrewAI agents on xlsx + a FAQ vector store (RAG). See backend/README.md
e2e/        Playwright end-to-end tests (UI + API + live agents). Results: TEST_REPORT.md
backup/     the earlier AutoGen version of the agents (see backup/autogen/README.md)
```

## Run

```bash
# UI: http://localhost:3000 (runs on mock data until the backend is up)
cd frontend
npm install
npm run dev

# API: http://localhost:8000/docs
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Status

| Phase | Part | State |
|---|---|---|
| 1 | UI (Next.js) | done (mock or live API via `NEXT_PUBLIC_USE_MOCK`) |
| 2 | FastAPI (POST / PUT / GET / DELETE) | done |
| 3 | CrewAI agents (Managing, Order, Support) | done (set `OPENAI_API_KEY` in `backend/.env`). First built with AutoGen; moved to CrewAI, the AutoGen version is in `backup/autogen` |
| 4 | End-to-end tests (Playwright UI + API automation) | done, see [TEST_REPORT.md](TEST_REPORT.md) |

To point the UI at the API, create `frontend/.env.local` with `NEXT_PUBLIC_USE_MOCK=false` and `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`.

## Testing

- **End to end:** [TEST_REPORT.md](TEST_REPORT.md) has the test cases, the requirement coverage and the latest results. The Playwright suite in `e2e/` starts its own API and UI on an isolated copy of the data:

  ```bash
  cd e2e
  npm install
  npx playwright install chromium
  npx playwright test      # api + agents (live OpenAI) + ui
  npm run report           # regenerates TEST_REPORT.md
  ```

- **Backend unit/integration tests:** `cd backend && pytest` (no API key needed; the agent tests replay scripted model replies).
- **RAG evaluation:** `cd backend && python -m eval.run_eval [--faithfulness]` scores retrieval (hit@1, hit@3, MRR) and answer faithfulness (RAGAS) on a labelled question set. Results: [backend/eval/RESULTS.md](backend/eval/RESULTS.md).

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| uvicorn: `[WinError 10013] An attempt was made to access a socket…` | Port 8000 is already in use, usually by another uvicorn. Find it with `Get-NetTCPConnection -LocalPort 8000` and stop that process, or use `--port 8001` (and update `NEXT_PUBLIC_API_BASE_URL`). |
| UI: yellow "Can't reach the support API" banner | The backend isn't running or `NEXT_PUBLIC_API_BASE_URL` is wrong. Start uvicorn, then press Retry. |
| Escalation tickets stay `queued`, no email arrives | `GMAIL_APP_PASSWORD` isn't a Google App password. See "Gmail escalation" in [backend/README.md](backend/README.md). |
| VS Code: `Import "crewai…" could not be resolved` | VS Code is using another Python. [.vscode/settings.json](.vscode/settings.json) points it at `backend/.venv`; if you picked an interpreter before, run **Python: Select Interpreter** and choose `backend\.venv\Scripts\python.exe`. |
