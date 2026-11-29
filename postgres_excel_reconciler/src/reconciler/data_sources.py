"""Database and Excel loading helpers."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


def fetch_database(config: dict) -> pd.DataFrame:
    """Run the configured read-only SELECT and return its rows as a DataFrame."""
    query = config["query"].strip()
    if not query.lower().startswith("select") and not query.lower().startswith("with"):
        raise ValueError("Only SELECT or WITH queries are allowed for safe read-only extraction")
    engine = create_engine(config["url"], pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            with connection.begin():
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                frame = pd.read_sql_query(text(query), connection, params=config.get("parameters", {}))
        logger.info("Fetched %s rows from PostgreSQL", len(frame))
        return frame
    except SQLAlchemyError:
        logger.exception("Failed to fetch data from PostgreSQL")
        raise
    finally:
        engine.dispose()


def read_excel(config: dict) -> pd.DataFrame:
    path = Path(config["file"])
    if not path.is_file():
        raise FileNotFoundError(f"Excel input file not found: {path}")
    try:
        frame = pd.read_excel(path, sheet_name=config.get("sheet_name", 0), dtype=object)
    except Exception:
        logger.exception("Failed to read Excel input %s", path)
        raise
    if not isinstance(frame, pd.DataFrame):
        raise ValueError("Configured sheet did not resolve to a single Excel worksheet")
    logger.info("Read %s rows from Excel (%s)", len(frame), path)
    return frame

