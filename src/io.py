"""Reading and writing table files (CSV / TSV / Excel / ODS).

Everything is loaded as strings with blanks preserved, so round-trips stay
predictable (numbers aren't reformatted, NaN never appears).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def load_table(path: Path) -> dict[str, pd.DataFrame]:
    """Load a file into an ordered {sheet_name: DataFrame} mapping.

    CSV/TSV files return a single sheet named "Sheet1".
    """
    ext = path.suffix.lower()
    if ext in (".csv", ".tsv"):
        sep = "\t" if ext == ".tsv" else ","
        df = pd.read_csv(path, dtype=str, keep_default_na=False, sep=sep)
        return {"Sheet1": df}

    engine = "odf" if ext == ".ods" else None
    sheets = pd.read_excel(
        path, sheet_name=None, dtype=str, keep_default_na=False, engine=engine
    )
    return sheets or {"Sheet1": pd.DataFrame()}


def save_table(path: Path, sheets: dict[str, pd.DataFrame]) -> None:
    """Write sheets back out, choosing the format from the file extension.

    CSV/TSV can only hold one table, so the first sheet is written.
    """
    ext = path.suffix.lower()
    if ext in (".csv", ".tsv"):
        sep = "\t" if ext == ".tsv" else ","
        first = next(iter(sheets.values()))
        first.to_csv(path, index=False, sep=sep)
        return

    engine = "odf" if ext == ".ods" else "openpyxl"
    with pd.ExcelWriter(path, engine=engine) as writer:
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=str(name)[:31], index=False)
