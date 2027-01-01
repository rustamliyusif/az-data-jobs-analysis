import json
import os
import re
import shutil
from html import escape
from pathlib import Path

import pandas as pd

from features import SKILLS
from learn import LEARN

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
WEB = ROOT / "web"
FONTS = ROOT / "app" / "static" / "fonts"
OUT = ROOT / "site"
SITE_URL = os.environ.get("SITE_URL", "https://az-it-jobs.vercel.app").rstrip("/")
TELEGRAM = "https://t.me/az_it_jobs"
GITHUB = "https://github.com/rustamliyusif/az-data-jobs-analysis"
SKILL_COLUMNS = list(SKILLS)
LANGUAGES = ["English", "Russian"]
TECH = [s for s in SKILL_COLUMNS if s not in LANGUAGES]
SOURCE_NAMES = {"hellojob": "hellojob.az", "boss": "boss.az", "busy": "busy.az", "jobsearch": "jobsearch.az", "smartjob": "smartjob.az"}
SOURCE_PRIORITY = {"hellojob": 0, "busy": 1, "jobsearch": 2, "smartjob": 3, "boss": 4}
SENIORITY_ORDER = ["Intern", "Junior / Mid", "Senior", "Lead / Head"]
JUNIOR_TITLE = r"junior|trainee|intern|təcrübəçi|təcrübə proqram|kiçik (?:mütəxəssis|proqramçı|analitik|mühəndis|developer)"
AZ_TRANSLIT = str.maketrans("əğıöüşçƏĞIİÖÜŞÇ", "egiouscegiiousc")
MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avqust", "sentyabr", "oktyabr", "noyabr", "dekabr"]


def slugify(text: str) -> str:
    text = (text or "").translate(AZ_TRANSLIT).lower().replace("#", "sharp").replace("+", "plus")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-") or "x"


def vacancy_url(source: str, vid: str, url: str) -> str:
    if source == "boss":
        return f"https://boss.az/vacancies/{vid.removeprefix('boss-')}"
    if source == "busy":
        return f"https://busy.az/vacancy/{vid.removeprefix('busy-')}"
    if source == "jobsearch":
        return f"https://jobsearch.az/vacancies/{vid.removeprefix('jobsearch-')}"
    if source == "smartjob":
        return url
    return f"https://www.hellojob.az/vakansiya/{vid}"


def az_date(value: pd.Timestamp) -> str:
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp]:
    summary = json.loads((PROCESSED / "summary.json").read_text())
    dates = {s: v["date"] for s, v in summary.items() if isinstance(v, dict)}
    history = pd.read_csv(PROCESSED / "vacancies_history.csv", dtype={"first_seen": str, "last_seen": str})
    for column in SKILL_COLUMNS:
        history[column] = history[column].fillna(False).astype(bool) if column in history else False
    history["source"] = history["source"].fillna("hellojob")
    history["dup_key"] = history["dup_key"].fillna(history["id"]) if "dup_key" in history else history["id"]
    for column in ["salary_from", "salary_to"]:
        history[column] = pd.to_numeric(history[column], errors="coerce") if column in history else float("nan")
    history["work_format"] = history["work_format"].fillna("—") if "work_format" in history else "—"
    history["posted"] = pd.to_datetime(history["date_posted"], errors="coerce").fillna(pd.to_datetime(history["first_seen"]))
    if "url" not in history:
        history["url"] = None
    history["url"] = [vacancy_url(s, i, u) for s, i, u in zip(history["source"], history["id"], history["url"])]
    active = history[[dates.get(s) == d for s, d in zip(history["source"], history["last_seen"])]]
    sources = active.groupby("dup_key")["source"].agg(lambda s: sorted({SOURCE_NAMES.get(x, x) for x in s}))
    ranked = active.assign(_nosal=active["salary_from"].isna(), _prio=active["source"].map(SOURCE_PRIORITY).fillna(9))
    active = ranked.sort_values(["_nosal", "_prio"]).drop_duplicates("dup_key").drop(columns=["_nosal", "_prio"])
    active = active.assign(sources=active["dup_key"].map(sources))
    title_junior = active["title"].str.contains(JUNIOR_TITLE, flags=re.I, regex=True, na=False)
    low_exp = (active["min_experience_years"] <= 1) & ~active["seniority"].isin(["Senior", "Lead / Head"])
    active = active.assign(junior=title_junior | (active["seniority"] == "Intern") | low_exp)
    latest = pd.to_datetime(max(dates.values()))
    return history, active.sort_values("posted", ascending=False), latest


