# Requirements: K-Era FaceLog AI (CV Employee Attendance System)

Version: draft 1, 12 Dec 2026. Portfolio project, non-commercial.

## 1. Goal

Show a modern, low-cost way for a small company to track attendance:
face check-in on the employee's own phone, rows written to the company Google Sheet, and an AI assistant over the data.

Hard limits:

- $0 to build and run. Free tiers only. No credit card anywhere.
- Web only. No native app.
- Keep it as simple as an MVP can be.

## 2. Users and roles

| Role | Who | Main power |
| --- | --- | --- |
| Owner | Person who creates the company | Everything. Links the Google Sheet. Makes admins. Changes work hours. |
| Admin | Office manager or HR | Approves employees. Sees the dashboard, alerts, reports. Uses the AI assistant. Runs the kiosk screen. |
| Employee | Staff | Registers once (form + face). Checks in and out each day. Can delete their own face data. |
| Demo viewer | Recruiter, portfolio visitor | Uses the public demo company. Cannot see real companies. |

One user belongs to one company in the MVP.

## 3. User stories

### Owner

- O1. As an owner, I sign up with Google (or email + password) and create my company, so I can start.
- O2. As an owner, I set the company time zone, work start time, grace minutes, and work end time, so late flags are right.
- O3. As an owner, I paste my Google Sheet link and share the Sheet with the app's service account email, so records go to my Sheet.
- O4. As an owner, I see "Sheet linked: OK" or a clear error, so I know it works.
- O5. As an owner, I make an employee an admin, or remove admin rights.
- O6. As an owner, I get a join link to send to my staff.
- O7. As an owner, I can do everything an admin can do.
- O8. As an owner, I can delete the whole company and all its data.

### Admin

- A1. As an admin, I see a list of pending employees with their form data and a small face photo, and I approve or reject each one.
- A2. As an admin, I open the kiosk page on the office screen (TV, tablet, laptop), so it shows the rotating QR code.
- A3. As an admin, I see who is in now, who has left, and who has not arrived today.
- A4. As an admin, I see charts: late count per day, attendance rate per day, and stats per department.
- A5. As an admin, I see in-app alerts: late arrival, unknown face (with snapshot), failed liveness. I can mark them as read.
- A6. As an admin, I download a monthly report (Excel file).
- A7. As an admin, I ask the AI assistant questions in English or Burmese and get answers based on real data.
- A8. As an admin, I can delete an employee. This also deletes their face data.

### Employee

- E1. As an employee, I open the join link, sign in, and fill a form: name, department, position, phone.
- E2. As an employee, I read a short consent note about my face data and tick "I agree" before face registration.
- E3. As an employee, I register my face with my phone camera. I follow simple steps (look straight, blink, turn head).
- E4. As an employee, I see "Waiting for approval" until an admin approves me.
- E5. As an employee, I scan the office QR code, do a quick blink/head turn, and see "Welcome, Ko Aung, Engineering, 8:52 AM".
- E6. As an employee, my second scan of the day records my leaving time ("Goodbye, Ko Aung, 5:31 PM").
- E7. As an employee, I see my own attendance for this month.
- E8. As an employee, I delete my face data at any time. Then I cannot check in until I register again.
- E9. As an employee, I use the app in Burmese or English.

### Demo viewer

- D1. As a viewer, I open the demo and click "Try as Admin" without signing up. I see a demo company with fake staff and a month of data.
- D2. As a viewer, I ask the AI assistant demo questions.
- D3. As a viewer, I try a real check-in: I open the demo kiosk on my laptop, register my face as a demo employee (auto-approved), and scan with my phone.
- D4. As a viewer, I know my demo face data is deleted within 24 hours.
- D5. As a viewer, I can open the demo Google Sheet (view only) to see rows appear.

## 4. Functional needs

### F1. Sign-in and roles

