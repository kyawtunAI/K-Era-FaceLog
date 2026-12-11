# Architecture: K-Era FaceLog AI

Version: draft 1, 12 Dec 2026.

## 1. Main parts

| # | Part | What it does | Runs on |
| --- | --- | --- | --- |
| 1 | Web app (Next.js) | All screens: sign-in, company setup, registration, kiosk QR, check-in camera, dashboard, assistant, demo. Runs MediaPipe liveness in the browser. | Vercel Hobby (project `kera-facelog-ai-web`) |
| 2 | API (FastAPI, Python) | Business rules, QR tokens, face pipeline (OpenCV), Google Sheets writes, reports, AI agent. | Vercel Hobby Python functions (project `kera-facelog-ai-api`) |
| 3 | Supabase | Postgres + pgvector (all data, face embeddings), Auth (login), Storage (thumbnails, snapshots). | Supabase free |
| 4 | Google Sheet | Copy of employees and attendance for the owner. | Owner's Google Drive |
| 5 | Groq | LLM for the AI assistant. | Groq free plan |
| 6 | Cron | Sheet retry queue, cleanup, keep Supabase awake. | GitHub Actions (scheduled workflows) |

One monorepo: `kyawtunAI/K-Era-FaceLog` with `apps/web`, `apps/api`, `supabase/` (migrations, seed), `eval/` (face and LLM evals), `docs/`.

## 2. System diagram

```mermaid
flowchart LR
  subgraph Phone[Employee phone browser]
    CAM[Camera + MediaPipe liveness]
  end
  subgraph Office[Office screen]
    KIOSK[Kiosk page: QR every 30s]
  end
  ADMIN[Admin / Owner browser]
  subgraph Vercel
    WEB[Next.js web app]
    API[FastAPI API<br/>OpenCV: YuNet + SFace + MiniFASNet]
  end
  subgraph Supabase
    AUTH[Auth]
    DB[(Postgres + pgvector)]
    ST[(Storage: thumbnails, snapshots)]
  end
  SHEET[(Company Google Sheet)]
  GROQ[Groq LLM]
  GHA[GitHub Actions cron]

  KIOSK -- get signed QR token --> API
  CAM -- scan QR, open link --> WEB
  CAM -- frames + session --> API
  ADMIN --> WEB
  WEB -- JWT --> API
  WEB -- sign in --> AUTH
  API --> DB
  API --> ST
  API -- service account --> SHEET
  API -- tool calling --> GROQ
  GHA -- /internal/tick --> API
```

## 3. Check-in sequence

```mermaid
sequenceDiagram
  autonumber
  participant K as Kiosk page
  participant P as Phone (web app)
  participant A as API (FastAPI)
  participant D as Supabase DB
  participant S as Google Sheet
  loop every 30 s
    K->>A: GET /kiosk/qr (X-Kiosk-Key)
    A-->>K: token = payload.HMAC (iat, nonce)
  end
  P->>P: Scan QR, open /c?t=token (signed-in session)
  P->>A: POST /checkin/start {token} (also warms the function)
  A->>A: Check HMAC, age <= 30 s, kiosk active
  A->>D: Employee approved? Make session (60 s, one use, random challenge)
  A-->>P: session_id, challenge ["turn_left","blink"]
  P->>P: MediaPipe: face found, do challenge, capture 3 frames
  P->>A: POST /checkin/complete (3 JPEG frames)
  A->>A: YuNet detect, yaw check, MiniFASNet anti-spoof, SFace embed
  A->>D: Compare with this employee's embeddings
  alt match and live
    A->>D: Upsert attendance (in or out), late flag
    A->>S: Append or update row (timeout 2 s)
    alt Sheet write fails
      A->>D: Put job in sheet_outbox
    end
    A-->>P: Welcome, Ko Aung, Engineering, 8:52 AM (Late / On time)
  else no match or spoof
    A->>D: Alert + small snapshot
    A-->>P: Try again (max 3 tries)
  end
```

## 4. Registration and approval flow

```mermaid
flowchart TD
  J[Open join link] --> L[Sign in with Google or email]
  L --> F[Fill form: name, dept, position, phone]
  F --> C[Read consent, tick I agree]
  C --> R[Face steps: straight, left, right, blink, straight]
  R --> V{Server checks: one face, quality, anti-spoof, same person}
  V -- fail --> R
  V -- pass --> E[Save 5 embeddings + 1 thumbnail. Status pending]
  E --> DUP{Face matches another employee?}
  DUP -- yes --> W[Warning shown to admin]
  DUP -- no --> Q[Admin approval list]
  W --> Q
  Q -- approve --> OK[Status approved, add row to Employees tab]
  Q -- reject --> RJ[Status rejected, face data deleted]
```

