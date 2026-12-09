# cli-report

Render inspection / QA summaries in a readable terminal layout.

Inspired by rich console libraries (tables, status colors, progress) — stdlib ANSI only, no dependencies.

## Status

CLI with validated rows, filters, sort/limit, CSV export, column width caps, JSON summary, packaging, tests, and CI.

## Usage

```bash
python src/cli_report.py -f samples/inspection.json
```

Windows PowerShell:

```powershell
python src\cli_report.py -f samples\inspection.json --no-color
python src\cli_report.py -f samples\inspection.json --status fail --lot LOT-1002 --summary-only
python src\cli_report.py -f samples\inspection.json --sort status --limit 5 --json-summary
python src\cli_report.py -f samples\inspection.json --col-width 12 --csv export.csv --no-color
```

Install locally (optional):

```powershell
pip install -e .
cli-report -f samples\inspection.json
```

## Filters and validation

- Rows must be non-empty objects; empty files and malformed JSON exit with a concise error.
- UTF-8 BOM-prefixed files are accepted; blank `status` values are rejected.
- Statuses: `pass`, `fail`, `hold`, `skip` (aliases `ok`→`pass`, `ng`→`fail`).
- `--status` is repeatable (non-blank); `--lot` / `--check` are case-insensitive substrings.
- `--sort lot|check|status` orders rows (`status` uses fail→hold→pass→skip); `--desc` requires `--sort`.
- `--limit N` keeps the first N rows after filtering/sorting.
- `--col-width N` caps each table column (minimum 4) and ellipsizes overflow.
- `--csv PATH` writes filtered rows as CSV (`lot_id,check,status,value,limit,note`).
- `--summary-only` prints counts without the table.
- `--json-summary` emits `{title, source, counts, rows}` JSON (still uses the same exit codes).
- Progress animation is off by default; use `--progress` to enable it.
- Exit codes use the filtered row set: `0` pass, `1` fail, `2` hold.

## Development

```powershell
pip install -e ".[dev]"
pytest
```

Options:

- `--no-color` — plain text output
- `--progress` / `--no-progress` — enable or keep intro animation skipped (default)
- `--title "Line 3 hold review"` — override report title
- `--status`, `--lot`, `--check`, `--summary-only` — filter / summary modes
- `--sort`, `--desc`, `--limit`, `--json-summary` — ordering and machine output
- `--col-width`, `--csv PATH` — table clipping and CSV export

Requires **Python 3.10+**. Sample fixture: `samples/inspection.json`.

## License

MIT