- F1.1 Sign in with Google, or email + password, through Supabase Auth.
- F1.2 Email confirmation is off in the MVP (the free built-in mailer only sends to team members). Admin approval is the real gate.
- F1.3 Roles: owner, admin, employee, demo_admin. Role checks happen on the API, never only in the UI.
- F1.4 The demo uses Supabase anonymous sign-in, tied to the demo company only.

### F2. Company and Google Sheet

- F2.1 Owner creates a company: name, time zone (default Asia/Yangon), work start (default 09:00), grace minutes (default 10), work end (default 17:00), work days (default Mon to Fri).
- F2.2 Owner pastes a Sheet URL. The app shows the service account email to share with (Editor).
- F2.3 The app tests access, then creates two tabs if missing: "Employees" and "Attendance", with header rows.
- F2.4 The database is the source of truth. The Sheet is a copy. If a Sheet write fails, it goes to a retry queue.

### F3. Employee registration

- F3.1 Form: full name, department (pick from list), position, phone. Burmese or English text.
- F3.2 Consent tick box (text in both languages) is required. The time of consent is saved.
- F3.3 Face registration: live camera, liveness steps, 5 frames sent to the server.
- F3.4 The server checks: one face, good size and light, anti-spoof pass, same person in all frames.
- F3.5 The server checks for duplicates: if the face matches another employee in the same company, the admin sees a warning.
- F3.6 The server saves only face embeddings (numbers) plus one small face thumbnail for the approval screen. Raw frames are not saved.
- F3.7 Status: pending, approved, rejected. Check-in works only when approved.
- F3.8 On approval, a row is added to the "Employees" tab.

### F4. Check-in and check-out

- F4.1 Kiosk page shows a QR code. A new code every 30 seconds. The kiosk needs a kiosk key made by an admin.
- F4.2 The QR is a link with a signed token (HMAC-SHA256). It holds company id, kiosk id, issue time, and a random nonce.
- F4.3 The server rejects a token older than 30 seconds or with a bad signature.
- F4.4 The employee must be signed in on their phone (the session stays for weeks).
- F4.5 A valid scan starts a check-in session. The session lasts 60 seconds, can be used once, and has a random liveness challenge (for example "turn left, then blink").
- F4.6 The browser runs liveness with MediaPipe and captures 3 frames. The server makes the final decision (anti-spoof, head-turn check, face match).
- F4.7 First success of the day = check-in. A later success (at least 5 minutes after) = check-out. The last check-out wins.
- F4.8 Late = check-in time after work start + grace minutes, in the company time zone.
- F4.9 The result screen shows name, department, local time, and on-time/late.
- F4.10 The Sheet "Attendance" tab gets one row per employee per day: date, employee id, name, department, arrival, leaving, status, late minutes. Check-out updates the same row.
- F4.11 Failed face match → "unknown face" alert with a small snapshot. Failed liveness or anti-spoof → "failed liveness" alert with a snapshot. Late → "late" alert.

### F5. Dashboard

- F5.1 Today: in now, left, not arrived, late count.
- F5.2 Charts for a date range: attendance rate per day, late count per day.
- F5.3 Department table: headcount, attendance rate, late count, late minutes.
- F5.4 Alerts list with filters, snapshot viewer, mark as read.
- F5.5 Auto refresh every 30 seconds (polling; no websockets in MVP).

### F6. AI attendance assistant

- F6.1 Chat box for owner, admin, and demo_admin.
- F6.2 English or Burmese questions. The answer uses the same language as the question.
- F6.3 The agent can only call fixed, read-only tools. No free-form SQL.
- F6.4 Every number in the answer comes from a tool result. The UI shows which tools were used.
- F6.5 Limits: 30 questions per company per day; 10 per demo visitor per day.

### F7. Monthly report

- F7.1 Pick a month, click "Download". The API returns an .xlsx file.
- F7.2 Sheet 1: one row per employee (days present, days absent, late count, late minutes, average arrival). Sheet 2: daily rows.

