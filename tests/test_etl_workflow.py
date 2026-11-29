"""Regression checks for offline builds and review decision isolation."""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_all  # noqa: E402
import make_review_page  # noqa: E402


@pytest.mark.parametrize("args, expected", [
    ([], ["tables", "figures"]),
    (["--no-figures"], ["tables"]),
    (["--rebuild-quality"], ["quality", "tables", "figures"]),
    (["--rebuild-quality", "--no-figures"], ["quality", "tables"]),
])
def test_build_uses_frozen_labels_unless_regeneration_is_requested(monkeypatch, args, expected):
    calls = []
    steps = {name: (name, lambda argv, name=name: calls.append(name) or 0)
             for name in ("quality", "tables", "figures")}
    monkeypatch.setattr(build_all, "STEPS", steps)
    assert build_all.main(args) == 0
    assert calls == expected


def test_build_stops_when_requested_quality_regeneration_fails(monkeypatch):
    calls = []
    monkeypatch.setattr(build_all, "STEPS", {
        "quality": ("quality", lambda argv: calls.append("quality") or 1),
        "tables": ("tables", lambda argv: calls.append("tables") or 0),
    })
    assert build_all.main(["--rebuild-quality", "--no-figures"]) == 1
    assert calls == ["quality"]


def test_review_storage_key_tracks_ordered_item_identities():
    items = [
        {"reason": "label_check", "camera_id": 11, "time": "2026-08-25 09:00",
         "path": "11/a.jpg", "img": "first encoding"},
        {"reason": "exclusion_impact", "camera_id": 12, "time": "2026-08-25 10:00",
         "path": "12/b.jpg", "img": "second encoding"},
    ]

    def key(rows):
        return re.search(r'const KEY = "([^"]+)";', make_review_page._page(rows)).group(1)

    original = key(items)
    assert key([dict(item) for item in items]) == original
    assert key([dict(items[0], img="new encoding"), items[1]]) == original
    assert key(items[:1]) != original
    assert key(items[::-1]) != original
    for field, value in {"reason": "extreme_mean", "camera_id": 99,
                         "time": "2026-08-26 09:00", "path": "11/c.jpg"}.items():
        assert key([dict(items[0], **{field: value}), items[1]]) != original
