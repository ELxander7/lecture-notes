"""Smoke-тесты каркаса проекта."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_architecture_doc_exists() -> None:
    doc = ROOT / "ARCHITECTURE.md"
    assert doc.is_file()
    assert "```mermaid" in doc.read_text(encoding="utf-8")


def test_terraform_dir_exists() -> None:
    assert (ROOT / "terraform").is_dir()
