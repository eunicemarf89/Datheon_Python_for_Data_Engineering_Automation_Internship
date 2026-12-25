"""Task 2: turn messy text into tidy, checked data, and record what happened."""
import json
from datetime import datetime, timezone

import pandas as pd

COLUMNS = ["product_url", "title", "price_gbp", "rating", "in_stock", "scraped_at"]
RATINGS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
STOCK = {"in stock": True, "out of stock": False}


def clean(raw_books, now=None):
    """Return (clean table, rejected rows with reasons, quality report)."""
    now = now or datetime.now(timezone.utc)
    df = pd.DataFrame(raw_books)
    for column in ["product_url", "title", "price", "availability", "rating"]:
        if column not in df:
            df[column] = ""
    # Empty values become "" (not the word "None"), then spaces are trimmed.
    text = df.fillna("").astype(str).apply(lambda col: col.str.strip())

    out = pd.DataFrame(index=df.index)
    out["product_url"] = text["product_url"]
    out["title"] = text["title"].str.split().str.join(" ")
    number = text["price"].str.replace(r"[£,]", "", regex=True)
    out["price_gbp"] = pd.to_numeric(number, errors="coerce")
    out["rating"] = text["rating"].str.lower().map(RATINGS)
    # "In Stock", "IN STOCK" and "in  stock" all mean the same thing.
    stock = text["availability"].str.lower().str.split().str.join(" ")
    out["in_stock"] = stock.map(STOCK)

    # A date in the future is impossible, so it is pulled back to "now".
    if "scraped_at" in df:
        seen = pd.to_datetime(df["scraped_at"], errors="coerce", utc=True,
                              format="ISO8601")
        seen = seen.fillna(pd.Timestamp(now)).clip(upper=pd.Timestamp(now))
    else:
        seen = pd.Series(pd.Timestamp(now), index=df.index)
    out["scraped_at"] = seen.map(lambda moment: moment.isoformat())

    checks = {
        "missing link": out["product_url"] == "",
        "missing title": out["title"] == "",
        "bad price": ~out["price_gbp"].between(0.01, 10_000),
        "unknown rating": out["rating"].isna(),
        "unknown availability": out["in_stock"].isna(),
    }
    reason = pd.Series("", index=out.index)
    for name, failed in checks.items():
        reason = reason.mask(failed & (reason == ""), name)

    rejected = df[reason != ""].assign(reason=reason[reason != ""])
    good = out[reason == ""]
    unique = good.drop_duplicates(subset="product_url", keep="last")
    unique = unique.astype({"rating": int, "in_stock": bool}).reset_index(drop=True)

    report = {
        "rows_in": len(df),
        "rows_rejected": len(rejected),
        "duplicates_removed": len(good) - len(unique),
        "rows_out": len(unique),
        "rejections_by_reason": rejected["reason"].value_counts().to_dict(),
    }
    validate(unique)
    return unique[COLUMNS], rejected, report


def validate(df):
    """The final gate: refuse to continue if the table breaks a promise."""
    problems = []
    if df.empty:
        problems.append("no rows survived cleaning")
    if df.isnull().any().any():
        problems.append("there are empty values")
    if df["product_url"].duplicated().any():
        problems.append("there are duplicate links")
    if not df["rating"].isin(RATINGS.values()).all():
        problems.append("rating outside 1 to 5")
    if problems:
        raise ValueError("Schema check failed: " + "; ".join(problems))


def save_clean(df, rejected, report, folder):
    folder.mkdir(parents=True, exist_ok=True)
    df.to_csv(folder / "clean_books.csv", index=False)
    df.to_json(folder / "clean_books.json", orient="records", indent=2)
    rejected.to_csv(folder / "rejected_books.csv", index=False)
    (folder / "quality_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
