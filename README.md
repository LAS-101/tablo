# Tablo

A minimal, dark-themed table viewer/editor for Fedora — CSV, TSV, XLSX, XLSM, XLS, ODS.
Built with PySide6 (Qt). Auto-colors any `Tag` column with Notion-style pills.

![preview](assets/preview.png)

## Features
- Dark theme, clean spacing, smooth pixel scrolling
- Open `.csv .tsv .xlsx .xlsm .xls .ods`
- **Colored tag pills**: any column named `Tag`/`Tags`/`Label`/`Labels` renders each
  whitespace-separated token as a colored pill (a leading `#` is dropped in the pill).
  Same tag text → same color, always.
- **Edit the file structure**: `+ Row` / `− Row` / `+ Col` / `− Col` in the toolbar
  (add a row below the selection, delete selected rows, add/remove columns)
- Click a header to sort (numbers sort numerically, text alphabetically)
- Live search box filters across all columns
- **Single click selects** (shows pills); **double-click edits** a cell. Ctrl+S saves
  back in the file's own format.
- Multi-sheet spreadsheets: a dropdown switches sheets; saving preserves all sheets
- **Remembers the last file**: reopens whatever you had open when you relaunch
  (unless you pass a different file on the command line)

## Shortcuts
- `Ctrl+O` open · `Ctrl+S` save · `Ctrl+Shift+S` save as
- `Ctrl++` add row · double-click or `F2` edit cell

## Run
```bash
cd ~/projects/tablo
uv run main.py                      # or:  python -m src
uv run main.py ~/Documents/file.csv # open a file directly
```

## Project structure
```
main.py            launcher (python main.py [file])
src/
├─ __init__.py     package exports (main, __version__)
├─ __main__.py     enables `python -m src`
├─ app.py          QApplication setup + entry point
├─ mainwindow.py   the main window: toolbar, table, actions
├─ model.py        DataFrameModel (pandas <-> Qt, row/col editing)
├─ proxy.py        NumericSortProxy (numeric-aware sort/filter)
├─ delegates.py    TagPillDelegate (renders colored tag pills)
├─ tags.py         tag detection + color palette
├─ io.py           load/save CSV, TSV, Excel, ODS
├─ settings.py     remembers the last opened file (QSettings)
├─ theme.py        dark-theme stylesheet
└─ constants.py    APP_NAME, supported extensions
```

## Install the dash/taskbar entry
```bash
./install.sh
```
This adds `Tablo` (with icon) to your app grid and registers it as an
"Open with" option for spreadsheet files. To pin it: open it once, then
right-click its icon in the dash → **Pin to Dash** (GNOME) / **Add to Favorites**.

## Setup from scratch
```bash
uv sync        # creates .venv (Python 3.12) and installs deps
```

## Notes / limitations (minimalistic by design)
- Saving an `.xlsx` writes cell values as text (no formulas/number formatting round-trip).
- Cell editing is single-cell (no formulas), but you can add/delete whole rows and columns.
- Tag colors live in `TAG_PALETTE` / `SEMANTIC_TAGS` in `src/tags.py` — tweak to taste.
