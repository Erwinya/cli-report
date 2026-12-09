import json
from pathlib import Path

import pytest

import cli_report


def test_load_rows_reads_results_array(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    path.write_text(
        json.dumps({"title": "Line A", "results": [{"status": "pass", "lot_id": "L1"}]}),
        encoding="utf-8",
    )
    title, rows = cli_report.load_rows(path)
    assert title == "Line A"
    assert len(rows) == 1


def test_normalize_maps_aliases() -> None:
    row = cli_report.normalize({"result": "OK", "name": "thickness", "actual": "10"})
    assert row["status"] == "pass"
    assert row["check"] == "thickness"
    assert row["value"] == "10"


@pytest.mark.parametrize(
    ("status", "code"),
    [("pass", 0), ("fail", 1), ("hold", 2)],
)
def test_main_exit_codes(tmp_path: Path, status: str, code: int) -> None:
    path = tmp_path / "rows.json"
    path.write_text(
        json.dumps({"results": [{"status": status, "lot_id": "L1", "check": "x"}]}),
        encoding="utf-8",
    )
    assert cli_report.main(["-f", str(path), "--no-progress", "--no-color"]) == code


def test_main_missing_file() -> None:
    with pytest.raises(SystemExit, match="file not found"):
        cli_report.main(["-f", "missing.json", "--no-progress"])


def test_load_rows_accepts_root_array(tmp_path: Path) -> None:
    path = tmp_path / "rows.json"
    path.write_text(json.dumps([{"status": "pass", "lot_id": "L1"}]), encoding="utf-8")
    title, rows = cli_report.load_rows(path)
    assert title == ""
    assert len(rows) == 1


def test_load_rows_rejects_empty_rows(tmp_path: Path) -> None:
    path = tmp_path / "empty.json"
    path.write_text(json.dumps({"results": []}), encoding="utf-8")
    with pytest.raises(SystemExit, match="no rows to render"):
        cli_report.load_rows(path)


def test_load_rows_rejects_missing_array_key(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"title": "No rows"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="must contain rows"):
        cli_report.load_rows(path)


def test_load_rows_rejects_malformed_json(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(SystemExit, match="invalid JSON"):
        cli_report.load_rows(path)


def test_load_rows_rejects_scalar_row(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"results": ["nope"]}), encoding="utf-8")
    with pytest.raises(SystemExit, match="must be an object"):
        cli_report.load_rows(path)


def test_normalize_rejects_unknown_status() -> None:
    with pytest.raises(SystemExit, match="unknown status"):
        cli_report.normalize({"status": "weird"})


def test_filter_and_summarize_rows() -> None:
    rows = [
        cli_report.normalize({"status": "pass", "lot_id": "LOT-1", "check": "thickness"}),
        cli_report.normalize({"status": "fail", "lot_id": "LOT-2", "check": "resistance"}),
        cli_report.normalize({"status": "ok", "lot_id": "LOT-2", "check": "visual"}),
    ]
    filtered = cli_report.filter_rows(rows, statuses=["fail"], lot="lot-2")
    assert len(filtered) == 1
    assert filtered[0]["check"] == "resistance"
    counts = cli_report.summarize_rows(rows)
    assert counts == {"pass": 2, "fail": 1, "hold": 0, "skip": 0, "total": 3}


def test_summary_includes_skip_count(capsys) -> None:
    rows = [
        cli_report.normalize({"status": "pass"}),
        cli_report.normalize({"status": "skip"}),
    ]
    cli_report.summary(False, rows)
    output = capsys.readouterr().out
    assert "skip=1" in output


