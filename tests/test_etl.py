"""Automatic checks. Run with:  python -m unittest -v

The database tests need a PostgreSQL server. Set TEST_DATABASE_URL to run them;
without it they are skipped and everything else still runs.
"""
import logging
import os
import tempfile
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import psycopg
import requests
from psycopg import sql

from etl import alerts, cleaner, loader, pipeline, scraper
from etl.demo import broken_extract, demo_extract

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

PAGE = """<article class="product_pod"><p class="star-rating Three"></p>
<h3><a href="a_1/index.html" title="A Book">A B...</a></h3>
<p class="price_color">£12.50</p>
<p class="instock availability"> In stock </p></article>
<li class="next"><a href="page-2.html">next</a></li>"""


def book(**changes):
    base = {"title": "A", "price": "£10.00", "availability": "In stock",
            "rating": "One", "product_url": "https://example.com/a"}
    return {**base, **changes}


class ScraperTests(unittest.TestCase):
    def test_parse_page(self):
        books, next_url = scraper.parse_page(PAGE, "https://x.test/c/page-1.html")
        self.assertEqual(books[0]["title"], "A Book")
        self.assertEqual(books[0]["rating"], "Three")
        self.assertEqual(books[0]["product_url"], "https://x.test/c/a_1/index.html")
        self.assertEqual(next_url, "https://x.test/c/page-2.html")

    def test_retries_then_succeeds(self):
        session = mock.Mock()
        session.get.side_effect = [requests.ConnectionError("down"),
                                   mock.Mock(content=b"ok")]
        self.assertEqual(scraper.fetch(session, "u", pause=lambda s: None), b"ok")
        self.assertEqual(session.get.call_count, 2)

    def test_gives_up_after_three_attempts(self):
        session = mock.Mock()
        session.get.side_effect = requests.ConnectionError("down")
        with self.assertRaises(scraper.ScrapeError):
            scraper.fetch(session, "u", pause=lambda s: None)
        self.assertEqual(session.get.call_count, 3)

    def test_404_is_not_retried(self):
        session = mock.Mock()
        session.get.side_effect = requests.HTTPError(
            response=mock.Mock(status_code=404))
        with self.assertRaises(scraper.ScrapeError):
            scraper.fetch(session, "u", pause=lambda s: None)
        self.assertEqual(session.get.call_count, 1)


class CleanerTests(unittest.TestCase):
    def test_accepted_spellings(self):
        df, _, _ = cleaner.clean([book(availability="  IN   STOCK ",
                                       price="£1,200.50", rating="FIVE")])
        row = df.iloc[0]
        self.assertTrue(row["in_stock"])
        self.assertEqual((row["price_gbp"], row["rating"]), (1200.5, 5))

    def test_bad_rows_are_rejected_with_a_reason(self):
        rows = [book(), book(title=None, product_url="b"),
                book(price="free", product_url="c"),
                book(rating="Six", product_url="d"),
                book(availability="maybe", product_url="e")]
        df, rejected, report = cleaner.clean(rows)
        self.assertEqual(len(df), 1)
        self.assertEqual(report["rows_rejected"], 4)
        self.assertEqual(list(rejected["reason"]), [
            "missing title", "bad price", "unknown rating", "unknown availability"])

    def test_duplicates_removed(self):
        df, _, report = cleaner.clean([book(), book(price="£11.00")])
        self.assertEqual(report["duplicates_removed"], 1)
        self.assertEqual(df.iloc[0]["price_gbp"], 11.0)

    def test_future_date_is_capped(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        df, _, _ = cleaner.clean([book(scraped_at="2099-01-01T00:00:00Z")], now=now)
        self.assertEqual(df.iloc[0]["scraped_at"], now.isoformat())

    def test_nothing_usable_is_an_error(self):
        with self.assertRaises(ValueError):
            cleaner.clean([book(price="")])


@unittest.skipUnless(TEST_DATABASE_URL, "set TEST_DATABASE_URL to run database tests")
class LoaderTests(unittest.TestCase):
    def setUp(self):
        # Every test gets its own throw-away table, so real data is never touched.
        self.table = "books_test_" + uuid.uuid4().hex[:8]
        patcher = mock.patch.dict(os.environ, {"DATABASE_URL": TEST_DATABASE_URL})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.drop_table)
        self.rows = cleaner.clean(demo_extract())[0].to_dict("records")

    def drop_table(self):
        with psycopg.connect(TEST_DATABASE_URL) as connection:
            connection.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(
                sql.Identifier(self.table)))

    def test_second_run_creates_no_duplicates(self):
        first = loader.load(self.rows, self.table)
        self.assertEqual(first["inserted"], 120)
        again = loader.load(self.rows, self.table)
        self.assertEqual((again["inserted"], again["unchanged"]), (0, 120))
        self.assertEqual(loader.verify(self.table)["total_books"], 120)

    def test_changed_price_is_an_update(self):
        loader.load(self.rows, self.table)
        self.rows[0]["price_gbp"] = 99.0
        self.assertEqual(loader.load(self.rows, self.table)["updated"], 1)

    def test_failure_undoes_the_whole_batch(self):
        loader.load(self.rows[:1], self.table)
        bad = dict(self.rows[2], rating=9)
        with self.assertRaises(psycopg.IntegrityError):
            loader.load([self.rows[1], bad], self.table)
        self.assertEqual(loader.verify(self.table)["total_books"], 1)


