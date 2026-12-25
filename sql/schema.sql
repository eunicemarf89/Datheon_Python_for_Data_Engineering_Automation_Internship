-- The table the loader creates (etl/loader.py runs the same statement).
CREATE TABLE IF NOT EXISTS books (
    product_url TEXT          PRIMARY KEY,
    title       TEXT          NOT NULL CHECK (title <> ''),
    price_gbp   NUMERIC(8, 2) NOT NULL CHECK (price_gbp > 0),
    rating      SMALLINT      NOT NULL CHECK (rating BETWEEN 1 AND 5),
    in_stock    BOOLEAN       NOT NULL,
    scraped_at  TIMESTAMPTZ   NOT NULL
);
