import importlib
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator


def test_import_package() -> None:
    assert importlib.import_module("tcaqa").__name__ == "tcaqa"


def test_cli_help(capsys: pytest.CaptureFixture[str]) -> None:
    from tcaqa.cli import main

    with pytest.raises(SystemExit) as result:
        main(["--help"])

    assert result.value.code == 0
    output = capsys.readouterr()
    assert "usage: tcaqa" in output.out
    assert "--config" in output.out
    assert output.err == ""


def test_cli_logs_startup_as_json(capsys: pytest.CaptureFixture[str]) -> None:
    from tcaqa.cli import main

    assert main([]) == 0

    output = capsys.readouterr()
    assert output.out == ""
    event = json.loads(output.err)
    assert event["logger"] == "tcaqa"
    assert event["level"] == "INFO"
    assert event["message"] == "Phase 01 foundation is ready"


def test_cli_applies_log_level(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from tcaqa.cli import main

    config = tmp_path / "quiet config.toml"
    config.write_text('log_level = "WARNING"\n', encoding="utf-8")

    assert main(["--config", str(config)]) == 0
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize(
    ("contents", "message"),
    [
        (None, "cannot read configuration"),
        (b"log_level =", "invalid TOML"),
        (b"\xff", "invalid TOML"),
        (b"log_level = 10", "log_level must be one of"),
        (b'log_level = "TRACE"', "log_level must be one of"),
        (b"quiet = true", "unknown configuration key"),
    ],
)
def test_cli_reports_config_error(
    contents: bytes | None,
    message: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from tcaqa.cli import main

    config = tmp_path / "config.toml"
    if contents is not None:
        config.write_bytes(contents)

    with pytest.raises(SystemExit) as result:
        main(["--config", str(config)])

    assert result.value.code == 2
    error = capsys.readouterr().err
    assert message in error
    assert "Traceback" not in error


def test_schema_definitions_are_valid() -> None:
    schema_dir = Path(__file__).resolve().parents[1] / "schemas"
    schemas = sorted(schema_dir.glob("*.schema.json"))
    assert schemas
    for schema in schemas:
        Draft202012Validator.check_schema(
            json.loads(schema.read_text(encoding="utf-8"))
        )
