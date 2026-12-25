# Architecture

```
main.py ─▶ pipeline.run()
              │  0 check    loader.check_connection()   (fail fast)
              │  1 extract  scraper.scrape()  ─▶ data/raw/
              │  2 transform cleaner.clean()  ─▶ data/clean/
              │  3 load     loader.load()     ─▶ PostgreSQL table books
              └─ 4 report   alerts.send()     ─▶ data/logs/latest_alert.txt (+ email)
```

* Each stage is a plain function: it takes data in and returns data out.
* `pipeline.run(extract=...)` accepts any extract function, which is how the
  tests and `--demo` run without the internet.
* A failure in any stage is logged with its stage name, reported, and returns `False`.
* `loader.load` runs in one transaction: `psycopg.connect()` as a context manager commits on success and rolls back on error.
* Pipeline tests inject a fake database, so they need no PostgreSQL server.
