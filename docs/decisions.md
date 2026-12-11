# Decisions: K-Era FaceLog AI

Version: draft 1, 12 Dec 2026. Free-tier facts were checked on 12 Dec 2026. They change often; re-check in M0.

## D1. Face matching and liveness: browser or server?

**Choice: hybrid. Browser does liveness UX (MediaPipe). Server does every decision (YuNet + SFace + MiniFASNet with OpenCV on Vercel Python functions).**

Options looked at:

| Option | Good | Bad |
| --- | --- | --- |
| All in browser (face-api.js / Human for embeddings, MediaPipe for liveness) | No server compute, fast | Anyone can send a fake embedding or a fake "liveness ok" flag. Not safe for attendance. |
| Browser liveness + server match on Render free | His usual host | Render free: 0.1 CPU, 512 MB, sleeps after 15 min, ~1 min to wake. Breaks the 5 s goal and is slow for face models. |
| Server on Hugging Face Spaces | 2 vCPU, 16 GB free | Docker/Gradio Spaces on free CPU now need a PRO subscription (paid). |
| **Browser liveness + server checks on Vercel Python** | 2 GB / 1 vCPU, cold start in seconds, no sleep, free, 500 MB Python bundle | 4 active CPU hours/month on Hobby; cold start adds 2–4 s sometimes |

Trust design:
- The QR token is HMAC-signed and expires in 30 s, so a person must see the office screen.
- The check-in session is server-made, one-use, 60 s, with a random challenge.
- The browser sends raw frames. The server checks head turn (yaw from landmarks), anti-spoof, and face match itself. Client liveness is only a helper.
- Known limit: someone can photo the QR and send it to a friend outside within 30 s. GPS/Wi-Fi checks are out of scope. The friend must still pass their own face check, so it only lets a person check *themselves* in from outside, not a buddy. Written in README.

Models: SFace (Apache 2.0) instead of InsightFace ArcFace because InsightFace pretrained models are non-commercial research only. SFace LFW 99.40%.

Sources:
- Vercel function limits (Hobby: 2 GB / 1 vCPU, 300 s): https://vercel.com/docs/functions/limitations
- Vercel Python bundle 500 MB: https://vercel.com/changelog/python-vercel-functions-bundle-size-limit-increased-to-500mb
- Vercel Hobby usage (4 active CPU hours, 1M invocations): https://vercel.com/docs/plans/hobby
- Render free (0.1 CPU, 512 MB, sleep after 15 min, ~1 min wake): https://render.com/docs/free , https://render.com/articles/do-render-apps-sleep-or-have-cold-starts
- Hugging Face Spaces (free CPU Basic Docker/Gradio needs PRO): https://huggingface.co/docs/hub/spaces-overview , https://huggingface.co/pricing
- MediaPipe Face Landmarker (blendshapes, transform matrix): https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker , https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker/web_js
- SFace (Apache 2.0, LFW 0.9940): https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface
- YuNet (MIT): https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet
- MiniFASNet anti-spoof (Apache 2.0): https://github.com/minivision-ai/Silent-Face-Anti-Spoofing , ONNX: https://github.com/QingHeYang/Silent-Face-Anti-Spoofing-onnx
- InsightFace model license (non-commercial research only): https://github.com/deepinsight/insightface/blob/master/model_zoo/README.md

## D2. Where to store face embeddings and snapshots

**Choice: Supabase Postgres with pgvector (`vector(128)`) for embeddings; Supabase Storage (private buckets) for thumbnails and alert snapshots. Never in the Google Sheet.**

Reasons: one free service for DB, Auth, and files. pgvector gives 1:N search for duplicate and buddy checks. Our data is tiny (< 50 MB).

Pause risk: Supabase free projects pause after about a week of low activity. Fix: GitHub Actions calls `/internal/tick` every 15 minutes, which runs a real DB query. Supabase also emails a warning a week before pausing. A paused project can be restored with its data.

Consent and delete:
- Consent tick box with clear text (what we store, why, how to delete) before face capture. `consent_at` saved.
- Only embeddings + one 160 px thumbnail are stored for registration. Raw frames are dropped after processing.
- Alert snapshots: 160 px, deleted after 30 days. Demo faces deleted after 24 h.
- "Delete my face data" button for the employee; admin delete; owner delete company. All delete at once (cascade + Storage delete).

Sources:
- Supabase pricing (500 MB DB, 1 GB storage, 50k MAU, pause after 1 week, 2 projects): https://supabase.com/pricing
- Project pausing and how to avoid it: https://supabase.com/docs/guides/platform/free-project-pausing

## D3. Google Sheet linking: OAuth or service account?

**Choice: service account.** The owner shares their Sheet with the service account email (Editor). The API writes with that account.

Reasons:
- No Google OAuth consent screen, no app verification, no refresh tokens to store.
- Narrow access: the app can touch only Sheets shared with it, not the owner's whole Drive.
- One secret (service account JSON) in Vercel env vars.
- The Google Cloud project needs no billing account (Sheets API is free).

Quota: 300 writes/minute per project and 60 writes/minute per user. All writes come from one service account, so 60/minute is our cap. A 50-person 9:00 rush is about 5 writes/minute.
Handling:
- Database first, Sheet second.
- Sheet write in the request with a 2 s timeout. On error or 429 → `sheet_outbox` row.
- `/internal/tick` retries with backoff (1, 5, 15, 60 min) and batches rows per company (`values.batchUpdate` / one `append` with many rows).
- Dashboard shows "Sheet: 3 rows waiting" and the last error (e.g. "Sheet not shared").

