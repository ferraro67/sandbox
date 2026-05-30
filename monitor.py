#!/usr/bin/env python3
"""
Craigslist musical instrument monitor for zip code 80534 (Greeley, CO area).
Polls RSS feeds for new listings and alerts on anything not seen before.
"""

import argparse
import gzip
import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

# Craigslist sites that cover zip 80534 (Greeley, CO)
CRAIGSLIST_SITES = ["denver", "boulder", "fortcollins"]

SEARCH_TERMS = [
    "guitar pedal",
    "midi controller",
    "guitar",
    "ukulele",
    "bass guitar",
    "effects pedal",
]

# Craigslist musical instruments category = "msa"
CATEGORY = "msa"

SEEN_FILE = Path(__file__).parent / ".seen_listings.json"


def build_rss_url(site: str, query: str) -> str:
    q = urllib.parse.quote_plus(query)
    return f"https://{site}.craigslist.org/search/{CATEGORY}?query={q}&sort=date&format=rss"


def fetch_listings(url: str) -> list[dict]:
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        })
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
            if resp.info().get("Content-Encoding") == "gzip":
                data = gzip.decompress(raw)
            else:
                data = raw
    except Exception as e:
        print(f"  [warn] fetch failed for {url}: {e}")
        return []

    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        print(f"  [warn] XML parse error for {url}: {e}")
        return []

    listings = []
    channel = root.find("channel")
    if channel is None:
        return []

    for item in channel.findall("item"):
        title_el = item.find("title")
        link_el = item.find("link")
        desc_el = item.find("description")
        date_el = item.find("pubDate")

        title = title_el.text.strip() if title_el is not None and title_el.text else ""
        link = link_el.text.strip() if link_el is not None and link_el.text else ""
        desc = desc_el.text.strip() if desc_el is not None and desc_el.text else ""
        date = date_el.text.strip() if date_el is not None and date_el.text else ""

        if link:
            listings.append({"title": title, "link": link, "desc": desc, "date": date})

    return listings


def load_seen() -> set[str]:
    if SEEN_FILE.exists():
        try:
            return set(json.loads(SEEN_FILE.read_text()))
        except Exception:
            pass
    return set()


def save_seen(seen: set[str]) -> None:
    SEEN_FILE.write_text(json.dumps(sorted(seen)))


def print_listing(listing: dict, term: str, site: str) -> None:
    print(f"\n{'='*60}")
    print(f"  NEW LISTING  [{term}] on {site}.craigslist.org")
    print(f"  Title : {listing['title']}")
    print(f"  Date  : {listing['date']}")
    print(f"  Link  : {listing['link']}")
    if listing["desc"]:
        snippet = listing["desc"][:120].replace("\n", " ")
        print(f"  Desc  : {snippet}...")
    print(f"{'='*60}")


def run_once(seen: set[str], verbose: bool = False) -> set[str]:
    new_count = 0
    for site in CRAIGSLIST_SITES:
        for term in SEARCH_TERMS:
            url = build_rss_url(site, term)
            if verbose:
                print(f"  Checking {site} / '{term}' ...")
            listings = fetch_listings(url)
            for listing in listings:
                link = listing["link"]
                if link not in seen:
                    seen.add(link)
                    print_listing(listing, term, site)
                    new_count += 1
            time.sleep(0.5)  # be polite to craigslist

    if new_count == 0:
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] No new listings found.")
    else:
        print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Found {new_count} new listing(s).")

    return seen


def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor Craigslist musical instruments near 80534")
    parser.add_argument("--interval", type=int, default=15, help="Poll interval in minutes (default: 15)")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    parser.add_argument("--verbose", action="store_true", help="Show each URL being checked")
    parser.add_argument("--reset", action="store_true", help="Clear seen listings and start fresh")
    args = parser.parse_args()

    if args.reset and SEEN_FILE.exists():
        SEEN_FILE.unlink()
        print("Cleared seen listings cache.")

    seen = load_seen()
    print(f"Loaded {len(seen)} previously seen listing(s).")
    print(f"Monitoring: {', '.join(SEARCH_TERMS)}")
    print(f"Sites: {', '.join(CRAIGSLIST_SITES)}")

    if args.once:
        seen = run_once(seen, verbose=args.verbose)
        save_seen(seen)
        return

    print(f"Polling every {args.interval} minutes. Press Ctrl+C to stop.\n")
    try:
        while True:
            seen = run_once(seen, verbose=args.verbose)
            save_seen(seen)
            time.sleep(args.interval * 60)
    except KeyboardInterrupt:
        print("\nStopped.")
        save_seen(seen)


if __name__ == "__main__":
    main()
