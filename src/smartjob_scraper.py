import re

from busy_scraper import to_row
from jobsearch_scraper import collect

BASE_URL = "https://smartjob.az"
SITEMAP = f"{BASE_URL}/sitemaps/jobs/1"


def vacancy_id(url: str) -> str | None:
    match = re.fullmatch(rf"{re.escape(BASE_URL)}/vakansiyalar/(?:[^/?#]*-)?([a-z0-9]+)/?", url)
    return f"smartjob-{match.group(1)}" if match else None


def age_key(vid: str) -> int:
    code = vid.removeprefix("smartjob-")
    return int(code) if code.isdigit() else int(code, 36)


def cities(posting: dict) -> str:
    locations = posting.get("jobLocation") or []
    names = [(place.get("address") or {}).get("addressLocality") or ""
             for place in (locations if isinstance(locations, list) else [locations])]
    return ", ".join(dict.fromkeys(n for n in names if n))


def parse_row(vid: str, posting: dict, url: str) -> dict:
    return {**to_row(vid, posting), "city": cities(posting), "url": url}


def main() -> None:
    collect("smartjob", "smartjob.az", SITEMAP, vacancy_id, age_key, parse_row)


if __name__ == "__main__":
    main()
