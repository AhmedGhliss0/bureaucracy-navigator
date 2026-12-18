"""Smoke test so the pipeline is green from the first commit. Replaced by real tests at step 3."""

from navigator import __version__


def test_package_exposes_a_version() -> None:
    assert __version__ == "0.1.0"
