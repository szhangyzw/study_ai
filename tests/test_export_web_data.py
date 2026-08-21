import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_export_creates_browser_data_with_real_adjudication_totals():
    workbook = ROOT / "初三化学学习档案_暑假化学.xlsx"
    if not workbook.exists():
        pytest.skip("personal workbook is intentionally absent from the public repository")
    output = ROOT / "web_data" / "chemistry_data.json"
    if output.exists():
        output.unlink()

    result = subprocess.run(
        [sys.executable, "export_web_data.py"], cwd=ROOT, capture_output=True, text=True
    )

    assert result.returncode == 0, result.stderr
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["summary"]["total"] == 342
    assert data["summary"]["wrong"] == 56
    assert data["summary"]["blank"] == 38
    assert data["summary"]["uncertain"] == 17
    assert len(data["error_cards"]) >= 20
    assert len(data["tasks"]) >= 3
    assert {"id", "module", "point", "student", "key", "cause"} <= set(data["error_cards"][0])
    assert {"id", "type", "point", "instruction"} <= set(data["tasks"][0])
