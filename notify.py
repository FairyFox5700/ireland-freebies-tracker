#!/usr/bin/env python
"""Send Telegram alerts when new Ireland freebie listings appear."""
from __future__ import annotations

import argparse
import html
import json
import os
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

DASHBOARD_URL = "https://fairyfox5700.github.io/ireland-freebies-tracker/"


def load_payload(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def new_offers(previous: dict, current: dict) -> list[dict]:
    previous_ids = {offer.get("id") for offer in previous.get("offers", [])}
    return [offer for offer in current.get("offers", []) if offer.get("id") not in previous_ids]


def _closing_text(value: str | None) -> str:
    if not value:
        return "No listed closing date"
    try:
        return f"Closes {date.fromisoformat(value).strftime('%-d %b %Y')}"
    except ValueError:
        return f"Closes {value}"


def build_message(offers: list[dict]) -> str:
    count = len(offers)
    heading = "🍀 <b>New Ireland freebie</b>" if count == 1 else f"🍀 <b>{count} new Ireland freebies</b>"
    lines = [heading, ""]
    for offer in offers[:10]:
        title = html.escape(offer.get("title") or "Untitled offer")
        url = html.escape(offer.get("officialUrl") or offer.get("listingUrl") or DASHBOARD_URL, quote=True)
        kind = "Free item" if offer.get("type") == "free-item" else "Prize draw"
        lines.append(f'• <a href="{url}">{title}</a>')
        lines.append(f"  {kind} · {_closing_text(offer.get('expires'))}")
    if count > 10:
        lines.extend(["", f"…and {count - 10} more on the dashboard."])
    lines.extend(["", f'<a href="{DASHBOARD_URL}">Open Free Finds Ireland</a>'])
    return "\n".join(lines)


def send_telegram(token: str, chat_id: str, message: str) -> dict:
    endpoint = f"https://api.telegram.org/bot{token}/sendMessage"
    body = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
    }).encode()
    request = urllib.request.Request(endpoint, data=body, method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if not result.get("ok"):
        raise RuntimeError(f"Telegram rejected the message: {result}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", required=True, help="Previous data.json snapshot")
    parser.add_argument("--after", required=True, help="Current data.json snapshot")
    args = parser.parse_args()

    added = new_offers(load_payload(args.before), load_payload(args.after))
    if not added:
        print("No new offers; Telegram notification skipped")
        return 0

    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise SystemExit("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are required")

    result = send_telegram(token, chat_id, build_message(added))
    print(f"Telegram notification sent for {len(added)} new offer(s); message_id={result['result']['message_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