### F8. Languages

- F8.1 All UI text in Burmese (Unicode) and English. A toggle in the header. The choice is saved.
- F8.2 Burmese font: Noto Sans Myanmar.
- F8.3 If Burmese input is in Zawgyi (old font encoding), the app asks the user to use a Unicode keyboard.

### F9. Demo mode

- F9.1 A seeded demo company "Golden Lotus Trading" with 12 fake employees in 4 departments and data for November 2026 plus the last 14 days.
- F9.2 Fake employees have no face data. They use initials as avatars.
- F9.3 Demo viewers can register their own face as a demo employee (auto-approved). Demo faces and snapshots are deleted after 24 hours.
- F9.4 A demo Google Sheet, public view-only link.
- F9.5 Demo viewers cannot change company settings or delete data.

### F10. Privacy and delete

- F10.1 Employee can delete their face data. Admin can delete an employee. Owner can delete the company.
- F10.2 Delete removes embeddings, thumbnail, and snapshots right away. Attendance rows stay (they are work records), but can be removed with the employee.
- F10.3 Alert snapshots are deleted after 30 days.
- F10.4 Face data is never written to the Google Sheet.

## 5. Non-functional needs

### Speed

- N1. Check-in system time ≤ 5 seconds at p90. This is from the QR scan to the Sheet row, not counting the time the person spends on blink/head turn.
- N2. Server face step (3 frames) ≤ 1.5 seconds on a warm function.
- N3. Dashboard loads in ≤ 2 seconds.
- N4. AI assistant answers in ≤ 10 seconds.

### Cost

- N5. $0 per month. Free tiers only. No card on any account.
- N6. Stay inside: Vercel Hobby (4 active CPU hours/month, 1M function calls), Supabase free (500 MB DB, 1 GB files), Groq free (1,000 requests/day per model), Google Sheets API (60 writes/minute per user).

### Security and privacy

- N7. All traffic on HTTPS.
- N8. Every API call checks the Supabase JWT and the user's role and company. Supabase Row Level Security is on for all tables as a second guard.
- N9. QR tokens signed with HMAC-SHA256, expire in 30 seconds, used once per employee per day.
- N10. The server never trusts client liveness or client embeddings. It checks the frames itself.
- N11. Secrets (service account JSON, HMAC key, Groq key, Supabase service key) are only in Vercel env vars and GitHub secrets.
- N12. The AI agent uses a read-only path. The company id comes from the session, not from the model.
- N13. Consent is recorded. Delete works right away.
- N14. Rate limits: check-in start 10 per minute per user; assistant limits in F6.5.

### Scale (MVP)

- N15. Up to 3 real companies, 50 employees each, 1 kiosk each. Plus the demo.
- N16. About 3,000 check-in events per month in total.

### Quality

- N17. Face match accuracy ≥ 95% on our own phone test set. LFW result also shown in the README.
- N18. Liveness blocks ≥ 95% of printed photo and screen replay attacks in our spoof test set.
- N19. The AI assistant answers 10 of 10 eval questions correctly.

### Support

- N20. Modern phone browsers: Chrome on Android 10+, Safari on iOS 16+.
- N21. Works on a cheap Android phone (2 GB RAM) with a slower fallback (see ai-design.md).

## 6. Out of scope

Telegram, Viber, email, or any outside alerts. GPS and Wi-Fi checks. Payroll. Leave. Many branches. Billing. Native apps. Shift work. Face mask support.

## 7. Success checks

- Scan to Sheet row under 5 seconds (p90), measured and shown in README.
- Face match accuracy on our test set ≥ 95%, shown in README.
- Printed photo and screen replay blocked (spoof test results in README).
- QR older than 30 seconds rejected (automated test).
- Assistant passes 10 sample questions.
- Live demo, README, and a 1 to 2 minute demo video.
- $0 per month.
