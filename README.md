# K-Era FaceLog AI

K-Era FaceLog AI is a face check-in system for small companies. It is a portfolio project. It costs $0 to build and run.

## The problem

Small companies track attendance on paper, Excel, or fingerprint machines.
Friends check in for each other ("buddy check-in").
Reports take manual work.

## The fix

- The office screen shows a QR code. It changes every 30 seconds.
- The employee scans it with their own phone. No app is needed.
- The phone checks that a real, live person is there (blink and head turn).
- The server matches the face and writes a row to the company Google Sheet.
- The phone shows: "Welcome, Ko Aung, Engineering, 8:52 AM".
- Admins see a dashboard, alerts, and a monthly report.
- Owners and admins can ask an AI assistant in English or Burmese: "Who was late most this month?"

## Stack (short)

| Part | Choice |
| --- | --- |
| Web app | Next.js on Vercel Hobby |
| API | FastAPI (Python) on Vercel Hobby (Python functions) |
| Face models | YuNet (detect) + SFace (match) + MiniFASNet (anti-spoof), run on the server with OpenCV |
| Liveness UI | MediaPipe Face Landmarker in the browser |
| Database, login, files | Supabase free (Postgres + pgvector, Auth, Storage) |
| Google Sheet | Service account; the owner shares the Sheet with it |
| AI assistant | Groq free (gpt-oss-120b), LangGraph agent with fixed read-only tools |
| Cron jobs | GitHub Actions (public repo, free) |

## Docs

- [docs/requirements.md](docs/requirements.md): user stories and needs
- [docs/architecture.md](docs/architecture.md): parts, data flow, data model, API, hosting
- [docs/ai-design.md](docs/ai-design.md): face pipeline, liveness, AI assistant, evals, cost
- [docs/decisions.md](docs/decisions.md): open questions, choices, sources
- [docs/tasks.md](docs/tasks.md): milestones and build tasks for the Builder bot

## Status

Design draft, 12 Dec 2026. Not yet approved. No app code yet.

## Local setup

Run the M0 skeleton from a checkout of this repo. The design text above is unchanged.

One command, with Docker:

```bash
docker compose up --build
```

- Web: http://localhost:3000
- Liveness spike: http://localhost:3000/spike/liveness
- API health: http://localhost:8000/api/v1/health

The local database password in `docker-compose.yml` is only for that container.

Without Docker:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r apps/api/requirements.txt -r apps/api/requirements-dev.txt
cd apps/api && python scripts/download_models.py
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

In another shell, from `apps/web`: `npm ci` then `npm run dev`.

Copy `.env.example` to `.env` when you have keys. Do not commit `.env`.

### Groq tool-call check

Start the API with `LLM_API_KEY` or `GROQ_API_KEY` set to a Groq free key (no card). Then:

```bash
python3 scripts/check_groq.py
```

The script prints PASS or FAIL, the HTTP status, latency, and the model. It does not read the key. The API does.

The deployed API is private (Vercel Authentication): https://kera-facelog-ai-api-k-era1.vercel.app. The web app is https://kera-facelog-ai-web-k-era1.vercel.app. If the script prints api_http_status 401, set `VERCEL_AUTOMATION_BYPASS_SECRET` (sent as `x-vercel-protection-bypass`). The Groq key is not on Vercel yet.

```bash
API_URL=https://kera-facelog-ai-api-k-era1.vercel.app python3 scripts/check_groq.py
```

### Google Sheet check

Share a test Sheet with the service account, then:

```bash
GOOGLE_SA_JSON='...' GOOGLE_TEST_SHEET_ID='...' python3 scripts/check_google_sheet.py
```

That needs the packages in `apps/api/requirements.txt`. It was not run here (no service account).
