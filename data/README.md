# data/

| Folder / file | Written by | What it is |
|---|---|---|
| `raw/raw_books.*` | Task 1 scraper | exactly what the website said (text) |
| `clean/clean_books.*` | Task 2 cleaner | tidy, validated records (1000 rows) |
| `clean/rejected_books.csv` | Task 2 cleaner | rows that failed a check, with the reason |
| `clean/quality_report.json` | Task 2 cleaner | counts in / rejected / duplicates / out |
| `books_dump.sql` | export of Task 3 | the `books` table as SQL (restore with `psql`) |
| `logs/latest_alert.txt` | Task 4 pipeline | the summary report of the last run |

The files committed here were produced by running the pipeline on the books
scraped from books.toscrape.com on 19 December 2026. Run `python main.py` to
refresh them with live data (the files are overwritten, never duplicated).
