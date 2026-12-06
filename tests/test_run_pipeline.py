"""การเทียบเนื้อหาไฟล์ในขั้น drift ของ scripts/run_pipeline.py"""

import gzip
import io
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from run_pipeline import same_content  # noqa: E402


def _csv(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8")


def test_float_noise_in_last_digit_is_same_content():
    old = _csv(pd.DataFrame({"r": [0.3401081646887692]}))
    new = _csv(pd.DataFrame({"r": [0.34010816468876914]}))
    assert old != new
    assert same_content(Path("peaks.csv"), old, new)


def test_changed_number_is_detected():
    old = _csv(pd.DataFrame({"effect": [-4.67]}))
    new = _csv(pd.DataFrame({"effect": [-4.60]}))
    assert not same_content(Path("rain.csv"), old, new)


def test_gzip_timestamp_is_ignored():
    raw = _csv(pd.DataFrame({"a": [1, 2]}))
    old = gzip.compress(raw, mtime=1)
    new = gzip.compress(raw, mtime=2)
    assert old != new
    assert same_content(Path("x.csv.gz"), old, new)


def test_parquet_metadata_is_ignored():
    frame = pd.DataFrame({"a": [1, 2]})
    old, new = io.BytesIO(), io.BytesIO()
    frame.to_parquet(old)
    frame.to_parquet(new, compression="gzip")
    assert old.getvalue() != new.getvalue()
    assert same_content(Path("t.parquet"), old.getvalue(), new.getvalue())


def test_json_generated_at_is_ignored_but_values_are_not():
    old = json.dumps({"generatedAt": "a", "rho": 0.001}).encode()
    assert same_content(Path("d.json"), old, json.dumps({"generatedAt": "b", "rho": 0.001}).encode())
    assert not same_content(Path("d.json"), old, json.dumps({"generatedAt": "a", "rho": 0.002}).encode())


def test_unknown_file_type_compares_bytes():
    assert same_content(Path("a.txt"), b"x", b"x")
    assert not same_content(Path("a.txt"), b"x", b"y")