def client_data(history: pd.DataFrame, active: pd.DataFrame, latest: pd.Timestamp) -> dict:
    def num(value):
        return None if pd.isna(value) else int(value)

    matrix = active[SKILL_COLUMNS].to_numpy()
    vacancies = []
    for row, flags in zip(active.itertuples(index=False), matrix):
        vacancies.append({
            "t": row.title, "c": row.company if isinstance(row.company, str) else "", "r": row.role_family,
            "l": row.seniority, "x": num(row.min_experience_years), "f": row.work_format,
            "sf": num(row.salary_from), "st": num(row.salary_to), "p": row.posted.strftime("%Y-%m-%d"),
            "u": row.url, "s": row.sources, "j": bool(row.junior), "k": [int(i) for i in flags.nonzero()[0]],
            "g": row.category if isinstance(row.category, str) else "",
        })
    recent = history[history["posted"] >= latest - pd.Timedelta(weeks=12)].drop_duplicates("dup_key")
    weekly = recent.set_index("posted").resample("W")["id"].count()
    survey_path = PROCESSED / "salary_survey.csv"
    survey = pd.read_csv(survey_path).to_dict("records") if survey_path.exists() else []
    bot_path = PROCESSED / "bot.json"
    bot = json.loads(bot_path.read_text()).get("username", "") if bot_path.exists() else ""
    return {
        "updated": latest.strftime("%Y-%m-%d"), "skills": SKILL_COLUMNS, "languages": LANGUAGES,
        "learn": LEARN, "vacancies": vacancies, "survey": survey, "bot": bot, "telegram": TELEGRAM, "github": GITHUB,
        "weekly": [[d.strftime("%Y-%m-%d"), int(v)] for d, v in weekly.items()],
        "snapshots": int(history["last_seen"].nunique()),
        "slugs": {"role": {r: slugify(r) for r in active["role_family"].unique()},
                  "skill": {s: slugify(s) for s in SKILL_COLUMNS},
                  "company": {c: slugify(c) for c in active["company"].dropna().unique()}},
    }


