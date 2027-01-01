import argparse
import json
import re
import time
from collections.abc import Callable
from datetime import datetime, timezone

import pandas as pd

from busy_scraper import job_posting, to_row
from scraper import RAW_DIR, SEEN_PATH, fetch, load_seen, make_session

BASE_URL = "https://jobsearch.az"
SITEMAP = f"{BASE_URL}/sitemap.xml"
HISTORY_PATH = SEEN_PATH.parent / "vacancies_history.csv"
HIDDEN_COMPANY = "company"


def vacancy_id(url: str) -> str | None:
    match = re.search(r"/vacancies/(?:[^/?#]*-)?(\d+)/?$", url)
    return f"jobsearch-{match.group(1)}" if match else None


def known_expired(source: str, today: str) -> set[str]:
    if not HISTORY_PATH.exists():
        return set()
    history = pd.read_csv(HISTORY_PATH, usecols=["id", "source", "valid_through"], dtype=str)
    return set(history.loc[(history["source"] == source) & (history["valid_through"] < today), "id"])


def is_vacancy_page(html: str, vid: str, vacancy_id: Callable[[str], str | None]) -> bool:
    canonical = re.search(r'<link[^>]*rel="canonical"[^>]*href="([^"]+)"', html)
    return bool(canonical and vacancy_id(canonical.group(1)) == vid)


def parse_row(vid: str, posting: dict, url: str) -> dict:
    row = to_row(vid, posting)
    if row["company"].lower() == HIDDEN_COMPANY:
        row["company"] = ""
    return row


def numeric_id(vid: str) -> int:
    return int(vid.rsplit("-", 1)[-1])


def collect(source: str, site: str, sitemap: str, vacancy_id: Callable[[str], str | None],
            age_key: Callable[[str], int], parse: Callable[[str, dict, str], dict]) -> None:
    parser = argparse.ArgumentParser(description=f"Collect active vacancies from {site}")
    parser.add_argument("--delay", type=float, default=0.7)
    parser.add_argument("--full", action="store_true", help="re-download vacancies that were already seen")
    parser.add_argument("--limit", type=int, help="download at most this many vacancies, newest first")
    args = parser.parse_args()

    today = datetime.now(timezone.utc).date().isoformat()
    session = make_session()
    xml = fetch(session, sitemap)
    urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml or "")
    ids = {vacancy_id(u): u for u in urls if vacancy_id(u)}
    if not ids:
        raise SystemExit(f"{site} sitemap returned no vacancies; aborting without writing output")
    seen = set() if args.full else load_seen(source)
    expired = known_expired(source, today) & set(ids)
    todo = sorted((vid for vid in ids if vid not in seen or vid in expired), key=age_key, reverse=True)[:args.limit]
    print(f"Found {len(ids)} listed vacancies, {len(todo)} to download")

    rows, closed = [], []
    for i, vid in enumerate(todo, 1):
        html = fetch(session, ids[vid])
        time.sleep(args.delay)
        if html is None:
            continue
        posting = job_posting(html)
        if posting is None:
            if is_vacancy_page(html, vid, vacancy_id):
                closed.append(vid)
            else:
                print(f"  skip {ids[vid]}: unexpected page")
            continue
        row = parse(vid, posting, ids[vid])
        rows.append(row)
        print(f"[{i}/{len(todo)}] {row['title'][:70]}")

    if todo and not rows and not closed:
        raise SystemExit(f"{site} vacancy pages could not be read; aborting without writing output")
    if not rows and len(set(closed) - expired) >= 5:
        raise SystemExit(f"{site} pages no longer contain JobPosting data; aborting without writing output")

    outdated = {r["id"] for r in rows if r["valid_through"] and r["valid_through"] < today}
    renewed = {r["id"] for r in rows} - outdated
    active = set(ids) - ((expired | set(closed) | outdated) - renewed)
    rows += [{"id": vid} for vid in closed]

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / f"{source}_vacancies_{today}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    (RAW_DIR / f"{source}_active_{today}.txt").write_text("\n".join(sorted(active)), encoding="utf-8")
    print(f"Saved {len(rows) - len(closed)} vacancies ({len(closed)} already closed) and {len(active)} active ids")


def main() -> None:
    collect("jobsearch", "jobsearch.az", SITEMAP, vacancy_id, numeric_id, parse_row)


if __name__ == "__main__":
    main()
