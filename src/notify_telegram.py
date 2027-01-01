import argparse
import json
import os
from html import escape
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
HISTORY_PATH = ROOT / "data" / "processed" / "vacancies_history.csv"
SUMMARY_PATH = ROOT / "data" / "processed" / "summary.json"
DASHBOARD = "https://az-it-jobs.vercel.app"
MAX_ITEMS = 40
CHUNK = 3800


def vacancy_url(row: pd.Series) -> str:
    if row["source"] == "boss":
        return f"https://boss.az/vacancies/{row['id'].removeprefix('boss-')}"
    if row["source"] == "busy":
        return f"https://busy.az/vacancy/{row['id'].removeprefix('busy-')}"
    if row["source"] == "jobsearch":
        return f"https://jobsearch.az/vacancies/{row['id'].removeprefix('jobsearch-')}"
    if row["source"] == "smartjob":
        return row["url"]
    return f"https://www.hellojob.az/vakansiya/{row['id']}"


def company_text(row: pd.Series) -> str:
    company = row["company"]
    return f" — {escape(company)}" if isinstance(company, str) and company else ""


def salary_text(row: pd.Series) -> str:
    low, high = row.get("salary_from"), row.get("salary_to")
    if pd.isna(low):
        return ""
    return f" · {low:.0f}{'' if pd.isna(high) or high == low else f'–{high:.0f}'} ₼"


def new_vacancies() -> tuple[str, pd.DataFrame]:
    summary = json.loads(SUMMARY_PATH.read_text())
    dates = {source: stats["date"] for source, stats in summary.items() if isinstance(stats, dict)}
    history = pd.read_csv(HISTORY_PATH, dtype={"first_seen": str, "last_seen": str})
    first_crawl = history.groupby("source")["first_seen"].min()
    established = {s for s, d in dates.items() if first_crawl.get(s, d) < d}
    is_new = history.apply(lambda r: r["source"] in established and dates.get(r["source"]) == r["first_seen"], axis=1)
    new = history[is_new]
    if "dup_key" in history:
        known = set(history.loc[history["first_seen"] < max(dates.values()), "dup_key"])
        new = new[~new["dup_key"].isin(known)].drop_duplicates("dup_key")
    return max(dates.values()), new.sort_values(["role_family", "title"])


def active_count() -> int:
    summary = json.loads(SUMMARY_PATH.read_text())
    dates = {source: stats["date"] for source, stats in summary.items() if isinstance(stats, dict)}
    history = pd.read_csv(HISTORY_PATH, dtype={"first_seen": str, "last_seen": str})
    active = history[history.apply(lambda r: dates.get(r["source"]) == r["last_seen"], axis=1)]
    return active["dup_key"].nunique() if "dup_key" in active else len(active)


def quiet_message(date: str) -> str:
    day = pd.Timestamp(date).strftime("%d.%m.%Y")
    return (f"📭 <b>{day}</b>: bu gün yeni IT vakansiyası dərc olunmayıb.\n"
            f"Hazırda {active_count()} aktiv vakansiya var: {DASHBOARD}")


def build_messages(date: str, rows: pd.DataFrame) -> list[str]:
    day = pd.Timestamp(date).strftime("%d.%m.%Y")
    header = f"🆕 <b>Yeni IT vakansiyaları — {day}</b> ({len(rows)})\n"
    lines = [
        f"• <a href=\"{vacancy_url(r)}\">{escape(r['title'])}</a>{company_text(r)}{salary_text(r)}"
        for _, r in rows.head(MAX_ITEMS).iterrows()
    ]
    footer = f"\n📊 Bütün vakansiyalar və analiz: {DASHBOARD}"
    if len(rows) > MAX_ITEMS:
        footer = f"\n…və daha {len(rows) - MAX_ITEMS} vakansiya." + footer
    messages, current = [], header
    for line in lines:
        if len(current) + len(line) + 1 > CHUNK:
            messages.append(current)
            current = ""
        current += "\n" + line
    messages.append(current + "\n" + footer)
    return messages


WELCOME = (
    "👋 <b>AZ IT Vakansiyaları</b>\n\n"
    "Hər gün səhər saat 08:00 radələrində hellojob.az, busy.az, jobsearch.az və smartjob.az-da yeni çıxan IT vakansiyaları burada paylaşılır.\n\n"
    f"📊 Bacarıqlar, maaşlar və bütün vakansiyalar: {DASHBOARD}"
)


def send(token: str, chat_id: str, text: str) -> None:
    response = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=20,
                             data={"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                                   "disable_web_page_preview": "true"})
    if not response.ok:
        raise SystemExit(f"Telegram error {response.status_code}: {response.text}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Send today's new IT vacancies to a Telegram channel")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--welcome", action="store_true", help="send the channel introduction message")
    args = parser.parse_args()
    token, chat_id = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")

    if args.welcome:
        if not token or not chat_id:
            raise SystemExit("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set")
        send(token, chat_id, WELCOME)
        print("Welcome message sent")
        return

    date, rows = new_vacancies()
    if rows.empty:
        print("No new vacancies today, sending a short note")
        messages = [quiet_message(date)]
    else:
        messages = build_messages(date, rows)
    if args.dry_run:
        print("\n\n=====\n\n".join(messages))
        return
    if not token or not chat_id:
        print("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set, skipping")
        return
    for text in messages:
        send(token, chat_id, text)
    print(f"Sent {len(rows)} vacancies in {len(messages)} message(s)")


if __name__ == "__main__":
    main()
