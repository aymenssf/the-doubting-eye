from pathlib import Path

import pytest

from app.vision.data import rows


@pytest.mark.skipif(not Path("data/audit.json").exists(), reason="KSDD2 not installed")
def test_real_splits():
    sets = [rows(s) for s in ("train", "val", "cal", "test")]
    for field in ("group", "sha256"):
        groups = [{r[field] for r in s} for s in sets]
        for i, g in enumerate(groups):
            for h in groups[i + 1 :]:
                assert not g & h
    cases = rows("cases")
    assert len({c["group"] for c in cases}) == 140
    assert sum(bool(c["stress"]) for c in cases) == 20
    assert all(c["sha256"] in groups[-1] for c in cases)
