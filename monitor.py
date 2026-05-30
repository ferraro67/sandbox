#!/usr/bin/env python3
"""
Craigslist musical instrument monitor for zip code 80534 (Greeley, CO area).
Uses python-craigslist to search the musical instruments category.
"""

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

try:
    from craigslist import CraigslistForSale
except ImportError:
    print("Missing dependency. Install it with:\n  pip install python-craigslist")
    raise SystemExit(1)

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

# Musical instruments category
CATEGORY = "msa"

# 80534 is ~50 miles from Denver/Boulder/Fort Collins — search within 50 miles of zip
ZIP_CODE = "80534"
SEARCH_RADIUS_MILES = 50

SEEN_FILE = Path(__file__).parent / ".seen_listings.json"


def load_seen() -> set[str]:
    if SEEN_FILE.exists():
        try:
            return set(json.loads(SEEN_FILE.read_text()))
        except Exception:
            pass
    return set()


def save_seen(seen: set[str]) -> None:
    SEEN_FILE.write_text(json.dumps(sorted(seen)))


def print_listing(result: dict, term: str, site: str) -> None:
    print(f"\n{'='*60}")
    print(f"  NEW LISTING  [{term}] on {site}.craigslist.org")
    print(f"  Title : {result.get('name', '')}")
    print(f"  Price : {result.get('price', 'n/a')}")
    print(f"  Date  : {result.get('datetime', '')}")
    print(f"  Where : {result.get('where', '')}")
    print(f"  Link  : {result.get('url', '')}")
    print(f"{'='*60}")


def fetch_new_listings(seen: set[str], verbose: bool) -> tuple[set[str], int]:
    new_count = 0
    for site in CRAIGSLIST_SITES:
        for term in SEARCH_TERMS:
            if verbose:
                print(f"  Checking {site} / '{term}' ...")
            try:
                cl = CraigslistForSale(
                    site=site,
                    category=CATEGORY,
                    filters={
                        "query": term,
                        "zip_code": ZIP_CODE,
                        "search_distance": SEARCH_RADIUS_MILES,
                        "sort_by": "newest",
                    },
                )
                for result in cl.get_results(sort_by="newest", geotagged=False, include_details=False):
                    url = result.get("url", "")
                    if url and url not in seen:
                        seen.add(url)
                        print_listing(result, term, site)
                        new_count += 1
            except Exception as e:
                print(f"  [warn] search failed for {site} / '{term}': {e}")
            time.sleep(1)  # be polite to craigslist

    return seen, new_count


def run_once(seen: set[str], verbose: bool = False) -> set[str]:
    seen, new_count = fetch_new_listings(seen, verbose)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if new_count == 0:
        print(f"[{ts}] No new listings found.")
    else:
        print(f"\n[{ts}] Found {new_count} new listing(s).")
    return seen


def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor Craigslist musical instruments near 80534")
    parser.add_argument("--interval", type=int, default=15, help="Poll interval in minutes (default: 15)")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    parser.add_argument("--verbose", action="store_true", help="Show each search being performed")
    parser.add_argument("--reset", action="store_true", help="Clear seen listings and start fresh")
    args = parser.parse_args()

    if args.reset and SEEN_FILE.exists():
        SEEN_FILE.unlink()
        print("Cleared seen listings cache.")

    seen = load_seen()
    print(f"Loaded {len(seen)} previously seen listing(s).")
    print(f"Monitoring: {', '.join(SEARCH_TERMS)}")
    print(f"Sites: {', '.join(CRAIGSLIST_SITES)} (within {SEARCH_RADIUS_MILES} miles of {ZIP_CODE})")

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
