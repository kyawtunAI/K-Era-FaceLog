# Build Tasks: K-Era FaceLog AI

Version: draft 1, 12 Dec 2026. For the Builder bot. Do tasks in order. One task = one small PR. Each task has a "Done when" check. Read requirements.md, architecture.md, ai-design.md, decisions.md first.

Rules for every task:
- $0 only. Never add a card. Never use a paid plan or trial that needs a card.
- Secrets only in env vars (Vercel, GitHub secrets). Never commit secrets or model files.
- Python: FastAPI, Pydantic, pytest, ruff. Web: Next.js (App Router, TypeScript), Tailwind, shadcn/ui.
- All UI text goes through i18n keys (English first; Burmese in M7).

---

## M0. Setup and spikes (prove the risky parts first)

**T0.1 Repo skeleton.** Monorepo `kyawtunAI/K-Era-FaceLog`: `apps/web`, `apps/api`, `supabase/`, `eval/`, `docs/`. README stub, `.gitignore`, `.env.example`, MIT license.
Done when: repo has the folders and `.env.example` lists every env var from architecture.md.
Done.

**T0.2 CI.** GitHub Actions: ruff + pytest for `apps/api`; lint + typecheck + build for `apps/web`.
Done when: a PR shows both checks green.
Done.

**T0.3 Supabase project.** Create free project (region Singapore). Enable pgvector. Turn on Google and email+password sign-in (email confirm off) and anonymous sign-in.
Done when: `select '[1,2]'::vector` works, and a test user can sign in with Google on localhost.
Missing: the Supabase project kera-facelog (Singapore) exists, pgvector works, and the auth settings are done; only the Google sign-in test on localhost is left.

**T0.4 Vercel projects.** `kera-facelog-ai-web` (root `apps/web`) and `kera-facelog-ai-api` (root `apps/api`, FastAPI) on Vercel Hobby. `GET /api/v1/health` returns `{ok:true}`.
Done when: both deploy from `main`, health URL works.
Done. Health returns {"ok":true,"db":"not_configured","models_present":true} at https://kera-facelog-ai-api-k-era1.vercel.app, and https://kera-facelog-ai-web-k-era1.vercel.app loads. Deployed by CLI on Vercel Hobby (region sin1, commit 12d4221); Git is not linked yet, so pushes to main do not auto-deploy. The deployments are private (Vercel Authentication).

**T0.5 Spike: face models on Vercel.** Build script downloads YuNet, SFace, MiniFASNet (pinned URLs + SHA-256). Endpoint `/api/v1/spike/face` takes 3 JPEGs and returns detect + embed + anti-spoof timings.
Done when: bundle < 500 MB; warm server time for 3 frames ≤ 1.5 s; cold start time written in the PR.
Done. Bundle 414.74 MB. Warm server median 298 ms for 3 frames. Cold first call 5.17 s end to end (server 486 ms). Vercel Hobby, region sin1, commit 12d4221.

**T0.6 Spike: Groq free API.** Make a Groq account with no card. Call `openai/gpt-oss-120b` with one tool and a Burmese question.
Done when: the call works from the deployed API on Vercel (Kyaw is in Thailand, so no Myanmar region check is needed); the answer and token count are pasted in the PR. If it fails, stop and tell Architect (plan B: OpenRouter free).
Missing: the tool call has not been run from the deployed API, and the answer and token count are not in a PR.

**T0.7 Google service account.** Google Cloud project (no billing), enable Sheets API, create service account, put JSON in env `GOOGLE_SA_JSON`.
Done when: a test script appends a row to a test Sheet shared with the service account.
Missing: no service account yet, so the script has not appended a row.

**T0.8 Spike: MediaPipe on phones.** Page `/spike/liveness` shows blink and yaw values live.
Done when: works on one iPhone (Safari) and one cheap Android (Chrome); FPS for each written in the PR.
Missing: not run on an iPhone or a cheap Android, and no phone FPS is written in a PR.

## M1. Data, auth, company

**T1.1 DB migrations.** All tables from architecture.md §6 with indexes, unique keys, RLS on.
Done when: `supabase db reset` runs clean; a test checks every table exists and RLS is on.

