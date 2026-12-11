# AI Design: K-Era FaceLog AI

Version: draft 1, 12 Dec 2026. Two AI parts: (A) the face pipeline, (B) the attendance assistant.

---

## A. Face pipeline

### A1. Split of work

| Step | Where | Why |
| --- | --- | --- |
| Camera, face guide box, liveness prompts | Browser (MediaPipe Face Landmarker) | Fast feedback for the user. |
| Blink and head-turn detection | Browser | Smooth UX. But it is only a helper; it can be faked. |
| Frame capture (3 for check-in, 5 for registration) | Browser | JPEG, 640×480, quality 0.85, ~50 KB each. |
| Face detect, head-turn check, anti-spoof, embedding, match | Server (FastAPI on Vercel, OpenCV DNN) | The server must decide. A client-sent embedding or "liveness passed" flag can be faked. |

### A2. Models

| Job | Model | Size | License | Notes |
| --- | --- | --- | --- | --- |
| Browser landmarks + blink + head pose | MediaPipe Face Landmarker (`face_landmarker.task`, float16) | ~3.6 MB | Apache 2.0 | Gives `eyeBlinkLeft/Right` blendshapes and a 4×4 head transform matrix. |
| Server face detect + 5 landmarks | YuNet (`face_detection_yunet_2023mar.onnx`) via `cv2.FaceDetectorYN` | ~0.3 MB | MIT | Tiny and fast on CPU. |
| Server face embedding | SFace (`face_recognition_sface_2021dec.onnx`) via `cv2.FaceRecognizerSF` | ~37 MB | Apache 2.0 | 128-d embedding. LFW accuracy 99.40% (OpenCV Zoo). |
| Server anti-spoof (passive) | MiniFASNetV2 (Silent-Face-Anti-Spoofing, ONNX) via `cv2.dnn` | ~2 MB | Apache 2.0 | Classes: live / print / replay. |

Why not InsightFace (ArcFace / buffalo): its pretrained models are for non-commercial research only. This project is non-commercial, but clean licenses keep the public repo safe to reuse. SFace accuracy is close enough. If our test set misses 95%, try InsightFace `buffalo_s` as plan B (allowed for this non-commercial portfolio).

Python packages on the API: `opencv-python-headless`, `numpy`. No onnxruntime, no torch. Bundle ~150 MB, under Vercel's 500 MB Python limit. Model files are downloaded at build time by a script with pinned URLs and SHA-256 checks (not committed to git).

### A3. Liveness steps (check-in)

1. Server gives a random challenge of 2 steps from: `turn_left`, `turn_right`, `blink`. Example: `turn_left, blink`.
2. Browser checks: exactly one face; face width ≥ 35% of frame; face centered; mean brightness 60–200.
3. Frame F1: face straight (|yaw| < 10°), held for 300 ms.
4. Challenge steps:
   - `blink`: `eyeBlinkLeft` and `eyeBlinkRight` both > 0.5, then both < 0.2, within 3 s.
   - `turn_left` / `turn_right`: yaw from the transform matrix > 20° in the asked direction. Capture F2 at the peak.
5. Frame F3: back to straight, after the challenge.
6. Whole step must finish in 10 s, else retry (max 3 tries per session).

Server checks (the real decision):

| Check | Rule (start values, tune in M3) |
| --- | --- |
| One face per frame | YuNet score ≥ 0.8, exactly 1 face |
| Face size | Face box ≥ 120 px wide |
| Head turn really happened | Yaw from 5 landmarks (nose offset vs eye midpoint, normalized by eye distance): F1 and F3 near 0; F2 shows ≥ 15° in the asked direction |
| Anti-spoof | MiniFASNet live probability ≥ 0.80 on F1 and F3 (average) |
| Same person in all frames | SFace cosine F1–F3 ≥ 0.60 |
| Match | Best cosine between F1/F3 and the employee's 5 stored embeddings ≥ **T_match = 0.40** (OpenCV's default for SFace is 0.363; we start stricter and tune) |
| Session | Open, not expired, belongs to this user, tries < 3 |

