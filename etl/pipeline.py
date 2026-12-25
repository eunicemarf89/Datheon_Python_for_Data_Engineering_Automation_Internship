"""Task 4: run Extract, Transform, Load in order, log it, and report."""
import json
import logging
from datetime import datetime, timezone

from etl import alerts, cleaner, config, loader, scraper

log = logging.getLogger(__name__)


def setup_logging(folder):
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(),
                  logging.FileHandler(folder / "pipeline.log", encoding="utf-8")],
        force=True,
    )


def run(extract=scraper.scrape, check=loader.check_connection,
        load=loader.load, verify=loader.verify):
    """Run the whole pipeline once. Returns True on success, False on failure."""
    data = config.data_dir()
    setup_logging(data / "logs")
    started = datetime.now(timezone.utc)
    stage = "database check"
    try:
        check()  # fail fast: no point scraping if there is nowhere to store it

        stage = "extract"
        raw = extract()
        if len(raw) < config.MIN_RECORDS:
            raise ValueError(f"Only {len(raw)} records; need {config.MIN_RECORDS}")
        scraper.save_raw(raw, data / "raw")

        stage = "transform"
        clean, rejected, report = cleaner.clean(raw)
        cleaner.save_clean(clean, rejected, report, data / "clean")
        if len(clean) < config.MIN_RECORDS:
            raise ValueError(f"Only {len(clean)} clean records")

        stage = "load"
        counts = load(clean.to_dict("records"))
        summary = {"quality": report, "load": counts,
                   "database": verify(),
                   "seconds": (datetime.now(timezone.utc) - started).total_seconds()}
        alerts.send("ETL SUCCESS", json.dumps(summary, indent=2), data / "logs")
        return True
    except Exception as error:  # last safety net: record it and tell someone
        log.exception("Pipeline failed during %s", stage)
        alerts.send("ETL FAILED", f"Stage: {stage}\nError: {error}", data / "logs")
        return False
