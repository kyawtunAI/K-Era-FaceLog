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