**T1.2 JWT auth in FastAPI.** Dependency that checks the Supabase JWT and loads `member` (role, company).
Done when: tests: no token → 401; wrong company → 403; right role → 200.

**T1.3 Sign-in pages.** Google and email+password sign-in, sign-out, session kept.
Done when: user signs in on phone, closes browser, opens again, still signed in.

**T1.4 Create company + settings.** `POST /companies`, `GET/PATCH /companies/me`, settings page (time zone, work start, grace, work end, work days).
Done when: owner creates a company and changes settings; non-owner PATCH gets 403.

**T1.5 Departments + join link + roles.** Departments CRUD, join link, `POST /join/{code}`, owner makes admin.
Done when: a second user joins by link as pending employee; owner makes them admin; tests pass.

## M2. Google Sheet linking

**T2.1 Link Sheet.** Page shows service account email and steps; `POST /sheet/link` tests access and makes the 2 tabs with headers.
Done when: linking a shared Sheet → status `ok`; not-shared Sheet → clear error message.

**T2.2 Sheet writer.** Module with `append_attendance`, `update_checkout`, `upsert_employee` (2 s timeout, `USER_ENTERED`, local time format).
Done when: unit tests with a fake client pass; manual run writes correct rows.

**T2.3 Outbox + tick.** On failure write `sheet_outbox`; `/internal/tick` (cron secret) retries with backoff and batching.
Done when: test: Sheet unshared → rows queue; reshare → next tick writes them; dashboard shows queue count.

**T2.4 Cron workflow.** GitHub Actions: tick every 15 min, cleanup daily.
Done when: workflow runs show 200 responses for a day.

## M3. Face pipeline and registration

**T3.1 Face service module.** `detect`, `align_embed`, `anti_spoof`, `estimate_yaw`, `cosine` using OpenCV; models loaded once per instance.
Done when: unit tests on sample images (same person > T_match, different < T_match, face count, yaw sign).

**T3.2 Registration form + consent.** `POST /employees/me`, form page, consent text, `consent_at` saved.
Done when: form saves; cannot go to face step without consent.

**T3.3 Browser liveness component.** Reusable React component: camera, guide box, quality checks, challenge steps, frame capture, simple-mode fallback.
Done when: on two phones it returns frames for each challenge; simple mode starts when MediaPipe is forced off.

**T3.4 Face registration API.** `/employees/me/face/start` and `/employees/me/face`: server checks (ai-design A3/A4), save 5 embeddings + thumbnail, duplicate check.
Done when: real person passes; printed photo fails; registering the same face twice sets `duplicate_of`.

**T3.5 Approval screen.** Pending list with thumbnail and duplicate warning; approve / reject; approve queues Employees-tab row.
Done when: approve → Sheet row appears; reject → embeddings and thumbnail deleted.

## M4. Kiosk and check-in

**T4.1 QR token module.** Sign and verify (ai-design / architecture §8).
Done when: tests: valid → ok; 31 s old → rejected; bad signature → rejected; future iat → rejected.

**T4.2 Kiosk.** Create kiosk (key shown once), `GET /kiosk/qr`, kiosk page with big QR, countdown, refresh every 30 s while visible.
Done when: QR changes every 30 s; wrong key → 401.

**T4.3 Check-in start.** `/checkin/start`: verify token, approved employee, make session with random challenge, warm models.
Done when: tests: unapproved → 403; reused nonce → 409; returns challenge.

**T4.4 Check-in complete.** `/checkin/complete`: all server checks, in/out rule, late rule, attendance + event rows, Sheet write, alerts with snapshot, 3-try limit.
Done when: tests for on-time, late, check-out, "already checked in", wrong face → `unknown_face` alert with 1:N suspect, spoof → `liveness_failed` alert.

**T4.5 Check-in pages.** `/c?t=…` page → liveness → result screen ("Welcome, Ko Aung, Engineering, 8:52 AM", late badge) or retry.
Done when: full flow works on a phone against the live kiosk; Sheet row appears.

**T4.6 Timing log.** Record `server_ms` and client total time; simple admin page with p50/p90.
Done when: 20 test check-ins show p50/p90.

## M5. Dashboard, alerts, report

**T5.1 Today view.** `/dashboard/today` + page: in now, left, not arrived, late; refresh every 30 s.
Done when: numbers match DB in a seeded test.