## 5. Data flow rules

- The database is the source of truth. The Sheet is a copy.
- Times are stored as UTC (`timestamptz`). `work_date` and late flags use the company time zone (default `Asia/Yangon`, UTC+6:30). The UI and Sheet show local time.
- The browser sends frames, not embeddings. The server makes every face decision.
- The AI agent reads data only through fixed tools that run fixed SQL with the company id from the session.

## 6. Data model (Postgres)

All tables have `id uuid pk default gen_random_uuid()` unless shown, and `created_at timestamptz default now()`. Row Level Security on for every table. The API uses the service role and checks access in code; RLS blocks direct client reads that are not allowed.

### companies
| Column | Type | Notes |
| --- | --- | --- |
| name | text | |
| timezone | text | default `Asia/Yangon` |
| work_start | time | default 09:00 |
| grace_minutes | int | default 10 |
| work_end | time | default 17:00 |
| work_days | int[] | ISO weekdays, default {1,2,3,4,5} |
| sheet_id | text null | Google Sheet id |
| sheet_status | text | `not_linked`, `ok`, `error` |
| sheet_error | text null | |
| join_code | text unique | for join link |
| is_demo | bool | default false |

### members
| Column | Type | Notes |
| --- | --- | --- |
| user_id | uuid pk, fk auth.users | one company per user in MVP |
| company_id | uuid fk | |
| role | text | `owner`, `admin`, `employee`, `demo_admin` |
| locale | text | `my` or `en` |

### departments
| Column | Type | Notes |
| --- | --- | --- |
| company_id | uuid fk | |
| name | text | unique per company |

### employees
| Column | Type | Notes |
| --- | --- | --- |
| company_id | uuid fk | |
| user_id | uuid fk null | null for seeded demo staff |
| code | text | short id like `E01`, unique per company |
| full_name | text | |
| department_id | uuid fk | |
| position | text | |
| phone | text | |
| status | text | `pending`, `approved`, `rejected` |
| consent_at | timestamptz null | |
| face_registered_at | timestamptz null | |
| thumbnail_path | text null | Storage path |
| duplicate_of | uuid null | set if face looks like another employee |
| approved_by | uuid null | |
| approved_at | timestamptz null | |
| sheet_row | int null | row number in Employees tab |
| demo_expires_at | timestamptz null | demo viewers only |

### face_embeddings
| Column | Type | Notes |
| --- | --- | --- |
| employee_id | uuid fk on delete cascade | |
| company_id | uuid fk | |
| embedding | vector(128) | SFace output, L2-normalized |
| model | text | `sface_2021dec` |
| pose | text | `front`, `left`, `right` |
Index: HNSW on `embedding vector_cosine_ops` (small, but ready for 1:N duplicate checks).

### kiosks
| Column | Type | Notes |
| --- | --- | --- |
| company_id | uuid fk | |
| name | text | |
| key_hash | text | SHA-256 of kiosk key (key shown once) |
| last_seen_at | timestamptz | |
| active | bool | |

### checkin_sessions
| Column | Type | Notes |
| --- | --- | --- |
| company_id, kiosk_id, employee_id | uuid | |
| qr_nonce | text | from token |
| challenge | text[] | e.g. {turn_left, blink} |
| status | text | `open`, `done`, `failed`, `expired` |
| tries | int | max 3 |
| expires_at | timestamptz | now + 60 s |
Unique (employee_id, qr_nonce): one use of a QR per employee.

### attendance
| Column | Type | Notes |
| --- | --- | --- |
| company_id, employee_id | uuid | |
| work_date | date | in company time zone |
| check_in_at | timestamptz | |
| check_out_at | timestamptz null | |
| status | text | `on_time`, `late` |
| late_minutes | int | 0 if on time |
| sheet_row | int null | |
| sheet_synced | bool | |
Unique (employee_id, work_date).

### attendance_events (audit)
| Column | Type | Notes |
| --- | --- | --- |
| company_id, employee_id, session_id | uuid | |
| kind | text | `in`, `out`, `rejected` |
| similarity | real | best cosine score |
| spoof_score | real | live probability |
| yaw_deg | real | from the turn frame |
| server_ms | int | time spent on server |

### alerts
| Column | Type | Notes |
| --- | --- | --- |
| company_id | uuid | |
| kind | text | `late`, `unknown_face`, `liveness_failed` |
| employee_id | uuid null | the signed-in employee |
| suspect_employee_id | uuid null | 1:N best match if any |
| snapshot_path | text null | 160 px JPEG in Storage |
| details | jsonb | scores, reason |
| read_at | timestamptz null | |