def test_main_title_override(tmp_path: Path, capsys) -> None:
    path = tmp_path / "rows.json"
    path.write_text(
        json.dumps(
            {
                "title": "File title",
                "results": [{"status": "pass", "lot_id": "L1", "check": "x"}],
            }
        ),
        encoding="utf-8",
    )
    assert (
        cli_report.main(
            ["-f", str(path), "--title", "CLI override", "--no-progress", "--no-color"]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "CLI override" in output
    assert "File title" not in output


def test_main_filters_and_summary_only(tmp_path: Path, capsys) -> None:
    path = tmp_path / "rows.json"
    path.write_text(
        json.dumps(
            {
                "results": [
                    {"status": "pass", "lot_id": "LOT-1", "check": "thickness"},
                    {"status": "fail", "lot_id": "LOT-2", "check": "resistance"},
                ]
            }
        ),
        encoding="utf-8",
    )
    code = cli_report.main(
        [
            "-f",
            str(path),
            "--status",
            "fail",
            "--lot",
            "LOT-2",
            "--summary-only",
            "--no-progress",
            "--no-color",
        ]
    )
    assert code == 1
    output = capsys.readouterr().out
    assert "LOT" not in output
    assert "fail=1" in output


def test_main_no_match_filter(tmp_path: Path) -> None:
    path = tmp_path / "rows.json"
    path.write_text(
        json.dumps({"results": [{"status": "pass", "lot_id": "L1", "check": "x"}]}),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="no rows matched"):
        cli_report.main(["-f", str(path), "--status", "fail", "--no-progress", "--no-color"])


def test_sort_rows_by_status_severity() -> None:
    rows = [
        cli_report.normalize({"status": "pass", "lot_id": "A", "check": "z"}),
        cli_report.normalize({"status": "fail", "lot_id": "B", "check": "y"}),
        cli_report.normalize({"status": "hold", "lot_id": "C", "check": "x"}),
    ]
    ordered = cli_report.sort_rows(rows, "status")
    assert [row["status"] for row in ordered] == ["fail", "hold", "pass"]
    by_check = cli_report.sort_rows(rows, "check", reverse=True)
    assert [row["check"] for row in by_check] == ["z", "y", "x"]
    with pytest.raises(SystemExit, match="unknown --sort"):
        cli_report.sort_rows(rows, "bogus")


def test_limit_rows_rejects_negative() -> None:
    rows = [cli_report.normalize({"status": "pass", "lot_id": "A"})]
    assert len(cli_report.limit_rows(rows, 1)) == 1
    assert cli_report.limit_rows(rows, None) is rows
    with pytest.raises(SystemExit, match="non-negative"):
        cli_report.limit_rows(rows, -1)


def test_main_sort_limit_and_json_summary(tmp_path: Path, capsys) -> None:
    path = tmp_path / "rows.json"
    path.write_text(
        json.dumps(
            {
                "title": "Shift A",
                "results": [
                    {"status": "pass", "lot_id": "LOT-2", "check": "visual"},
                    {"status": "fail", "lot_id": "LOT-1", "check": "thickness"},
                    {"status": "hold", "lot_id": "LOT-3", "check": "torque"},
                ],
            }
        ),
        encoding="utf-8",
    )
    code = cli_report.main(
        [
            "-f",
            str(path),
            "--sort",
            "status",
            "--limit",
            "2",
            "--json-summary",
            "--no-progress",
            "--no-color",
        ]
    )
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["title"] == "Shift A"
    assert payload["counts"]["total"] == 2
    assert [row["status"] for row in payload["rows"]] == ["fail", "hold"]


def test_main_limit_zero_exits(tmp_path: Path) -> None:
    path = tmp_path / "rows.json"
    path.write_text(
        json.dumps({"results": [{"status": "pass", "lot_id": "L1", "check": "x"}]}),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="no rows left after applying --limit"):
        cli_report.main(["-f", str(path), "--limit", "0", "--no-progress", "--no-color"])


def test_write_csv_and_main_csv_export(tmp_path: Path) -> None:
    rows = [
        cli_report.normalize(
            {
                "status": "fail",
                "lot_id": "LOT-9",
                "check": "torque",
                "value": "1",
                "limit": "0-2",
                "note": "ncr",
            }
        )
    ]
    out = tmp_path / "rows.csv"
    cli_report.write_csv(rows, out)
    text = out.read_text(encoding="utf-8")
    assert text.splitlines()[0] == "lot_id,check,status,value,limit,note"
    assert "LOT-9,torque,fail,1,0-2,ncr" in text

    src = tmp_path / "rows.json"
    src.write_text(
        json.dumps({"results": [{"status": "pass", "lot_id": "L1", "check": "x", "note": "ok"}]}),
        encoding="utf-8",
    )
    dest = tmp_path / "export.csv"
    assert cli_report.main(["-f", str(src), "--csv", str(dest), "--no-color"]) == 0
    exported = dest.read_text(encoding="utf-8")
    assert "L1,x,pass,,,ok" in exported


def test_col_width_clips_table_cells(tmp_path: Path, capsys) -> None:
    path = tmp_path / "rows.json"
    path.write_text(
        json.dumps(
            {
                "results": [
                    {
                        "status": "pass",
                        "lot_id": "LOT-VERY-LONG-ID",
                        "check": "thickness_measurement_um",
                        "note": "well within the acceptance band today",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    assert cli_report.main(["-f", str(path), "--col-width", "8", "--no-color"]) == 0
    output = capsys.readouterr().out
    assert "LOT-V..." in output
    assert "thick..." in output
    assert "well ..." in output


def test_progress_disabled_by_default(tmp_path: Path, capsys, monkeypatch) -> None:
    path = tmp_path / "rows.json"
    path.write_text(
        json.dumps({"results": [{"status": "pass", "lot_id": "L1", "check": "x"}]}),
        encoding="utf-8",
    )
    called = {"n": 0}

    def fake_animate(enabled: bool, steps: int = 12) -> None:
        called["n"] += 1

    monkeypatch.setattr(cli_report, "animate_progress", fake_animate)
    assert cli_report.main(["-f", str(path), "--no-color"]) == 0
    assert called["n"] == 0
    assert cli_report.main(["-f", str(path), "--progress", "--no-color"]) == 0
    assert called["n"] == 1
    assert "PASS" in capsys.readouterr().out


def test_validation_harden_rejects_bad_inputs(tmp_path: Path) -> None:
    empty = tmp_path / "empty.json"
    empty.write_text(" \n", encoding="utf-8")
    with pytest.raises(SystemExit, match="file is empty"):
        cli_report.load_rows(empty)

    blank_status = tmp_path / "blank.json"
    blank_status.write_text(
        json.dumps({"results": [{"status": "  ", "lot_id": "L1"}]}),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="status must not be blank"):
        cli_report.main(["-f", str(blank_status), "--no-color"])

    empty_obj = tmp_path / "empty-row.json"
    empty_obj.write_text(json.dumps({"results": [{}]}), encoding="utf-8")
    with pytest.raises(SystemExit, match="must not be empty"):
        cli_report.load_rows(empty_obj)

    path = tmp_path / "ok.json"
    path.write_text(
        json.dumps({"results": [{"status": "pass", "lot_id": "L1", "check": "x"}]}),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="--desc requires --sort"):
        cli_report.main(["-f", str(path), "--desc", "--no-color"])
    with pytest.raises(SystemExit, match="empty --status"):
        cli_report.main(["-f", str(path), "--status", "  ", "--no-color"])
    with pytest.raises(SystemExit):
        cli_report.main(["-f", str(path), "--col-width", "2", "--no-color"])

    bom = tmp_path / "bom.json"
    bom.write_text(
        "\ufeff" + json.dumps({"results": [{"status": "pass", "lot_id": "L1", "check": "x"}]}),
        encoding="utf-8",
    )
    title, rows = cli_report.load_rows(bom)
    assert title == ""
    assert len(rows) == 1
