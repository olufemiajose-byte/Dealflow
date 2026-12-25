"""Google Calendar: sales and executive meeting load plus show-rate tracking."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .common import bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

API = "https://www.googleapis.com/calendar/v3"


def fetch_google_calendar_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    headers = bearer(token)
    calendars = request_json("GET", f"{API}/users/me/calendarList", headers=headers)
    records: list[dict] = []
    now = datetime.now(timezone.utc)
    time_min = (now - timedelta(days=30)).isoformat()
    time_max = (now + timedelta(days=14)).isoformat()
    held = cancelled = declined = 0
    duration_hours = 0.0
    for cal in calendars.get("items") or []:
        cal_id = cal.get("id")
        records.append(record("calendar", cal_id, {
            "summary": cal.get("summary"),
            "primary": cal.get("primary"),
            "timezone": cal.get("timeZone"),
        }))
        page_token = None
        for _ in range(MAX_PAGES):
            params = {
                "timeMin": time_min,
                "timeMax": time_max,
                "singleEvents": True,
                "maxResults": 250,
                "orderBy": "startTime",
            }
            if page_token:
                params["pageToken"] = page_token
            body = request_json("GET", f"{API}/calendars/{cal_id}/events", headers=headers, params=params)
            for event in body.get("items") or []:
                status = str(event.get("status") or "")
                attendees = event.get("attendees") or []
                self_declined = any(a.get("self") and a.get("responseStatus") == "declined" for a in attendees)
                if status == "cancelled":
                    cancelled += 1
                elif self_declined:
                    declined += 1
                else:
                    held += 1
                start = ((event.get("start") or {}).get("dateTime") or (event.get("start") or {}).get("date"))
                end = ((event.get("end") or {}).get("dateTime") or (event.get("end") or {}).get("date"))
                hours = 0.0
                try:
                    if start and end and "T" in str(start) and "T" in str(end):
                        hours = (datetime.fromisoformat(end.replace("Z", "+00:00")) - datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds() / 3600.0
                except ValueError:
                    hours = 0.0
                duration_hours += max(hours, 0)
                records.append(record("meeting", event.get("id"), {
                    "calendar_id": cal_id,
                    "summary": event.get("summary"),
                    "status": status,
                    "start": start,
                    "end": end,
                    "hours": round(hours, 2),
                    "attendee_count": len(attendees),
                    "declined": self_declined,
                    "organizer": ((event.get("organizer") or {}).get("email")),
                }))
            page_token = body.get("nextPageToken")
            if not page_token:
                break
    total = held + cancelled + declined
    records.append(record("meeting_metrics", "google_calendar:load", {
        "held": held,
        "cancelled": cancelled,
        "declined": declined,
        "show_rate": round(held / total, 4) if total else 0.0,
        "meeting_hours": round(duration_hours, 2),
        "window_days": 44,
    }))
    return records, next_cursor("google_calendar", cursor, held=held)
