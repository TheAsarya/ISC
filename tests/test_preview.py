"""Read-only CLI reports structural validity separately from integrity/readiness."""

import json
from pathlib import Path

import pytest

from isc.services.contracts import load_document
from isc.services.preview import main


@pytest.mark.parametrize("mode,exit_code", [("wip", None), ("integrity", 2), ("structure", 1)])
def test_preview_validation_layers(tmp_path, monkeypatch, capsys, mode, exit_code):
    data = load_document(Path(__file__).resolve().parents[1] / "examples/example_project_01.json")
    if mode == "wip":
        data["sets"][0]["fields"].pop("name")
    elif mode == "integrity":
        data["sets"][0]["assignments"][0]["asset_id"] = "unknown"
    else:
        data["sets"][0].pop("display_name")
    path = tmp_path / "input.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["isc-preview", str(path)])
    if exit_code is None:
        main()
    else:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == exit_code
    captured = capsys.readouterr()
    if mode == "structure":
        assert "Structural validation: FAILED" in captured.err
        assert "display_name" in captured.err
    else:
        assert "Structural validation: passed" in captured.out
        assert "source" in captured.out.lower()
        assert "unresolved_extension" in captured.out
        assert ("Semantic integrity: FAILED" in captured.out) == (mode == "integrity")
    # The demonstration never rewrites the input as a side effect of reporting.
    assert json.loads(path.read_text(encoding="utf-8")) == data