### sheet_outbox
| Column | Type | Notes |
| --- | --- | --- |
| company_id | uuid | |
| op | text | `employee_upsert`, `attendance_in`, `attendance_out` |
| ref_id | uuid | employee or attendance id |
| attempts | int | |
| next_try_at | timestamptz | backoff: 1, 5, 15, 60 min |
| last_error | text null | |
| done_at | timestamptz null | |

### assistant_logs
| Column | Type | Notes |
| --- | --- | --- |
| company_id, user_id | uuid | |
| question, answer | text | |
| tool_calls | jsonb | names, args, row counts |
| model | text | |
| tokens_in, tokens_out, latency_ms | int | |

Storage buckets (private): `thumbnails/{company}/{employee}.jpg`, `snapshots/{company}/{alert}.jpg`. Read only through short signed URLs from the API.

Size check: 150 employees × 5 embeddings × 128 floats ≈ 0.4 MB. 3,000 events/month ≈ 1 MB. Far below 500 MB. Snapshots 20 KB each, 30-day life ≈ under 50 MB.

## 7. API endpoints

Base: `https://kera-facelog-ai-api-k-era1.vercel.app/api/v1`. The deployment is private (Vercel Authentication). Auth: `Authorization: Bearer <Supabase JWT>` unless noted. Errors: `{error: {code, message}}`.

### Public and system
| Method | Path | Who | What |
| --- | --- | --- | --- |
| GET | /health | anyone | DB ping, model loaded flag |
| POST | /demo/session | anyone | Starts demo: signs in anonymously (done by web), adds member to demo company as `demo_admin` or demo employee |
| POST | /internal/tick | cron secret | Run sheet outbox, expire sessions, small DB query (keeps Supabase awake) |
| POST | /internal/cleanup | cron secret | Delete demo faces > 24 h, snapshots > 30 days, reset demo data |

### Company and Sheet
| Method | Path | Who | What |
| --- | --- | --- | --- |
| POST | /companies | signed in, no company | Create company, become owner |
| GET | /companies/me | member | Company info and settings |
| PATCH | /companies/me | owner | Time zone, work hours, grace, work days |
| GET | /companies/me/join-link | owner, admin | Join link |
| POST | /join/{join_code} | signed in | Become employee (pending) |
| GET | /sheet/service-account | owner | Email to share the Sheet with |
| POST | /sheet/link | owner | `{sheet_url}` → test access, make tabs and headers |
| GET | /sheet/status | owner, admin | Status, last error, outbox size |
| POST | /members/{user_id}/role | owner | Make admin or employee |
| DELETE | /companies/me | owner | Delete company and all data |

### Employees and faces
| Method | Path | Who | What |
| --- | --- | --- | --- |
| GET | /departments | member | List |
| POST | /departments | owner, admin | Add |
| POST | /employees/me | employee | Form + consent |
| POST | /employees/me/face/start | employee | Get liveness challenge for registration |
| POST | /employees/me/face | employee | 5 frames (multipart) → embeddings |
| DELETE | /employees/me/face | employee | Delete my face data |
| GET | /employees/me | employee | My status and this month's records |
| GET | /employees | owner, admin | List, filter by status/department |
| POST | /employees/{id}/approve | owner, admin | Approve, queue Sheet row |
| POST | /employees/{id}/reject | owner, admin | Reject, delete face data |
| DELETE | /employees/{id} | owner, admin | Delete employee and face data |
| GET | /employees/{id}/thumbnail | owner, admin | Signed URL |

### Kiosk and check-in
| Method | Path | Who | What |
| --- | --- | --- | --- |
| POST | /kiosks | owner, admin | Create kiosk, returns key once |
| GET | /kiosk/qr | `X-Kiosk-Key` | `{url, expires_at}`; new token each call |
| POST | /checkin/start | employee | `{token}` → `{session_id, challenge, expires_at}` |
| POST | /checkin/complete | employee | multipart: session_id, 3 frames, client liveness info → result |

### Dashboard, alerts, reports, assistant
| Method | Path | Who | What |
| --- | --- | --- | --- |
| GET | /dashboard/today | owner, admin, demo_admin | In now, left, not arrived, late |
| GET | /dashboard/stats?from&to | same | Daily rate, daily late, department table |
| GET | /alerts?kind&unread | same | List |
| POST | /alerts/{id}/read | owner, admin | Mark read |
| GET | /alerts/{id}/snapshot | owner, admin | Signed URL |
| GET | /reports/monthly?month=YYYY-MM | same | .xlsx file |
| POST | /assistant/ask | same | `{question}` → `{answer, lang, tools_used}` |