def head(title: str, description: str, path: str, prefix: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="az">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="google-site-verification" content="z5-ExBoxAuxN8w03V4BvuiF9MHqHP4PD5So86M8ZfN0">
<script defer src="/_vercel/insights/script.js"></script>
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{SITE_URL}{path}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE_URL}{path}">
<meta name="theme-color" content="#0E6E74">
<link rel="icon" href="{prefix}favicon.svg" type="image/svg+xml">
<link rel="preload" href="{prefix}fonts/unbounded-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}styles.css">
<script>try{{const t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
</head>
<body>
<header class="top">
  <a class="brand" href="{prefix}">AZ IT Jobs</a>
  <nav class="topnav">
    <a href="{TELEGRAM}" target="_blank" rel="noopener">Telegram</a>
    <button class="theme" type="button" aria-label="Rəng rejimini dəyiş" onclick="toggleTheme()">◐</button>
  </nav>
</header>
"""


def foot(prefix: str, latest: pd.Timestamp, script: str = "") -> str:
    return f"""<footer class="foot">
  <p>Son yenilənmə: {az_date(latest)}. Data hər səhər hellojob.az, busy.az, jobsearch.az və smartjob.az-dan yığılır.
  Bacarıqlar elan mətnindən açar sözlərlə tapılır, nəticələr təxminidir.
  Yeni vakansiyalar <a href="{TELEGRAM}" target="_blank" rel="noopener">Telegram kanalında</a>, kod
  <a href="{GITHUB}" target="_blank" rel="noopener">GitHub-da</a>. Hazırladı: Yusif Rustamli.</p>
</footer>
<script>function toggleTheme(){{const d=document.documentElement,n=(d.dataset.theme||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"))==="dark"?"light":"dark";d.dataset.theme=n;try{{localStorage.setItem("theme",n)}}catch(e){{}}document.dispatchEvent(new Event("themechange"))}}</script>
{script}
</body>
</html>
"""


def salary_text(row) -> str:
    if pd.isna(row.salary_from):
        return ""
    high = "" if pd.isna(row.salary_to) or row.salary_to == row.salary_from else f"–{row.salary_to:.0f}"
    return f"{row.salary_from:.0f}{high} ₼"


def vacancy_rows(frame: pd.DataFrame) -> str:
    rows = []
    for r in frame.itertuples():
        exp = "" if pd.isna(r.min_experience_years) else f"{r.min_experience_years:.0f} il"
        rows.append(f"<tr><td><a href=\"{escape(r.url)}\" target=\"_blank\" rel=\"noopener nofollow\">{escape(r.title)}</a></td>"
                    f"<td>{escape(r.company) if isinstance(r.company, str) else '—'}</td><td>{exp}</td><td>{salary_text(r)}</td>"
                    f"<td>{r.posted.strftime('%d.%m.%Y')}</td></tr>")
    return ("<div class=\"tablewrap\"><table class=\"jobs\"><thead><tr><th>Vəzifə</th><th>Şirkət</th><th>Təcrübə</th>"
            "<th>Maaş</th><th>Tarix</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>")


def skill_list(frame: pd.DataFrame, prefix: str, limit: int = 8, exclude: str | None = None) -> str:
    share = (frame[TECH].mean() * 100).sort_values(ascending=False)
    share = share[(share > 0) & (share.index != exclude)].head(limit)
    items = "".join(f"<li><a href=\"{prefix}bacariq/{slugify(s)}/\">{escape(s)}</a><span>{v:.0f}%</span></li>"
                    for s, v in share.items())
    return f"<ul class=\"skilllist\">{items}</ul>" if items else ""


def directory(active: pd.DataFrame, prefix: str) -> str:
    roles = active["role_family"].value_counts()
    skills = active[TECH].sum().sort_values(ascending=False)
    companies = active["company"].value_counts()
    link = lambda kind, name, n: f"<a href=\"{prefix}{kind}/{slugify(name)}/\">{escape(name)} <span>{n}</span></a>"
    return f"""<section class="directory">
  <div><h2>Rollar</h2><p>{''.join(link('rol', r, n) for r, n in roles.items())}</p></div>
  <div><h2>Bacarıqlar</h2><p>{''.join(link('bacariq', s, int(n)) for s, n in skills[skills > 0].items())}</p></div>
  <div><h2>Şirkətlər</h2><p>{''.join(link('sirket', c, n) for c, n in companies.items())}</p></div>
</section>"""


def landing_page(active: pd.DataFrame, latest: pd.Timestamp, data: dict) -> str:
    title = f"Azərbaycanda IT vakansiyaları və bacarıq tələbi — {len(active)} aktiv vakansiya | AZ IT Jobs"
    description = (f"Bakıda bu gün {len(active)} IT vakansiyası açıqdır. Hansı bacarıqlar tələb olunur, hansı şirkətlər işçi axtarır, "
                   "maaşlar və junior imkanlar. Hər səhər hellojob.az, busy.az, jobsearch.az və smartjob.az-dan yenilənir.")
    demand = (active[TECH].mean() * 100).sort_values(ascending=False)
    static_skills = "".join(f"<li>{escape(s)} <span>{v:.0f}%</span></li>" for s, v in demand.head(10).items())
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return head(title, description, "/", "") + f"""
<main id="app" class="wrap">
  <section class="hero">
    <h1>Bakıda bu gün <span class="count">{len(active)}</span> IT vakansiyası açıqdır.</h1>
    <p class="lede">{active['company'].nunique()} şirkətin elanlarını hellojob.az, busy.az, jobsearch.az və smartjob.az-dan hər səhər yığırıq, eyni elanın
    təkrarlarını birləşdiririk. Bildiyin bacarıqları seç, bazarın sənə nə dediyinə bax.</p>
  </section>
  <section class="ask" id="ask">
    <h2>Nə bilirsən?</h2>
    <div class="pills" id="pills" role="group" aria-label="Bacarıqlar"></div>
    <p class="verdict" id="verdict" aria-live="polite"></p>
    <p class="botline" id="botline"></p>
  </section>
  <section class="facts" id="facts"></section>
  <section class="workspace">
    <details class="filters" id="filters"><summary>Filtrlər <span id="filtercount"></span></summary><div class="filtergrid" id="filtergrid"></div></details>
    <nav class="tabs" id="tabs" role="tablist"></nav>
    <div id="panel" class="panel" role="tabpanel">
      <noscript>
        <h2>Ən çox tələb olunan bacarıqlar</h2><ol class="static">{static_skills}</ol>
        {vacancy_rows(active.head(40))}
      </noscript>
    </div>
  </section>
  {directory(active, "")}
</main>
<script id="data" type="application/json">{payload}</script>
""" + foot("", latest, '<script src="app.js" defer></script>')


def detail_page(kind: str, name: str, frame: pd.DataFrame, active: pd.DataFrame, latest: pd.Timestamp) -> tuple[str, str]:
    slug = slugify(name)
    path = f"/{kind}/{slug}/"
    prefix = "../../"
    n = len(frame)
    paid = frame["salary_from"].notna().sum()
    juniors = int(frame["junior"].sum())
    companies = frame["company"].nunique()
    params = {"rol": "rol", "bacariq": "bacariq", "sirket": "sirket"}[kind]
    if kind == "rol":
        h1 = f"{name} vakansiyaları Bakıda"
        title = f"{name} vakansiyaları — Azərbaycan ({n} aktiv) | AZ IT Jobs"
        lead = f"Hazırda {companies} şirkətdə {n} aktiv {name} vakansiyası var."
        exclude = None
    elif kind == "bacariq":
        h1 = f"{name} tələb edən vakansiyalar"
        title = f"{name} vakansiyaları Bakıda — {n} aktiv elan | AZ IT Jobs"
        lead = f"{name} hazırda {n} IT vakansiyasında tələb olunur, bu bütün aktiv vakansiyaların {n / len(active) * 100:.0f}%-idir."
        exclude = name
    else:
        h1 = f"{name}: IT vakansiyaları"
        title = f"{name} IT vakansiyaları ({n} aktiv) | AZ IT Jobs"
        lead = f"{name} hazırda {n} IT vakansiyası üzrə işçi axtarır."
        exclude = None
    extra = []
    if juniors:
        extra.append(f"{juniors}-i junior və ya təcrübə vakansiyasıdır")
    extra.append(f"maaş {paid} elanda göstərilib" if paid else "heç birində maaş göstərilməyib")
    lead += " " + ", ".join(extra).capitalize() + "."
    description = f"{lead} Bacarıqlar, şirkətlər və orijinal elanlara linklər. Hər səhər yenilənir."
    skills = skill_list(frame, prefix, exclude=exclude)
    related = ""
    if kind != "rol":
        roles = frame["role_family"].value_counts().head(6)
        related = "<h2>Rollar</h2><p class=\"chips\">" + "".join(
            f"<a href=\"{prefix}rol/{slugify(r)}/\">{escape(r)} <span>{c}</span></a>" for r, c in roles.items()) + "</p>"
    if kind != "sirket":
        companies_top = frame["company"].value_counts().head(8)
        related += "<h2>Şirkətlər</h2><p class=\"chips\">" + "".join(
            f"<a href=\"{prefix}sirket/{slugify(c)}/\">{escape(c)} <span>{k}</span></a>" for c, k in companies_top.items()) + "</p>"
    learn = ""
    if kind == "bacariq" and name in LEARN:
        learn = f"<p class=\"learn\">Öyrənmək üçün pulsuz rəsmi resurs: <a href=\"{LEARN[name]}\" target=\"_blank\" rel=\"noopener\">{escape(name)}</a></p>"
    cta_value = name.replace(" ", "+")
    body = f"""
<main class="wrap detail">
  <nav class="crumbs"><a href="{prefix}">AZ IT Jobs</a> / {escape({'rol': 'Rollar', 'bacariq': 'Bacarıqlar', 'sirket': 'Şirkətlər'}[kind])}</nav>
  <h1>{escape(h1)}</h1>
  <p class="lede">{escape(lead)}</p>
  <p><a class="cta" href="{prefix}?{params}={escape(cta_value)}">Bacarıqlarına uyğunluğu yoxla</a></p>
  {learn}
  {"<h2>Ən çox istənən bacarıqlar</h2>" + skills if skills else ""}
  <h2>Aktiv vakansiyalar</h2>
  {vacancy_rows(frame)}
  {related}
</main>
"""
    return path, head(title, description, path, prefix) + body + foot(prefix, latest)


def build() -> None:
    history, active, latest = load()
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "fonts").mkdir(parents=True)
    for font in FONTS.glob("*"):
        shutil.copy(font, OUT / "fonts" / font.name)
    for asset in WEB.glob("*"):
        shutil.copy(asset, OUT / asset.name)
    data = client_data(history, active, latest)
    (OUT / "index.html").write_text(landing_page(active, latest, data), encoding="utf-8")
    pages = ["/"]
    groups = [("rol", active.groupby("role_family")), ("sirket", active.groupby("company"))]
    for kind, grouped in groups:
        for name, frame in grouped:
            path, html = detail_page(kind, name, frame, active, latest)
            (OUT / path.strip("/")).mkdir(parents=True, exist_ok=True)
            (OUT / path.strip("/") / "index.html").write_text(html, encoding="utf-8")
            pages.append(path)
    for skill in TECH:
        frame = active[active[skill]]
        if frame.empty:
            continue
        path, html = detail_page("bacariq", skill, frame, active, latest)
        (OUT / path.strip("/")).mkdir(parents=True, exist_ok=True)
        (OUT / path.strip("/") / "index.html").write_text(html, encoding="utf-8")
        pages.append(path)
    lastmod = latest.strftime("%Y-%m-%d")
    urls = "".join(f"<url><loc>{SITE_URL}{p}</loc><lastmod>{lastmod}</lastmod></url>" for p in pages)
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    (OUT / "404.html").write_text(head("Səhifə tapılmadı | AZ IT Jobs", "Səhifə tapılmadı", "/404", "/") +
                                  "<main class=\"wrap detail\"><h1>Bu səhifə tapılmadı</h1><p class=\"lede\">Vakansiya bağlanmış və ya ünvan dəyişmiş ola bilər.</p>"
                                  "<p><a class=\"cta\" href=\"/\">Bütün vakansiyalara keç</a></p></main>" + foot("/", latest), encoding="utf-8")
    print(f"Built {len(pages)} pages into {OUT}")


if __name__ == "__main__":
    build()
