"""Microsoft 365 / Outlook Graph: mail and calendar response latency."""
from __future__ import annotations

from datetime import datetime, timezone

from .common import bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

GRAPH = "https://graph.microsoft.com/v1.0"


def _pages(token: str, url: str, params: dict | None = None) -> list[dict]:
    rows: list[dict] = []
    next_url = url
    query = params
    for _ in range(MAX_PAGES):
        body = request_json("GET", next_url, headers=bearer(token), params=query)
        rows.extend(body.get("value") or [])
        nxt = body.get("@odata.nextLink")
        if not nxt:
            break
        next_url = nxt
        query = None
    return rows


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def fetch_outlook_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    records: list[dict] = []
    messages = _pages(token, f"{GRAPH}/me/messages", {
        "$top": 50,
        "$select": "id,subject,from,toRecipients,receivedDateTime,sentDateTime,conversationId,isDraft,isRead",
        "$orderby": "receivedDateTime desc",
    })
    by_thread: dict[str, list[dict]] = {}
    for msg in messages:
        sender = ((msg.get("from") or {}).get("emailAddress") or {})
        payload = {
            "thread_id": msg.get("conversationId"),
            "subject": msg.get("subject"),
            "from": sender.get("address"),
            "received": msg.get("receivedDateTime"),
            "sent": msg.get("sentDateTime"),
            "is_draft": msg.get("isDraft"),
            "is_read": msg.get("isRead"),
        }
        records.append(record("email", msg.get("id"), payload))
        by_thread.setdefault(str(msg.get("conversationId") or msg.get("id")), []).append(payload)
    unanswered = 0
    response_hours: list[float] = []
    me = request_json("GET", f"{GRAPH}/me", headers=bearer(token), params={"$select": "mail,userPrincipalName"})
    my_email = str(me.get("mail") or me.get("userPrincipalName") or "").lower()
    for thread_id, items in by_thread.items():
        ordered = sorted(items, key=lambda m: m.get("received") or m.get("sent") or "")
        last = ordered[-1]
        inbound_last = (last.get("from") or "").lower() != my_email
        if inbound_last:
            unanswered += 1
        first_in = next((m for m in ordered if (m.get("from") or "").lower() != my_email), None)
        first_out = next((m for m in ordered if (m.get("from") or "").lower() == my_email), None)
        if first_in and first_out:
            start = _parse(first_in.get("received") or first_in.get("sent"))
            end = _parse(first_out.get("sent") or first_out.get("received"))
            if start and end and end >= start:
                response_hours.append((end - start).total_seconds() / 3600.0)
        records.append(record("thread", thread_id, {
            "threadId": thread_id,
            "subject": ordered[0].get("subject") if ordered else None,
            "message_count": len(ordered),
            "unanswered": inbound_last,
        }))
    events = _pages(token, f"{GRAPH}/me/events", {
        "$top": 50,
        "$select": "id,subject,start,end,organizer,attendees,isCancelled,responseStatus,showAs",
    })
    no_shows = 0
    for event in events:
        attendees = event.get("attendees") or []
        declined = [a for a in attendees if ((a.get("status") or {}).get("response") or "").lower() == "declined"]
        if event.get("isCancelled"):
            no_shows += 1
        records.append(record("calendar_event", event.get("id"), {
            "subject": event.get("subject"),
            "start": ((event.get("start") or {}).get("dateTime")),
            "end": ((event.get("end") or {}).get("dateTime")),
            "cancelled": event.get("isCancelled"),
            "response": ((event.get("responseStatus") or {}).get("response")),
            "attendee_count": len(attendees),
            "declined_count": len(declined),
        }))
    avg = round(sum(response_hours) / len(response_hours), 2) if response_hours else None
    records.append(record("email_metrics", "outlook:response_metrics", {
        "thread_count": len(by_thread),
        "unanswered_threads": unanswered,
        "avg_response_hours": avg,
        "calendar_events": len(events),
        "cancelled_events": no_shows,
        "computed_at": datetime.now(timezone.utc).isoformat(),
    }))
    return records, next_cursor("outlook", cursor, threads=len(by_thread))
