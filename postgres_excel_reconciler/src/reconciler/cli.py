"""Command line entry point."""
from __future__ import annotations

import argparse
import logging
import sys

from .compare import reconcile
from .config import ConfigurationError, load_config
from .data_sources import fetch_database, read_excel
from .logging_setup import configure_logging
from .report import write_report

logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare PostgreSQL query results with an Excel worksheet.")
    parser.add_argument("--config", default="config.yaml", help="Path to YAML configuration (default: config.yaml)")
    args = parser.parse_args()
    try:
        config = load_config(args.config)
        configure_logging(config)
        config["comparison"]["include_source_rows"] = config["report"].get("include_source_rows", True)
        logger.info("Starting PostgreSQL and Excel reconciliation")
        db = fetch_database(config["database"])
        excel = read_excel(config["excel"])
        results = reconcile(db, excel, config)
        output = write_report(results, config["report"]["output"], config["report"].get("title", "Reconciliation Report"))
        logger.info("Report written to %s", output)
        print(f"Report created: {output}")
        return 0
    except (ConfigurationError, FileNotFoundError, ValueError) as exc:
        logger.error("Reconciliation failed: %s", exc)
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        logger.exception("Unexpected reconciliation failure")
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

