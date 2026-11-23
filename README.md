# cli-report

Render inspection / QA summaries in a readable terminal layout.

Inspired by rich console libraries (tables, status colors, progress) — stdlib ANSI only, no dependencies.

## Status

CLI with validated rows, status/lot/check filters, summary-only mode, packaging, tests, and CI.

## Usage

```bash
python src/cli_report.py -f samples/inspection.json
```

Windows PowerShell:

```powershell
python src\cli_report.py -f samples\inspection.json --no-progress --no-color
python src\cli_report.py -f samples\inspection.json --status fail --lot LOT-1002 --summary-only --no-progress
```

Install locally (optional):

```powershell
pip install -e .
cli-report -f samples\inspection.json --no-progress
```

## Filters and validation

- Rows must be objects; malformed JSON exits with a concise error.
- Statuses: `pass`, `fail`, `hold`, `skip` (aliases `ok`→`pass`, `ng`→`fail`).
- `--status` is repeatable; `--lot` / `--check` are case-insensitive substrings.
- `--summary-only` prints counts without the table.
- Exit codes use the filtered row set: `0` pass, `1` fail, `2` hold.

## Development

```powershell
pip install -e ".[dev]"
pytest
```

Options:

- `--no-color` — plain text output
- `--no-progress` — skip intro animation
- `--title "Line 3 hold review"` — override report title
- `--status`, `--lot`, `--check`, `--summary-only` — filter / summary modes

Requires **Python 3.10+**. Sample fixture: `samples/inspection.json`.

## License

MIT
