"""Task 1: visit every catalogue page and collect the raw text of each book."""
import csv
import json
import logging
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from etl import config

log = logging.getLogger(__name__)


class ScrapeError(RuntimeError):
    """Raised when the website cannot be read properly."""


def fetch(session, url, attempts=config.MAX_ATTEMPTS, pause=time.sleep):
    """Download one page. Retry temporary problems, waiting longer each time."""
    for attempt in range(1, attempts + 1):
        try:
            response = session.get(url, timeout=config.TIMEOUT_SECONDS)
            response.raise_for_status()
            return response.content
        except requests.RequestException as error:
            status = getattr(error.response, "status_code", None)
            # "404 not found" and friends will not fix themselves: stop at once.
            permanent = status is not None and 400 <= status < 500 and status != 429
            if permanent or attempt == attempts:
                raise ScrapeError(f"Could not download {url}: {error}") from error
            log.warning("Attempt %s failed for %s; retrying", attempt, url)
            pause(2 ** attempt)


def _text(card, selector):
    found = card.select_one(selector)
    return found.get_text(strip=True) if found else ""


def parse_page(html, page_url):
    """Turn one page of HTML into (list of books, address of the next page)."""
    soup = BeautifulSoup(html, "html.parser")
    books = []
    for card in soup.select("article.product_pod"):
        link = card.select_one("h3 a")
        stars = card.select_one("p.star-rating")
        classes = stars.get("class", []) if stars else []
        books.append({
            "title": link.get("title", "").strip() if link else "",
            "price": _text(card, "p.price_color"),
            "availability": _text(card, "p.availability"),
            "rating": next((c for c in classes if c != "star-rating"), ""),
            "product_url": urljoin(page_url, link.get("href", "")) if link else "",
        })
    next_link = soup.select_one("li.next a")
    next_url = urljoin(page_url, next_link["href"]) if next_link else None
    return books, next_url


def scrape(start_url=config.START_URL, session=None, delay=config.DELAY_SECONDS):
    """Follow the "next" button until there are no more pages."""
    session = session or requests.Session()
    session.headers.update({"User-Agent": config.USER_AGENT})
    url, books, pages = start_url, [], 0
    while url:
        if pages >= config.MAX_PAGES:
            raise ScrapeError("Too many pages: the 'next' links may be looping")
        found, next_url = parse_page(fetch(session, url), url)
        if not found:
            raise ScrapeError(f"No books on {url}: has the website layout changed?")
        books.extend(found)
        pages += 1
        log.info("Page %s done, %s books so far", pages, len(books))
        url = next_url
        if url:
            time.sleep(delay)
    return books


def save_raw(books, folder):
    """Keep an untouched copy of what the website said (CSV and JSON)."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "raw_books.json").write_text(
        json.dumps(books, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(folder / "raw_books.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(books[0]))
        writer.writeheader()
        writer.writerows(books)
