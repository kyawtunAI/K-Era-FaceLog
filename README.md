# K-Era FaceLog AI

Face check-in for a small company. The office screen shows a QR code. An employee scans it with their phone. The server checks that a real person is there, matches the face, and writes the attendance row to the company Google Sheet.

## Features

- A QR code on the office screen that changes every 30 seconds
- Check-in on the employee's own phone, with no app to install
- A live-person check (blink and head turn) before the face is matched
- A welcome screen with name, department, and time
- Dashboard, alerts, and a monthly report for admins
- Questions about attendance in English or Burmese

## Stack

- Next.js and Tailwind for the web app
- FastAPI for the API
- OpenCV on the server: YuNet, SFace, and MiniFASNet
- MediaPipe in the browser for the live-person check
- Supabase for the database, login, and files
- Google Sheets for the owner's copy of the records
- Groq for the attendance assistant

## Run locally

Copy `.env.example` to `.env` and fill in the values you have. Do not commit `.env`.

```bash
docker compose up --build
```

- Web: http://localhost:3000
- API health: http://localhost:8000/api/v1/health