Sources:
- Sheets API usage limits: https://developers.google.com/workspace/sheets/api/limits

## D4. Free LLM for the assistant

**Choice: Groq free plan, `openai/gpt-oss-120b`. Fallbacks: Groq `qwen/qwen3.8-27b`, then OpenRouter free models. OpenAI-compatible client so we can swap.**

| Provider | Card? | Free limits (Dec 2026) | Tool calling | Notes |
| --- | --- | --- | --- | --- |
| **Groq** | No | gpt-oss-120b: 30 RPM, 1,000 RPD, 8k TPM, 200k TPD | Yes | Fastest. Llama 3.3 70B left the free plan in Aug 2026. No public country block list; terms follow US export law. Kyaw is in Thailand, where Groq works. All LLM calls go from the Vercel server, so the employees' location does not matter. M0 still checks a real tool call. |
| OpenRouter | No | `:free` models: 20 RPM, 50 requests/day (1,000/day only after buying $10 credits) | Some models | Good fallback only; 50/day is small. |
| Cerebras | **Yes** (since mid-2026) | $5 trial, 30 days | Yes | Rejected: needs a card, not permanent. |
| GitHub Models | – | – | – | Rejected: retired 30 July 2026. |
| Mistral (Free mode) | No, needs phone number | Small, rate-limited | Yes | Possible plan C. Weak Burmese. Needs a phone check. |
| Google Gemini | – | – | – | Not chosen for the MVP. The brief said it is not offered in Myanmar, but Kyaw is in Thailand, so it can be a later fallback. |

Agent: LangGraph `create_react_agent` with 7 fixed read-only tools, max 4 rounds. Small and in Kyaw's usual stack. No free-form SQL. Numbers only from tool results. See ai-design.md B.

Risks: Burmese quality of open models is unproven. 8k tokens/minute allows ~1–2 questions/minute. We test both Groq models on the 10 eval questions and keep the better one.

Sources:
- Groq rate limits: https://console.groq.com/docs/rate-limits
- Groq models: https://console.groq.com/docs/models
- Groq free plan after Llama removal (Dec 2026): https://aiforgeguide.com/groq-api-free-tier/ , https://meetblogging.tech/blog/groq-free-plan-after-llama/
- Groq services agreement (export control terms): https://console.groq.com/docs/legal/services-agreement/
- OpenRouter limits: https://openrouter.ai/docs/api_reference/limits , https://openrouter.ai/pricing
- Cerebras (card needed, no permanent free tier): https://inference-docs.cerebras.ai/support/rate-limits
- GitHub Models retired: https://docs.github.com/en/github-models
- Mistral free mode: https://help.mistral.ai/en/articles/698531-why-am-i-hitting-api-rate-limits-and-how-do-i-increase-them

## D5. Project name

| Name | Why |
| --- | --- |
| **K-Era FaceLog AI** (chosen by Kyaw) | Short, says what it does: face check-in, logged to a Sheet. Repo: `kyawtunAI/K-Era-FaceLog`. |
| ShweCheck | "Shwe" = gold in Burmese. Local flavor, easy to say. |
| AttendAI | Clear for recruiters: attendance + AI. Very common name, harder to stand out. |

## D6. Auth

**Choice: Supabase Auth with Google sign-in and email + password (email confirmation off). Anonymous sign-in for the demo.**
Reason: free (50k MAU), already in Supabase, JWT is easy to check in FastAPI. The built-in mailer only sends to project team members and about 2 emails/hour, so no email flows in the MVP. Admin approval is the real gate for employees.
Sources: https://supabase.com/docs/guides/auth/auth-smtp , https://supabase.com/docs/guides/auth/rate-limits

## D7. Rotating QR

**Choice: server-signed HMAC-SHA256 token, 30 s life, kiosk fetches a new one every 30 s with a kiosk key.** Token holds company, kiosk, issue time, nonce. One use per employee (unique `employee_id + nonce`). The signing secret never goes to the browser. Details in architecture.md §8.

## D8. Time zone and late rule

**Choice: store UTC (`timestamptz`); compute `work_date` and late in the company time zone (default `Asia/Yangon`, UTC+6:30).** Late = check-in after `work_start + grace_minutes` on a work day. Owner can change time zone, work start, grace, work end, and work days. No shifts or holidays in the MVP.

## D9. API host: Vercel instead of Render

Kyaw usually uses Render. Strong reason to change here: Render free sleeps after 15 minutes and takes about a minute to wake, with 0.1 CPU. That breaks the 5 s check-in goal. Vercel Python functions start in seconds with 1 vCPU. Render stays as a plan B if Vercel CPU hours run out (with a cron keep-warm ping, which still has 0.1 CPU).

## D10. Cron

**Choice: GitHub Actions scheduled workflow every 15 minutes (tick) and daily (cleanup).** Vercel Hobby cron runs only once a day. GitHub Actions is free for public repos. Note: GitHub may delay schedules and turns them off after 60 days with no repo activity.

## D11. Reports and charts

Report: `.xlsx` made on the API with `openpyxl`. Charts: Recharts in Next.js. i18n: `next-intl` with `my` and `en` files; Noto Sans Myanmar font.
