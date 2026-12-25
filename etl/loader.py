"""Task 3: store clean books in PostgreSQL without ever creating duplicates."""
from datetime import datetime

import psycopg
from psycopg import sql

from etl import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS {table} (
    product_url TEXT          PRIMARY KEY,
    title       TEXT          NOT NULL CHECK (title <> ''),
    price_gbp   NUMERIC(8, 2) NOT NULL CHECK (price_gbp > 0),
    rating      SMALLINT      NOT NULL CHECK (rating BETWEEN 1 AND 5),
    in_stock    BOOLEAN       NOT NULL,
    scraped_at  TIMESTAMPTZ   NOT NULL
)
"""

UPSERT = """
INSERT INTO {table} (product_url, title, price_gbp, rating, in_stock, scraped_at)
VALUES (%(product_url)s, %(title)s, %(price_gbp)s, %(rating)s, %(in_stock)s, %(scraped_at)s)
ON CONFLICT (product_url) DO UPDATE SET
    title      = EXCLUDED.title,
    price_gbp  = EXCLUDED.price_gbp,
    rating     = EXCLUDED.rating,
    in_stock   = EXCLUDED.in_stock,
    scraped_at = EXCLUDED.scraped_at
"""

KNOWN = "SELECT product_url, title, price_gbp, rating, in_stock FROM {table}"

STATS = """
SELECT COUNT(*), COUNT(DISTINCT product_url), MIN(price_gbp),
       ROUND(AVG(price_gbp), 2), MAX(price_gbp)
FROM {table}
"""

RATINGS = "SELECT rating, COUNT(*) FROM {table} GROUP BY rating ORDER BY rating"


class DatabaseError(RuntimeError):
    """Raised when PostgreSQL cannot be reached."""


def _query(template, table):
    """Fill in the table name safely (identifiers are quoted by psycopg)."""
    return sql.SQL(template).format(table=sql.Identifier(table))


def _plain(record):
    """Turn pandas/numpy values into plain Python values PostgreSQL understands."""
    clean = {key: (value.item() if hasattr(value, "item") else value)
             for key, value in record.items()}
    if isinstance(clean["scraped_at"], str):
        clean["scraped_at"] = datetime.fromisoformat(clean["scraped_at"])
    return clean


def _number(value):
    return None if value is None else float(value)


def check_connection():
    """Fail fast, before any scraping, if the database cannot be reached."""
    try:
        with psycopg.connect(config.database_url(), connect_timeout=10) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        raise DatabaseError(f"Cannot connect to PostgreSQL: {error}") from error


def load(records, table=None):
    """Insert new books and update known ones, all or nothing.

    Returns how many were inserted, updated and unchanged.
    """
    table = table or config.table_name()
    records = [_plain(record) for record in records]
    counts = {"inserted": 0, "updated": 0, "unchanged": 0}
    # "with connect(...)" is ONE transaction: commit on success, undo on error.
    with psycopg.connect(config.database_url(), connect_timeout=10) as connection:
        connection.execute(_query(SCHEMA, table))
        known = {url: (title, round(float(price), 2), rating, bool(in_stock))
                 for url, title, price, rating, in_stock
                 in connection.execute(_query(KNOWN, table)).fetchall()}
        for record in records:
            new = (record["title"], round(record["price_gbp"], 2),
                   record["rating"], bool(record["in_stock"]))
            old = known.get(record["product_url"])
            if old is None:
                counts["inserted"] += 1
            elif old != new:
                counts["updated"] += 1
            else:
                counts["unchanged"] += 1
        with connection.cursor() as cursor:
            cursor.executemany(_query(UPSERT, table), records)
    return counts


def verify(table=None):
    """Ask the database questions to prove the data really arrived."""
    table = table or config.table_name()
    with psycopg.connect(config.database_url(), connect_timeout=10) as connection:
        total, distinct, low, average, high = connection.execute(
            _query(STATS, table)).fetchone()
        ratings = dict(connection.execute(_query(RATINGS, table)).fetchall())
    return {"total_books": total, "distinct_links": distinct,
            "min_price": _number(low), "avg_price": _number(average),
            "max_price": _number(high), "books_per_rating": ratings}
