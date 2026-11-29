"""Deterministic record comparison and duplicate detection."""
from __future__ import annotations

import logging
import math
from collections import defaultdict
from datetime import date, datetime
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


def _missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        result = pd.isna(value)
        return bool(result) if not hasattr(result, "__len__") else False
    except (TypeError, ValueError):
        return False


def _normalize(value: Any, options: dict) -> Any:
    if _missing(value):
        return None
    if isinstance(value, (datetime, date, pd.Timestamp)):
        ts = pd.Timestamp(value)
        ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
        precision = options.get("datetime_precision", "seconds")
        return ts.floor(precision).isoformat()
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(value, str):
        if options.get("trim_whitespace", True):
            value = value.strip()
        if options.get("treat_empty_as_null", True) and value == "":
            return None
        if not options.get("case_sensitive", False):
            value = value.casefold()
    return value


def _equal(left: Any, right: Any, column: str, options: dict) -> bool:
    a, b = _normalize(left, options), _normalize(right, options)
    if a is None or b is None:
        return a is b
    tolerance = float(options.get("numeric_tolerances", {}).get(column, 0) or 0)
    if tolerance and isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=0, abs_tol=tolerance)
    return a == b


def _key(row: pd.Series, columns: list[str], options: dict) -> tuple:
    return tuple(_normalize(row[column], options) for column in columns)


def _row_records(frame: pd.DataFrame, source: str, key_columns: list[str], include_source_rows: bool) -> list[dict]:
    result = []
    for position, (_, row) in enumerate(frame.iterrows(), start=2):
        item = {column: row[column] for column in frame.columns}
        item["_key"] = tuple(row[column] for column in key_columns)
        item["_source_row"] = position
        item["_source"] = source
        result.append(item)
    return result


def reconcile(database: pd.DataFrame, excel: pd.DataFrame, config: dict) -> dict[str, pd.DataFrame]:
    options = config.get("comparison", {})
    mapping = config.get("excel", {}).get("column_mapping", {}) or {}
    excel = excel.rename(columns={v: k for k, v in mapping.items()})
    db, xl = database.copy(), excel.copy()
    db.columns, xl.columns = db.columns.map(str), xl.columns.map(str)
    keys = [str(c) for c in options.get("key_columns", [])]
    missing_db, missing_xl = set(keys) - set(db.columns), set(keys) - set(xl.columns)
    if missing_db or missing_xl:
        raise ValueError(f"Key columns missing (database: {sorted(missing_db)}, Excel: {sorted(missing_xl)})")
    requested = options.get("compare_columns") or [c for c in db.columns if c in xl.columns and c not in keys]
    columns = [str(c) for c in requested]
    missing_compare = set(columns) - (set(db.columns) & set(xl.columns))
    if missing_compare:
        raise ValueError(f"Comparison columns must exist in both sources after mapping: {sorted(missing_compare)}")

    db_records = _row_records(db, "database", keys, True)
    xl_records = _row_records(xl, "excel", keys, True)
    db_groups: dict[tuple, list[dict]] = defaultdict(list)
    xl_groups: dict[tuple, list[dict]] = defaultdict(list)
    for record in db_records:
        db_groups[_key(pd.Series(record), keys, options)].append(record)
    for record in xl_records:
        xl_groups[_key(pd.Series(record), keys, options)].append(record)

    dup_db, dup_xl = [], []
    duplicate_cols = options.get("duplicate_columns") or keys
    for source, frame, target in (("database", db, dup_db), ("excel", xl, dup_xl)):
        missing_dup = set(duplicate_cols) - set(frame.columns)
        if missing_dup:
            raise ValueError(f"Duplicate columns missing from {source}: {sorted(missing_dup)}")
        mask = frame.duplicated(subset=duplicate_cols, keep=False)
        for index, row in frame.loc[mask].iterrows():
            item = row.to_dict()
            item["duplicate_columns"] = ", ".join(duplicate_cols)
            item["source_row"] = int(frame.index.get_loc(index)) + 2
            target.append(item)

    matching, mismatched, only_db, only_xl = [], [], [], []
    for key in dict.fromkeys([*db_groups.keys(), *xl_groups.keys()]):
        left, right = db_groups.get(key, []), xl_groups.get(key, [])
        if len(left) > 1 or len(right) > 1:
            # Key duplicates are reported explicitly; pair rows by order where possible to retain value-level diagnostics.
            pass
        paired = min(len(left), len(right))
        for idx in range(paired):
            d, x = left[idx], right[idx]
            differences = [c for c in columns if not _equal(d[c], x[c], c, options)]
            base = {f"key.{c}": d[c] for c in keys}
            if options.get("include_source_rows", True):
                base.update(database_row=d["_source_row"], excel_row=x["_source_row"])
            if not differences:
                matching.append(base | {"status": "MATCH"})
            else:
                record = dict(base)
                record["mismatch_columns"] = ", ".join(differences)
                for column in differences:
                    record[f"{column} [database]"] = d[column]
                    record[f"{column} [excel]"] = x[column]
                mismatched.append(record)
        for d in left[paired:]:
            only_db.append({**{f"key.{c}": d[c] for c in keys}, "database_row": d["_source_row"]})
        for x in right[paired:]:
            only_xl.append({**{f"key.{c}": x[c] for c in keys}, "excel_row": x["_source_row"]})

    def frame(rows: list[dict]) -> pd.DataFrame:
        return pd.DataFrame(rows)
    report = {
        "matching": frame(matching), "mismatched": frame(mismatched),
        "unmatched_database": frame(only_db), "unmatched_excel": frame(only_xl),
        "duplicates_database": frame(dup_db), "duplicates_excel": frame(dup_xl),
    }
    logger.info("Reconciliation complete: matches=%d mismatches=%d unmatched_db=%d unmatched_excel=%d", len(matching), len(mismatched), len(only_db), len(only_xl))
    return report

