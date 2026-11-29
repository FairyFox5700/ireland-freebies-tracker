#!/usr/bin/env python
"""Refresh Ireland freebies from Freebie.ie using only the public sitemap/pages."""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = "https://freebie.ie"
SITEMAP = f"{BASE}/sitemap.xml"
USER_AGENT = "IrelandFreebiesTracker/1.0 (+https://github.com/FairyFox5700/ireland-freebies-tracker)"
ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data.json"
ROI_COUNTIES = {
    "carlow", "cavan", "clare", "cork", "donegal", "dublin", "galway", "kerry",
    "kildare", "kilkenny", "laois", "leitrim", "limerick", "longford", "louth",
    "mayo", "meath", "monaghan", "offaly", "roscommon", "sligo", "tipperary",
    "waterford", "westmeath", "wexford", "wicklow",
}
MONTHS = {m.lower(): i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"], 1
)}


def dublin_now() -> datetime:
    """Use Europe/Dublin when tzdata exists; otherwise use the host local zone."""
    try:
        return datetime.now(ZoneInfo("Europe/Dublin"))
    except Exception:
        return datetime.now().astimezone()


def fetch(url: str, attempts: int = 3) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xml"})
    error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode(response.headers.get_content_charset() or "utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            error = exc
            if attempt + 1 < attempts:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Could not fetch {url}: {error}")


def clean(fragment: str) -> str:
    fragment = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", " ", fragment, flags=re.I | re.S)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(fragment)).strip()


def first(pattern: str, text: str, default: str = "", flags: int = re.I | re.S) -> str:
    match = re.search(pattern, text, flags)
    return clean(match.group(1)) if match else default


def parse_expiry(when_text: str) -> str | None:
    date_pattern = (
        r"(?:\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b,?\s+)?"
        r"(\d{1,2})(?:st|nd|rd|th)?\s+"
        r"(January|February|March|April|May|June|July|August|September|October|November|December)"
        r"(?:\s+(\d{4}))?"
    )
    # A displayed date range means the second date is the end date.
    range_match = re.search(date_pattern + r"\s*[–—-]\s*" + date_pattern, when_text, flags=re.I)
    if range_match:
        day, month, year = range_match.group(4), range_match.group(5), range_match.group(6)
    else:
        # Prefer the first date tied to a closing phrase; later dates may be travel or draw dates.
        deadline = re.search(
            r"(?:entries?\s+close|closes?|enter\s+by|available\s+until|offer\s+ends)\b.{0,90}?" + date_pattern,
            when_text,
            flags=re.I,
        )
        matches = re.findall(date_pattern, when_text, flags=re.I)
        if deadline:
            day, month, year = deadline.group(1), deadline.group(2), deadline.group(3)
        elif matches:
            day, month, year = matches[-1]
        else:
            return None
    year_num = int(year) if year else dublin_now().year
    try:
        return date(year_num, MONTHS[month.lower()], int(day)).isoformat()
    except ValueError:
        return None


def classify(title: str, summary: str, item_type: str) -> str:
    text = f"{title} {summary}".lower()
    rules = [
        ("Vouchers", r"voucher|gift card|one4all|credit"),
        ("Travel", r"trip|hotel|holiday|lapland|stay|flight"),
        ("Tickets", r"ticket|concert|cinema|festival|show"),
        ("Food & drink", r"food|drink|chocolate|turkey|restaurant|dinner|cereal"),
        ("Beauty & care", r"beauty|skincare|aveeno|cosmetic|wash|bath"),
        ("Family", r"baby|parent|child|family|kids"),
        ("Experiences", r"experience|driv|lesson|tour"),
        ("Samples", r"sample"),
    ]
    for label, pattern in rules:
        if re.search(pattern, text):
            return label
    return "Gifts & items" if item_type == "free-item" else "Other prizes"


def requirements_for(text: str) -> list[str]:
    rules = [
        ("App", r"\bapp\b|download"),
        ("Account or membership", r"account|membership|member|advantage card|real rewards"),
        ("Newsletter", r"newsletter|mailing list|subscribe"),
        ("Social media", r"facebook|instagram|tiktok|comment|follow|tag a friend|share"),
        ("In-store collection", r"collect|collection|staffed till|participating store"),
        ("Age 18+", r"18\+|18 or over|over 18"),
        ("Parent/guardian", r"parent|guardian|pregnant|baby|child"),
        ("Upload or creative entry", r"upload|artwork|creative submission"),
    ]
    return [label for label, pattern in rules if re.search(pattern, text, flags=re.I)]


def parse_listing(url: str, page: str) -> dict:
    article_match = re.search(r'<article\b[^>]*class="[^"]*listing-detail[^"]*"[^>]*>(.*?)</article>', page, re.I | re.S)
    if not article_match:
        raise ValueError(f"Listing article not found: {url}")
    article = article_match.group(1)
    path = urllib.parse.urlparse(url).path
    item_type = "free-item" if "/free-items/" in path else "competition"
    listing_id = first(r'data-listing-id="([^"]+)"', page) or path.rstrip("/").split("/")[-1]
    title = first(r"<h1[^>]*>(.*?)</h1>", article)
    summary = first(r'class="[^"]*detail-summary[^"]*"[^>]*>(.*?)</p>', article)
    checked = first(r'class="[^"]*detail-checked[^"]*".*?<time[^>]*datetime="([^"]+)"', article)
    badge = first(r'class="[^"]*tag[^>]*>(.*?)</span>', article)
    facts_match = re.search(r'class="[^"]*facts[^"]*"[^>]*>(.*?)</div>\s*</section>', article, re.I | re.S)
    facts_block = facts_match.group(1) if facts_match else ""
    facts: dict[str, str] = {}
    for fragment in re.findall(r"<div[^>]*>(.*?)</div>", facts_block, re.I | re.S):
        label = first(r"<strong[^>]*>(.*?)</strong>", fragment).rstrip(":")
        value = clean(re.sub(r"<strong[^>]*>.*?</strong>", "", fragment, flags=re.I | re.S))
        if label and value:
            facts[label] = value
    official_match = re.search(r'class="[^"]*claim-panel[^"]*".*?<a[^>]*href="([^"]+)"', article, re.I | re.S)
    official_url = urllib.parse.urljoin(url, html.unescape(official_match.group(1))) if official_match else url
    image_match = re.search(r'<img[^>]*class="[^"]*listing-photo[^"]*"[^>]*src="([^"]+)"', article, re.I | re.S)
    image_url = urllib.parse.urljoin(url, html.unescape(image_match.group(1))) if image_match else None
    when_text = facts.get("When", "")
    details_text = " ".join([title, summary, *facts.values()])
    no_purchase = bool(re.search(r"no purchase|free entry|free to enter|free with|no .*charge", details_text, re.I)) or item_type == "free-item"
    return {
        "id": listing_id,
        "type": item_type,
        "title": title,
        "summary": summary,
        "category": classify(title, summary, item_type),
        "badge": badge or ("FREE ITEM" if item_type == "free-item" else "FREE COMPETITION"),
        "location": facts.get("Venue") or facts.get("Conditions") or "Republic of Ireland",
        "availability": when_text or "No public end date; check availability.",
        "howToClaim": facts.get("Entry") or facts.get("Conditions") or "Check the official provider page for current conditions.",
        "requirements": requirements_for(details_text),
        "expires": parse_expiry(when_text),
        "sourceChecked": checked or None,
        "listingUrl": url,
        "officialUrl": official_url,
        "imageUrl": image_url,
        "noPurchase": no_purchase,
        "chanceToWin": item_type == "competition",
    }


def eligible_urls(sitemap_xml: str) -> list[str]:
    root = ET.fromstring(sitemap_xml)
    urls = [node.text.strip() for node in root.iter() if node.tag.endswith("loc") and node.text]
    selected: list[str] = []
    for url in urls:
        parts = urllib.parse.urlparse(url).path.strip("/").split("/")
        if len(parts) < 3:
            continue
        family, region = parts[0], parts[1].lower()
        if family == "free-items" and region == "ireland":
            selected.append(url)
        elif family == "free-competitions" and (region == "ireland" or region in ROI_COUNTIES):
            selected.append(url)
    return sorted(set(selected))


def validate_payload(payload: dict, previous: dict | None = None) -> None:
    offers = payload.get("offers")
    if not isinstance(offers, list) or len(offers) < 2:
        raise ValueError("Refresh produced fewer than two offers; refusing to publish")
    ids = [item.get("id") for item in offers]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate offer IDs detected")
    required = {"id", "type", "title", "summary", "listingUrl", "officialUrl", "availability", "howToClaim"}
    for item in offers:
        missing = required - item.keys()
        if missing or not all(item.get(key) for key in required):
            raise ValueError(f"Incomplete offer {item.get('id')}: {sorted(missing)}")
        if item["type"] not in {"free-item", "competition"}:
            raise ValueError(f"Invalid offer type: {item['type']}")
        if not item["listingUrl"].startswith(f"{BASE}/"):
            raise ValueError("Unexpected listing source")
    old_count = len((previous or {}).get("offers", []))
    if old_count >= 4 and len(offers) < old_count * 0.5:
        raise ValueError(f"Suspiciously small refresh ({len(offers)} vs previous {old_count}); keeping last-known-good")


def build_payload(today: date | None = None) -> dict:
    today = today or dublin_now().date()
    urls = eligible_urls(fetch(SITEMAP))
    offers = []
    errors = []
    for url in urls:
        try:
            item = parse_listing(url, fetch(url))
            if not item["expires"] or date.fromisoformat(item["expires"]) >= today:
                offers.append(item)
        except Exception as exc:  # keep one broken page from blanking the tracker
            errors.append({"url": url, "error": str(exc)})
    offers.sort(key=lambda item: (item["expires"] is None, item["expires"] or "9999-12-31", item["type"], item["title"].lower()))
    return {
        "schemaVersion": 1,
        "generatedAt": dublin_now().isoformat(timespec="seconds"),
        "region": "Republic of Ireland",
        "source": {
            "name": "Freebie.ie",
            "url": BASE,
            "sitemap": SITEMAP,
            "robots": f"{BASE}/robots.txt",
            "method": "Public sitemap and listing pages; /api is not used.",
        },
        "stats": {
            "eligibleUrls": len(urls),
            "published": len(offers),
            "freeItems": sum(item["type"] == "free-item" for item in offers),
            "competitions": sum(item["type"] == "competition" for item in offers),
            "errors": len(errors),
        },
        "offers": offers,
        "refreshErrors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate the current data file without fetching")
    args = parser.parse_args()
    previous = json.loads(DATA_PATH.read_text(encoding="utf-8")) if DATA_PATH.exists() else None
    if args.check:
        if previous is None:
            raise SystemExit("data.json is missing")
        validate_payload(previous)
        print(f"Validated {len(previous['offers'])} offers")
        return 0
    payload = build_payload()
    validate_payload(payload, previous)
    DATA_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["stats"], indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
