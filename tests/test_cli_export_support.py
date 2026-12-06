"""Verify CLI export prints Ko-fi support line only when files were saved."""

from types import SimpleNamespace

from click.testing import CliRunner

from openshelf import cli
from openshelf.manifest import BookEntry, Manifest


def _setup_cli_env(tmp_path, monkeypatch, done_count: int):
    manifest_path = tmp_path / "manifest.json"
    m = Manifest(manifest_path)
    m.upsert(BookEntry(volume_id="v1", title="Book 1"))
    m.save()

    cfg = SimpleNamespace(
        manifest_path=manifest_path,
        prefer_format="epub",
        include_acsm=True,
        output_dir=tmp_path,
        acsm_valid_days=30,
    )
    monkeypatch.setattr(cli, "load_config", lambda _p=None: cfg)
    monkeypatch.setattr(
        cli.service,
        "export",
        lambda *a, **kw: SimpleNamespace(done=done_count, skipped=0, failed=0),
    )


def test_export_prints_support_line_when_files_saved(tmp_path, monkeypatch):
    _setup_cli_env(tmp_path, monkeypatch, done_count=3)
    res = CliRunner().invoke(cli.main, ["export"])
    assert res.exit_code == 0, res.output
    assert "Done. Saved 3 files. Support: https://ko-fi.com/SanHsien" in res.output


def test_export_omits_support_line_when_zero_saved(tmp_path, monkeypatch):
    _setup_cli_env(tmp_path, monkeypatch, done_count=0)
    res = CliRunner().invoke(cli.main, ["export"])
    assert res.exit_code == 0, res.output
    assert "ko-fi.com" not in res.output