## 8. QR token

- Payload (JSON, base64url): `{v:1, c:company_id, k:kiosk_id, iat:unix_seconds, n:random_8_bytes}`.
- Token: `payload + "." + base64url(HMAC_SHA256(QR_SECRET, payload))`. One secret in env; rotate by redeploy.
- Check: signature ok (constant-time compare), `now - iat <= 30`, `iat <= now + 2`, kiosk active, kiosk company = employee company.
- The kiosk asks for a new token every 30 s. It only refreshes while the page is visible and within work hours ± 2 h, to save calls.
- After a valid scan, the check-in session (60 s) carries on, so a slow liveness step does not fail because the QR changed.

## 9. Check-in / check-out rule

- No row for today → check-in. Late if local time > work_start + grace. `late_minutes = local time − work_start` (rounded down).
- Row exists, last scan ≥ 5 minutes ago → check-out (update `check_out_at`).
- Row exists, last scan < 5 minutes ago → "Already checked in at 8:52 AM". No new row.
- Weekend or holiday scans still work (no late flag outside work days).

## 10. Google Sheet layout

Tab `Employees`: Employee ID | Name | Department | Position | Phone | Status | Approved at
Tab `Attendance`: Date | Employee ID | Name | Department | Arrival | Leaving | Status | Late minutes

- Check-in: `values.append` → save returned row number in `attendance.sheet_row`.
- Check-out: `values.update` on that row's Leaving cell.
- Use `valueInputOption=USER_ENTERED` so dates and times show as dates and times.

## 11. Hosting (one reason each)

| Part | Host | Reason |
| --- | --- | --- |
| Next.js web | Vercel Hobby | Free, no card, best Next.js host, fast CDN; non-commercial use is allowed. |
| FastAPI API | Vercel Hobby Python functions | No sleep (cold start is seconds, not a minute like Render free) and 2 GB / 1 vCPU, enough for small face models. |
| DB, Auth, files | Supabase free | Postgres + pgvector + Auth + Storage in one free project, no card. |
| LLM | Groq free | No card, fast, has tool calling, Kyaw is in Thailand, where Groq works. Calls go from the Vercel server, so where employees are does not matter. |
| Cron | GitHub Actions | Free for public repos; Vercel Hobby cron runs only once a day. |
| Code | GitHub `kyawtunAI/K-Era-FaceLog` (public) | Portfolio, free Actions. |
| Face models | Bundled into the API at build time | No extra service. |

Not used: Render free (0.1 CPU, 512 MB, ~1 min cold start, too slow for face work in 5 s), Hugging Face Docker Spaces (now need a paid plan), Cerebras (now needs a card), GitHub Models (retired July 2026), Gemini (not chosen for the MVP; Kyaw is in Thailand, so it can be a later fallback).

## 12. Free-tier limits we must stay under

| Service | Limit (checked Dec 2026) | Our expected use | Risk |
| --- | --- | --- | --- |
| Vercel Hobby | 4 active CPU hours/month, 1M function calls, 100 GB transfer, 300 s max function time, 2 GB / 1 vCPU, Python bundle 500 MB, 4.5 MB request body | ~3,000 check-ins × ~1 s CPU ≈ 0.9 h; kiosk QR polling ~2 calls/min in work hours ≈ 30k calls/month/kiosk | Medium: CPU hours if the demo goes viral. If exceeded, functions pause up to 30 days. Rate-limit the demo. |
| Supabase free | 500 MB DB, 1 GB storage, 5 GB egress, 50k MAU, pauses after 1 week low activity, 2 projects | < 50 MB DB, < 100 MB storage | Low. Cron tick every 15 min keeps it active. |
| Supabase Auth mailer | Built-in mailer only sends to team members; ~2 emails/hour | No emails (Google sign-in, confirm off) | Low |
| Groq free | gpt-oss-120b: 30 RPM, 1,000 RPD, 8,000 TPM, 200k TPD (per org) | ~3 LLM calls per question; ≤ 100 questions/day | Medium: 8k tokens/minute is tight for Burmese. Keep prompts small. |
| Google Sheets API | 300 writes/min per project, 60 writes/min per user (service account = one user), no daily cap | Peak 9:00 rush: 50 people in 10 min ≈ 5/min | Low. Outbox retry on 429. |
| GitHub Actions | Free for public repos; schedules can be late by minutes; disabled after 60 days without repo activity | Every 15 min | Low. Note in README. |
