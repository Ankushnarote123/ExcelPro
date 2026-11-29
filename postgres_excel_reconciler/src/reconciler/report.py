"""Excel report writer with summary and formatting."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SHEETS = {
    "matching": "Matching Records", "mismatched": "Mismatched Records",
    "unmatched_database": "Unmatched DB", "unmatched_excel": "Unmatched Excel",
    "duplicates_database": "Duplicates DB", "duplicates_excel": "Duplicates Excel",
}


def write_report(results: dict[str, pd.DataFrame], output: str | Path, title: str = "Reconciliation Report") -> Path:
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    counts = {name: len(results.get(name, pd.DataFrame())) for name in SHEETS}
    summary = pd.DataFrame([{"Category": SHEETS[name], "Records": count} for name, count in counts.items()])
    summary.loc[len(summary)] = ["Total compared records", counts["matching"] + counts["mismatched"] + counts["unmatched_database"] + counts["unmatched_excel"]]
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Summary", index=False, startrow=2)
        for name, sheet in SHEETS.items():
            data = results.get(name, pd.DataFrame())
            data.to_excel(writer, sheet_name=sheet, index=False)
        book = writer.book
        ws = book["Summary"]
        ws.cell(1, 1, title).font = Font(size=16, bold=True, color="FFFFFF")
        ws.cell(1, 1).fill = PatternFill("solid", fgColor="17365D")
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=2)
        for sheet in book.worksheets:
            sheet.freeze_panes = "A2" if sheet.title != "Summary" else "A4"
            sheet.auto_filter.ref = sheet.dimensions
            for cell in sheet[4 if sheet.title == "Summary" else 1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F4E78")
            for col in sheet.columns:
                letter = get_column_letter(col[0].column)
                width = min(max(max((len(str(cell.value)) if cell.value is not None else 0) for cell in col) + 2, 12), 48)
                sheet.column_dimensions[letter].width = width
                for cell in col:
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
            if sheet.title == SHEETS["mismatched"]:
                for cell in sheet[1]:
                    if "database]" in str(cell.value) or "excel]" in str(cell.value) or cell.value == "mismatch_columns":
                        cell.fill = PatternFill("solid", fgColor="C00000")
    return path