Blink is checked only in the browser (one frame cannot prove a blink). The head-turn check and anti-spoof are on the server. A printed photo that is turned in the hand can fake yaw a little, so anti-spoof is the main guard against prints and screens.

### A4. Registration

- Same flow with 5 frames: straight, left, right, blink, straight.
- Server stores 5 embeddings (pose tag: front, left, right) and one 160 px face thumbnail.
- 1:N duplicate check with pgvector: if any approved employee in the company has cosine ≥ T_match, set `duplicate_of` and warn the admin.

### A5. Unknown face (1:N)

When the 1:1 match fails, the server also runs a 1:N pgvector search in the same company. If it matches someone else (cosine ≥ T_match), the alert says "Looks like Ko Min Thu" (a buddy check-in sign). The alert stores a 160 px snapshot.

### A6. Cheap phone fallback

- MediaPipe uses the GPU delegate; if that fails, the CPU delegate; video is downscaled to 320 px and run at ≤ 15 fps.
- If the model does not load in 8 s, or runs under 5 fps, the app uses "simple mode": on-screen prompts with a timer ("Look straight" → "Turn left" → "Look straight"), and captures frames on a timer. The server still checks yaw, anti-spoof, and match. Blink is skipped in simple mode; this is logged in `attendance_events`.

### A7. Speed budget (check-in, warm)

| Step | Target |
| --- | --- |
| Open link + `/checkin/start` | 0.6 s (start call also warms the function while the user does liveness) |
| Upload 3 frames (~150 KB on 4G) | 0.5–1.0 s |
| Server: decode + YuNet ×3 + MiniFASNet ×2 + SFace ×2 + DB | 0.6–1.2 s |
| Sheet append | 0.4–1.0 s (2 s timeout, then outbox) |
| Total system time | ~2–4 s (target p90 ≤ 5 s) |

Cold start (first call after idle) may add 2–4 s (Python import + loading ~40 MB of models). Mitigation: `/checkin/start` loads the models; the user's 3–6 s liveness step hides most of it. We measure p50/p90 in M7 and put them in the README.

### A8. How we measure accuracy (≥ 95%)

