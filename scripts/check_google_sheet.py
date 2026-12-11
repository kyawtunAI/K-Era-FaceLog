#!/usr/bin/env python3
"""Append one row to a test Google Sheet. T0.7.

Needs GOOGLE_SA_JSON (raw JSON or a path to the file) and GOOGLE_TEST_SHEET_ID.
The Sheet must be shared with the service account as an editor.
No billing account. Does not print the service-account JSON.

    GOOGLE_SA_JSON=... GOOGLE_TEST_SHEET_ID=... python3 scripts/check_google_sheet.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path


def load_service_account(raw: str) -> dict:
    path = Path(raw)
    text = path.read_text(encoding="utf-8") if path.is_file() else raw
    data = json.loads(text)
    if not isinstance(data, dict) or "client_email" not in data:
        raise ValueError("GOOGLE_SA_JSON is not a service account file")
    return data


def main() -> int:
    raw = os.environ.get("GOOGLE_SA_JSON", "").strip()
    sheet_id = os.environ.get("GOOGLE_TEST_SHEET_ID", "").strip()
    if not raw or not sheet_id:
        print("RESULT: FAIL")
        print("http_status: none")
        print("reason: set GOOGLE_SA_JSON and GOOGLE_TEST_SHEET_ID")
        return 1
    try:
        info = load_service_account(raw)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print("RESULT: FAIL")
        print("http_status: none")
        print(f"reason: {exc}")
        return 1
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError:
        print("RESULT: FAIL")
        print("http_status: none")
        print("reason: pip install -r apps/api/requirements.txt")
        return 1

    creds = service_account.Credentials.from_service_account_info(
        info,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    service = build("sheets", "v4", credentials=creds, cache_discovery=False)
    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    try:
        result = (
            service.spreadsheets()
            .values()
            .append(
                spreadsheetId=sheet_id,
                range="Sheet1!A1",
                valueInputOption="USER_ENTERED",
                insertDataOption="INSERT_ROWS",
                body={"values": [[stamp, "K-Era FaceLog T0.7"]]},
            )
            .execute()
        )
    except Exception as exc:  # noqa: BLE001 — show the Sheets error, never the key
        status = getattr(getattr(exc, "resp", None), "status", None)
        print("RESULT: FAIL")
        print(f"http_status: {status if status is not None else 'none'}")
        print(f"reason: {exc}")
        return 1

    updates = result.get("updates") or {}
    print("RESULT: PASS")
    print("http_status: 200")
    print(f"updated_range: {updates.get('updatedRange', 'none')}")
    print(f"service_account: {info.get('client_email', 'none')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
