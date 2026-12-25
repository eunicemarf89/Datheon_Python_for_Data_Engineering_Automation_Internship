"""Made-up practice data, so the pipeline can be shown without the internet."""
from etl.scraper import ScrapeError


def demo_extract():
    words = ["One", "Two", "Three", "Four", "Five"]
    books = [{
        "title": f"Practice Book {n}",
        "price": f"£{10 + n % 40}.99",
        "availability": "In stock" if n % 9 else "OUT OF STOCK",
        "rating": words[n % 5],
        "product_url": f"https://example.com/book/{n}",
    } for n in range(1, 121)]
    books.append(dict(books[0]))                       # a duplicate
    books.append(dict(books[1], price="free?",         # a broken price
                      product_url="https://example.com/book/bad"))
    return books


def broken_extract():
    raise ScrapeError("Forced failure: pretending the website is down")