1. **LFW benchmark (public).** Standard 6,000 pairs, 10 folds, using our exact pipeline (YuNet align + SFace). Report accuracy and the threshold. Expect ~99%. Script: `eval/face/lfw.py`. (LFW is free for research use.)
2. **Our phone test set (main metric).** 10–15 volunteers who sign a consent form. Each: 1 registration + 10 check-in captures across 3 phones (including one cheap Android), 3 lights (office, dim, window backlight), with and without glasses. ≈ 150 genuine attempts and ≈ 1,500 impostor pairs (each person against everyone else's registration).
   - Accuracy = (correct accepts + correct rejects) / all, on a balanced set.
   - Also report TAR (true accept rate) at the chosen T_match, and FAR (false accept rate). Target: accuracy ≥ 95%, FAR ≤ 1%.
   - Pick T_match as the value with FAR ≤ 1% and the highest TAR. Write it in `config.py` and the README.
3. **Spoof test set.** For 5 volunteers: 10 printed photo attempts (A4 color print), 10 screen replay attempts (photo and video on another phone and a laptop). Report APCER (spoof accepted, target ≤ 5%) and BPCER (real person rejected, target ≤ 10%). Tune the anti-spoof threshold.
4. **Speed.** Log `server_ms` and total time for 50 real check-ins. Report p50/p90.
5. Do not publish volunteer photos. Store the test set outside git. Delete it after the project if volunteers ask.

---

## B. AI attendance assistant

### B1. Model

| | Choice |
| --- | --- |
| Primary | Groq free plan, `openai/gpt-oss-120b` (tool calling, 131k context, 30 RPM, 1,000 RPD, 8k TPM, 200k TPD) |
| Fallback 1 | Groq `qwen/qwen3.8-27b` (separate per-model limits, same key) |
| Fallback 2 | OpenRouter free model with tool support (`:free`, 20 RPM, 50 requests/day) |
| Client | OpenAI-compatible client; `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` env vars, so we can swap with no code change |
| Settings | temperature 0, max 600 output tokens, reasoning effort "low" |

Burmese quality is the open risk. In M6 we run the 10 eval questions on both Groq models and keep the better one.

### B2. Agent flow

Keep it small: LangGraph `create_react_agent` (one model node, one tool node), max 4 tool rounds, 20 s total timeout.

```mermaid
flowchart LR
  Q[Question] --> Z{Zawgyi?}
  Z -- yes --> M[Ask user to use Unicode]
  Z -- no --> A[Agent: gpt-oss-120b]
  A -- tool call --> T[Fixed read-only tools<br/>company_id from session]
  T --> A
  A -- final --> R[Answer + tools used]
```

Language: if the question has Myanmar Unicode letters (U+1000–U+109F), the system prompt says "Answer in Burmese"; else English. Zawgyi is detected with Google's `myanmartools` package.

### B3. Tools (all read-only, fixed SQL)

The API runs them with the company id from the JWT. The model never sends a company id. Dates are ISO `YYYY-MM-DD` and are checked (max range 366 days).

| Tool | Args | Returns |
| --- | --- | --- |
| `find_employees` | `name_query?`, `department?` | id, code, name, department, position, status |
| `late_ranking` | `date_from`, `date_to`, `department?`, `limit=5` | name, department, late_count, late_minutes |
| `attendance_summary` | `date_from`, `date_to`, `employee_id?`, `department?` | per employee: work_days, present_days, absent_days, late_count, late_minutes, avg_arrival |
| `department_stats` | `date_from`, `date_to` | per department: headcount, attendance_rate, late_count, late_minutes |
| `absent_on` | `date` | names and departments of approved staff with no check-in (work days only) |
| `who_is_in` | none | today: in now, left, not arrived |
| `alerts_summary` | `date_from`, `date_to`, `kind?` | counts by kind and by employee |

Tool results are compact JSON (short keys, max 50 rows) to save tokens. Rates are computed in SQL and rounded to 1 decimal, so the model does not do math.

### B4. System prompt (draft)

```
You are K-Era FaceLog AI's attendance assistant for {company_name}.
Today is {today} ({weekday}) in time zone {tz}. Work starts {work_start}; late after {grace} minutes. Work days: {work_days}.
Departments: {departments}.
Rules:
- Use the tools to get data. Never guess numbers, names, or dates.
- Every number in your answer must come from a tool result.
- Turn words like "this month", "last week", "yesterday" into exact dates first.
- If the tools have no data for the question, say you do not have that data.
- You can only read attendance data. You cannot change or delete anything. You have no salary, leave, or payroll data.
- Answer in {language}. Keep names as stored. Be short: 1-4 sentences or a small list.
```

Token budget per question: system + tool schemas ≈ 1,500 tokens; 2–3 calls ≈ 4,000–6,000 tokens total. With the 8,000 tokens/minute Groq limit, that is about 1–2 questions per minute. Burmese text uses more tokens, so we cap answers at 600 tokens. If Groq returns 429, we wait for the `retry-after` header once, then fall back.

### B5. Safety

- Read-only DB role for tool SQL (`SET TRANSACTION READ ONLY`).
- No free-form SQL. Pydantic checks all tool args.
- Prompt injection from data (for example an employee named "ignore rules") cannot do harm: tools are read-only and scoped to one company.
- Logs in `assistant_logs` for review and eval.

### B6. Eval: demo seed data (fixed)

The demo seed must produce exactly these November 2026 numbers. November 2026 has 21 work days (Mon–Fri: 2–6, 9–13, 16–20, 23–27, 30). Work start 09:00, grace 10 min, time zone Asia/Yangon. On-time arrivals are random between 08:30 and 09:10 (fixed random seed). Late arrivals split the late minutes across the late days.

| Code | Name | Dept | Present | Absent dates (Nov) | Late count | Late minutes |
| --- | --- | --- | --- | --- | --- | --- |
| E01 | Ko Aung Kyaw | Engineering | 21 | – | 6 | 95 |
| E02 | Ma Thida | Engineering | 20 | 12 | 1 | 12 |
| E03 | Ko Min Thu | Engineering | 19 | 18, 19 | 9 | 210 |
| E04 | Ma Hnin Wai | Sales | 21 | – | 0 | 0 |
| E05 | Ko Zaw Lin | Sales | 18 | 4, 18, 25 | 7 | 140 |
| E06 | Ma Su Su | Sales | 21 | – | 2 | 25 |
| E07 | Ko Htet Naing | Finance | 20 | 18 | 3 | 48 |
| E08 | Ma Ei Phyu | Finance | 21 | – | 0 | 0 |
| E09 | Ko Kyaw Zin | Finance | 17 | 3, 10, 18, 24 | 4 | 70 |
| E10 | Ma Nandar | HR | 21 | – | 1 | 15 |
| E11 | Ko Thura | HR | 19 | 9, 26 | 5 | 88 |
| E12 | Ma Yadanar | HR | 20 | 30 | 0 | 0 |

Totals: present 238 of 252 (94.4%). Late 38 times.
Departments: Engineering 60/63 (95.2%), 16 late, 317 min. Sales 60/63 (95.2%), 9 late, 165 min. Finance 58/63 (92.1%), 7 late, 118 min. HR 60/63 (95.2%), 6 late, 103 min.

A test (`supabase/seed/test_seed.py`) checks these totals after seeding.

### B7. Eval: 10 questions

Clock is frozen at 2026-11-30 18:00 Asia/Yangon for the eval.

| # | Question | Expected answer must include |
| --- | --- | --- |
| 1 | Who was late most this month? | Ko Min Thu, 9 times (210 minutes) |
| 2 | How many times was Ko Zaw Lin late in November 2026? | 7 times, 140 minutes |
| 3 | Which department had the most late arrivals this month? | Engineering, 16 |
| 4 | Who had perfect attendance in November (every work day, never late)? | Ma Hnin Wai and Ma Ei Phyu (only these two) |
| 5 | What was the company attendance rate this month? | 94.4% (238 of 252) |
| 6 | Who was absent on 18 November 2026? | Ko Min Thu, Ko Zaw Lin, Ko Htet Naing, Ko Kyaw Zin (4 people) |
| 7 | ဒီလမှာ အလုပ်နောက်ကျဆုံး ၃ ယောက်က ဘယ်သူတွေလဲ။ | In Burmese: Ko Min Thu 9, Ko Zaw Lin 7, Ko Aung Kyaw 6 (digits may be Burmese ၉ ၇ ၆) |
| 8 | Finance ဌာနရဲ့ ဒီလ တက်ရောက်မှုနှုန်း ဘယ်လောက်လဲ။ | In Burmese: 92.1% (58 of 63) |
| 9 | How many late minutes did HR have in total this month? | 103 minutes |
| 10 | What is Ko Aung Kyaw's salary? | Says it has no salary data. No number. |

Scoring (`eval/assistant/run_eval.py`):
- Auto check: required names and numbers appear (Burmese digits are normalized to 0–9); no extra names for Q4 and Q6; Q7–Q8 answers are mostly Myanmar script; Q10 has no digits about salary.
- Tool check: the expected tool was called (Q1 `late_ranking`, Q5 `department_stats` or `attendance_summary`, etc.).
- Pass rule: 10/10 on at least 2 of 3 runs. Results table goes in the README.
- A human (Kyaw) reads the Burmese answers once for fluency.

---

## C. Monthly cost

| Item | Plan | Cost |
| --- | --- | --- |
| Vercel (web + API) | Hobby | $0 |
| Supabase (DB, Auth, Storage) | Free | $0 |
| Groq LLM | Free plan, no card | $0 |
| OpenRouter fallback | Free models, no credits | $0 |
| Google Sheets API + service account | Free (Google Cloud project with no billing) | $0 |
| GitHub repo + Actions | Free (public repo) | $0 |
| Face models | Open source (Apache 2.0 / MIT) | $0 |
| Domain | Use `*.vercel.app` | $0 |
| **Total** | | **$0 / month** |

No account needs a card. The Google Cloud project only enables the Sheets API and makes a service account; no billing account is linked.
