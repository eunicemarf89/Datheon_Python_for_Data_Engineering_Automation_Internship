-- Query verification script. Run in pgAdmin's Query Tool or:
--   psql "$DATABASE_URL" -f sql/verify.sql

-- 1. How many books, and are all links distinct? (both numbers must match)
SELECT COUNT(*) AS total_books, COUNT(DISTINCT product_url) AS distinct_links FROM books;

-- 2. Duplicates: must return ZERO rows
SELECT product_url, COUNT(*) FROM books GROUP BY product_url HAVING COUNT(*) > 1;

-- 3. Price statistics
SELECT MIN(price_gbp) AS cheapest, ROUND(AVG(price_gbp), 2) AS average, MAX(price_gbp) AS dearest FROM books;

-- 4. Books and average price per rating
SELECT rating, COUNT(*) AS books, ROUND(AVG(price_gbp), 2) AS avg_price FROM books GROUP BY rating ORDER BY rating;

-- 5. Share of books in stock
SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE in_stock) / COUNT(*), 1) AS percent_in_stock FROM books;

-- 6. The five most expensive books
SELECT title, price_gbp FROM books ORDER BY price_gbp DESC, title LIMIT 5;
