"""Start here.

    python main.py                  run the pipeline once
    python main.py --every 60       run again every 60 minutes
    python main.py --demo           no internet needed (practice data, table books_demo)
    python main.py --fail-demo      show what a failure looks like
"""
import argparse
import os
import sys
import time

from etl import config, pipeline
from etl.demo import broken_extract, demo_extract


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description="Books ETL pipeline")
    parser.add_argument("--every", type=positive_int, metavar="MINUTES")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--fail-demo", action="store_true")
    args = parser.parse_args(argv)

    options = {}
    if args.demo:
        options["extract"] = demo_extract
    if args.fail_demo:
        options["extract"] = broken_extract
    if args.demo or args.fail_demo:
        # Practice runs must never mix with the real data or the real table.
        os.environ["ETL_DATA_DIR"] = str(config.ROOT / "demo_output")
        os.environ["ETL_TABLE"] = "books_demo"

    while True:
        succeeded = pipeline.run(**options)
        if not args.every:
            return 0 if succeeded else 1
        time.sleep(args.every * 60)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Stopped.")
