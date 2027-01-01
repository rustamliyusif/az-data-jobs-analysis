# What Does Azerbaijan's Job Market Want from Data Analysts?

I scraped and analyzed **data & analytics vacancies in Azerbaijan** to answer a question every student in this field has:
*Which skills should I actually learn to get hired here?*

**Tools:** Python · requests · BeautifulSoup · regex-based text extraction (Azerbaijani + English) · pandas · matplotlib · Jupyter  
**Data:** [hellojob.az](https://www.hellojob.az), snapshot of **23 Nov 2026**. 171 vacancy pages matched data-related searches; **35 are data & analytics roles**.

**Live site:** [az-it-jobs.vercel.app](https://az-it-jobs.vercel.app) · covers the whole IT job market (developers, DevOps, QA, security, data, design, ERP) and refreshes daily via GitHub Actions. The analysis below is the original data-analyst study from the 23 Nov 2026 snapshot.

---

## Key findings

![Top skills](images/top_skills.png)

| # | Finding |
|---|---|
| 1 | **SQL is the core technical skill.** It appears in **57%** of data vacancies, more than any other tool, and in 70% of Business Analyst roles. |
| 2 | **English matters as much as SQL (60%).** Russian is requested in **31%**. |
| 3 | **Power BI beats Tableau (23% vs 14%)** in this market. |
| 4 | **Statistics (46%) and Python (34%)** separate analysts from report builders. Both appear in 88% of Data Science roles. |
| 5 | **57% of vacancies come from banking & fintech** (ABB, Kapital Bank, Bir, Unibank, Rabitəbank, m10). |
| 6 | **Experience is the entry barrier.** 54% of roles are senior-titled, and the median minimum experience is **2 years**. |
| 7 | **0 of 35** data vacancies publish a salary (5 of all 171 scraped pages do). |

### Each role asks for a different toolkit

![Skills by role](images/skills_by_role.png)

- **Data Analyst:** SQL, English, plus Excel, Power BI, Python and DWH knowledge
- **Business Analyst:** SQL, BPMN/UML process modeling and API understanding. This role is closer to IT than to statistics.
- **Data Science / AI:** Python, statistics and machine learning (88% each). BI tools are not mentioned.

### Who is hiring and at what level

![Employers](images/top_employers.png)

![Experience](images/experience.png)

---

## What this means: my learning plan

1. **Advanced SQL** (window functions, CTEs, query optimization). See my [ecommerce-sql-analysis](https://github.com/rustamliyusif/ecommerce-sql-analysis) project.
2. **Power BI + Excel** for reporting and dashboards
3. **Python (pandas) + statistics**. See my [ab-test-analysis](https://github.com/rustamliyusif/ab-test-analysis) project.
4. **Technical English** for interviews and documentation
5. **Banking-domain projects** (credit risk, customer segmentation, CRM analytics), because this sector does most of the hiring
6. **Internship programs** (Kapital Bank, Rabitəbank, QSS Analytics) as the realistic way in, since most roles ask for 2+ years of experience

---

## How it works

```
src/scraper.py        hellojob.az: read the vacancy sitemap → download only vacancies not seen before → parse JSON-LD + page text
src/busy_scraper.py   busy.az: read the live-vacancies sitemap → download only new vacancies → parse JSON-LD (salary included)
src/jobsearch_scraper.py  jobsearch.az: read the sitemap → download only new, unexpired vacancies → parse JSON-LD (no salary or category)
src/smartjob_scraper.py  smartjob.az: read the jobs sitemap → download only new, unexpired vacancies → parse JSON-LD (category and salary included)
src/features.py       filter IT roles by title → 18 role families, seniority, min. experience, 50+ skill flags
src/build_dataset.py  new vacancies → features; active ids → last_seen; writes vacancies_history.csv and seen_ids.csv
src/check_sources.py  fails the daily run when a source returned no vacancies
src/build_site.py     static site: dashboard (web/app.js) plus SEO pages per role, skill and company, sitemap; deployed to Vercel
app/streamlit_app.py  original Streamlit dashboard
src/notify_telegram.py  posts each day's new IT vacancies to a Telegram channel
src/bot.py            Telegram bot: personal daily alerts by skill (/skills) and an anonymous salary survey (/maas);
                      subscriber data is encrypted (data/bot_state.enc), only groups with 5+ answers are published
.github/workflows/scrape.yml   daily scrape + dataset update, commits changes back to the repo
.github/workflows/site.yml     builds the static site and publishes it to the `site` branch (Vercel)
notebooks/analysis.ipynb   charts and conclusions
```

**Skill detection** uses regular expressions written for mixed Azerbaijani/English job ads. For example, `statisti` matches both
*statistika* and *statistics*, and `maşın öyrənmə|machine learning` covers both languages. Ambiguous short tokens (`R`, `SAS`, `DAX`)
are matched case-sensitively, so they don't fire inside Azerbaijani words such as *əsas* or *daxili*.

### Re-run with fresh data

```bash
pip install -r requirements.txt
python src/scraper.py            # hellojob.az, new vacancies only (add --full to re-download all)
python src/busy_scraper.py       # busy.az, new vacancies only
python src/jobsearch_scraper.py  # jobsearch.az, new vacancies only
python src/smartjob_scraper.py   # smartjob.az, new vacancies only
python src/build_dataset.py      # updates data/processed/vacancies_history.csv
jupyter notebook notebooks/analysis.ipynb
python src/build_site.py         # static site into site/
```

Only the processed, feature-level dataset is committed. Full vacancy texts stay local (`data/raw/` is git-ignored)
because they belong to the employers.

## Limitations

- One job board and one snapshot, with a small sample (n = 35). Results describe the market in November 2026, not a long-term trend.
- Keyword matching can miss synonyms or count a skill mentioned as "nice to have" the same as a requirement.
- Seniority comes from job titles, and banks use "aparıcı / baş mütəxəssis" inconsistently.

**Next step:** track how demand for each skill changes over time as daily history accumulates.

---

**Author:** Yusif Rustamli · Data Analytics student, Baku Engineering University