def close_logs():
    """Let go of the log file so the temporary folder can be deleted."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()


class FakeDatabase:
    """A pretend database, so pipeline tests need no PostgreSQL server."""

    def __init__(self):
        self.rows = []

    def check(self):
        pass

    def load(self, records):
        self.rows = list(records)
        return {"inserted": len(self.rows), "updated": 0, "unchanged": 0}

    def verify(self):
        return {"total_books": len(self.rows)}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        patcher = mock.patch.dict(os.environ, {"ETL_DATA_DIR": folder.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in alerts.EMAIL_SETTINGS:
            os.environ.pop(name, None)
        self.addCleanup(close_logs)
        self.db = FakeDatabase()

    def run_pipeline(self, **changes):
        options = {"extract": demo_extract, "check": self.db.check,
                   "load": self.db.load, "verify": self.db.verify}
        return pipeline.run(**{**options, **changes})

    def alert(self):
        return (self.data / "logs" / "latest_alert.txt").read_text(encoding="utf-8")

    def test_success(self):
        self.assertTrue(self.run_pipeline())
        self.assertIn("ETL SUCCESS", self.alert())
        self.assertEqual(len(self.db.rows), 120)
        self.assertTrue((self.data / "clean" / "clean_books.csv").exists())

    def test_failure_is_reported(self):
        self.assertFalse(self.run_pipeline(extract=broken_extract))
        self.assertIn("ETL FAILED", self.alert())
        self.assertIn("extract", self.alert())

    def test_too_few_records_is_a_failure(self):
        self.assertFalse(self.run_pipeline(extract=lambda: [book()]))
        self.assertEqual(self.db.rows, [])

    def test_unreachable_database_fails_fast(self):
        def no_database():
            raise loader.DatabaseError("Cannot connect to PostgreSQL")
        extract = mock.Mock(side_effect=demo_extract)
        self.assertFalse(self.run_pipeline(check=no_database, extract=extract))
        self.assertIn("database check", self.alert())
        extract.assert_not_called()   # nothing was scraped

    def test_load_error_is_reported_with_its_stage(self):
        def broken_load(records):
            raise RuntimeError("disk full")
        self.assertFalse(self.run_pipeline(load=broken_load))
        self.assertIn("Stage: load", self.alert())

    def test_broken_email_does_not_crash(self):
        settings = {name: "x" for name in alerts.EMAIL_SETTINGS}
        with mock.patch.dict(os.environ, settings), \
                mock.patch("smtplib.SMTP", side_effect=OSError("no network")):
            self.assertFalse(alerts.send("s", "b", self.data / "logs"))


if __name__ == "__main__":
    unittest.main()
