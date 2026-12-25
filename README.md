# Datheon Python for Data Engineering & Automation Internship

**Application ID:** DT-2026-SBFCY · University of Ghana – Legon

A small, tested **Extract → Transform → Load** pipeline that scrapes 1,000
books from [books.toscrape.com](https://books.toscrape.com), cleans them with
Pandas, stores them in **PostgreSQL** without duplicates, and sends a summary report.

```
 EXTRACT            TRANSFORM           LOAD              REPORT
 scraper.py   ───▶  cleaner.py    ───▶  loader.py   ───▶  alerts.py
 (Task 1)           (Task 2)            (Task 3)          (Task 4, run by pipeline.py)
```

## The four tasks

| # | Task | File | Evidence in this repo |
|---|------|------|-----------------------|
| 1 | Web scraper | `etl/scraper.py` | `data/raw/raw_books.csv/.json` (1,000 records) |
| 2 | Cleaning & schema | `etl/cleaner.py` | `data/clean/clean_books.csv/.json`, `quality_report.json`, `rejected_books.csv` |
| 3 | PostgreSQL upsert | `etl/loader.py`, `sql/schema.sql`, `sql/verify.sql` | table `books` (primary key `product_url`); `data/books_dump.sql` export |
| 4 | Scheduled pipeline + alerts | `etl/pipeline.py`, `etl/alerts.py`, `.github/workflows/pipeline.yml` | `data/logs/latest_alert.txt` |

## Run it

You need Python 3.10+ and a PostgreSQL database (a local install, or `docker compose up -d`).

```bash
python -m venv venv
venv\Scripts\activate            # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt

# create the database once (pgAdmin, or:  psql -U postgres -c "CREATE DATABASE books_etl;")
copy .env.example .env           # Mac/Linux: cp .env.example .env   then edit DATABASE_URL

python main.py                   # the real pipeline (needs internet)
python main.py --demo            # practice data, no internet (table books_demo)
python main.py --fail-demo       # shows the failure alert
python main.py --every 60        # repeat every 60 minutes
python -m unittest -v            # 18 automatic tests
```

The 3 database tests run only when `TEST_DATABASE_URL` is set (a second database
such as `books_etl_test`); otherwise they are skipped and the other 15 still run.
Exit code is `0` on success and `1` on failure, so cron or CI can notice.

## Design decisions

| Decision | Why |
|----------|-----|
| Raw data is saved untouched, cleaning happens afterwards | a cleaning bug never destroys the original |
| Bad rows go to `rejected_books.csv` **with a reason** | nothing disappears silently |
| `validate()` stops the pipeline if the table breaks a promise | bad data never reaches the database |
| `INSERT ... ON CONFLICT DO UPDATE` on `product_url` | running twice can never create duplicates |
| One transaction per load | a crash half-way leaves the database as it was (PostgreSQL rolls back) |
| Connection check before scraping | no 30-second scrape if the database is unreachable |
| `DATABASE_URL` from `.env` / environment | no password ever appears in the code |
| `CHECK` constraints in the table | the database itself refuses bad ratings and prices |
| Retries with growing waits; 404 is not retried | fixes temporary errors without hammering the site |
| Dates are capped at "now" | a future date cannot move a time marker ahead |
| Practice runs write to `demo_output/` | demo data never mixes with real data |
| Only `requests`, `beautifulsoup4`, `pandas`, `psycopg` + the standard library | easy to install and review |

## Scheduling

* **Python loop:** `python main.py --every 60`
* **Cron (Mac/Linux):** `0 6 * * * cd /path/to/repo && venv/bin/python main.py`
* **Windows Task Scheduler:** run `venv\Scripts\python.exe main.py`, start in the repo folder
* **GitHub Actions:** `.github/workflows/pipeline.yml` starts a PostgreSQL service, runs the tests and the pipeline daily

## Email alerts (optional)

Set `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `ALERT_TO` (and `SMTP_PORT`) as
environment variables. Without them the report is saved to `data/logs/latest_alert.txt`.
A failing email never crashes the pipeline.

## Known limits (honest list)

* The scraper reads only the list pages, so there is no book category or description.
* `scraped_at` is the time of the latest run for every row.
* Rows are loaded in one batch per run; for millions of rows use `COPY` instead of `executemany`.
* The committed sample files in `data/` come from the 19 December 2026 scrape; a live `python main.py` overwrites them.

## Tests

`tests/test_etl.py` covers parsing, retries, every cleaning rule, idempotent
upserts and rollback on error (against a real PostgreSQL), and the success, failure,
unreachable-database and bad-email paths of the pipeline (with a fake database).

## My learning notes

<!-- Write 5-8 sentences in your OWN words: what you built, what was hardest,
     what you would improve. Reviewers value understanding. -->