**T5.2 Stats and charts.** `/dashboard/stats` + daily rate chart, daily late chart, department table.
Done when: seeded November numbers match ai-design B6 table.

**T5.3 Alerts.** List, filters, snapshot (signed URL), mark read; late alerts made at check-in.
Done when: each alert kind shows; snapshot opens; read state saves.

**T5.4 Monthly report.** `/reports/monthly?month=` returns .xlsx (summary + daily sheets); download button.
Done when: November 2026 demo report totals match ai-design B6.

**T5.5 My attendance (employee).** Employee page with this month's records.
Done when: employee sees only their own rows.

## M6. AI assistant

**T6.1 Tools.** 7 read-only tools (ai-design B3) with Pydantic args, read-only transaction, company id from session.
Done when: unit tests for each tool on seed data match B6 numbers; a tool cannot read another company.

**T6.2 Agent.** LangGraph ReAct agent, system prompt (B4), language detect, Zawgyi check, max 4 rounds, fallback models, logs.
Done when: `/assistant/ask` answers Q1 and Q7 correctly; 429 triggers fallback in a test.

**T6.3 Chat UI.** Chat panel on dashboard with "tools used" chips, sample question buttons, limits message.
Done when: owner and demo_admin can chat; employee cannot (403).

**T6.4 Assistant eval.** `eval/assistant/run_eval.py` with the 10 questions (B7), frozen clock, scoring rules; run on both Groq models.
Done when: 10/10 on 2 of 3 runs for the chosen model; results table saved in `eval/assistant/results.md`.

## M7. Burmese, demo, privacy

**T7.1 Burmese UI.** `my` translation file for all keys, Noto Sans Myanmar, language toggle saved per user.
Done when: every page shows no English left in Burmese mode (a test checks for missing keys).

**T7.2 Demo seed.** Seed script for "Golden Lotus Trading" with exact B6 numbers plus the last 14 days of rolling data; test checks totals.
Done when: `test_seed.py` passes.

**T7.3 Demo mode.** "Try as Admin" (anonymous sign-in → demo_admin, read-only), "Try check-in" (auto-approved demo employee), demo kiosk, public view-only demo Sheet link, rate limits.
Done when: a fresh browser can try both flows with no sign-up; demo_admin cannot change settings.

**T7.4 Delete flows.** Delete my face data; admin delete employee; owner delete company; cleanup job (demo 24 h, snapshots 30 days).
Done when: tests show embeddings, thumbnails, and snapshots are gone after each delete and after cleanup.

**T7.5 Rate limits and security pass.** Limits from requirements N14 and F6.5; check every endpoint's role guard.
Done when: a test table of endpoint × role passes.

## M8. Evals, polish, launch

**T8.1 LFW eval.** `eval/face/lfw.py` (6,000 pairs, 10 folds) with our pipeline.
Done when: accuracy and threshold saved in `eval/face/results.md`.

**T8.2 Phone test set + threshold.** Collect consented volunteer set (ai-design A8), run eval, pick T_match and anti-spoof threshold.
Done when: accuracy ≥ 95% and FAR ≤ 1% reported (or a written gap + plan B result with InsightFace `buffalo_s`).

**T8.3 Spoof test.** Printed photo and screen replay attempts.
Done when: APCER and BPCER reported; APCER ≤ 5% or the gap is written in README.

**T8.4 Speed test.** 50 real check-ins incl. 5 cold starts.
Done when: p50/p90 system time in README; p90 ≤ 5 s (warm) or a written gap.

**T8.5 README.** What it is, screenshots, architecture diagram, how to run, eval results (face, spoof, speed, assistant), $0 cost table, privacy note, known limits (QR forwarding, cheap phones, Burmese LLM quality).
Done when: a new dev can run it locally from the README alone.

**T8.6 Demo video.** 1–2 minute screen + phone recording: kiosk QR → phone check-in → Sheet row → dashboard → Burmese question.
Done when: video link in README.

**T8.7 Free-tier check.** Check Vercel, Supabase, Groq usage pages after one week of demo.
Done when: all under 50% of limits, screenshot notes in `docs/ops.md`.

---

Totals: 9 milestones (M0–M8), 49 tasks.
