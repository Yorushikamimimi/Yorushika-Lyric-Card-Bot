import os
import time
from collections import namedtuple

import pytest

import space_budget as budget


def test_counts_allocated_blocks_once_and_keeps_paths(tmp_path):
    group = tmp_path / "素材"
    group.mkdir()
    item = group / "一.png"
    item.write_bytes(b"123")
    os.link(item, group / "硬链.png")
    (tmp_path / "循环").symlink_to(tmp_path)
    total, week, additions = budget.measure(tmp_path, 1)
    assert total == week == item.stat().st_blocks * 512
    assert additions == {"素材": total}
    assert budget.measure(tmp_path, time.time() + 3600)[2] == {}
    assert item.read_bytes() == b"123" and item.stat().st_nlink == 2


def test_reuse_ignores_self_links_and_same_size_wrong_content(tmp_path):
    original = tmp_path / "original.png"
    copy = tmp_path / "copy.png"
    original.write_bytes(b"abc")
    copy.write_bytes(b"abc")
    (tmp_path / "another.png").write_bytes(b"xyz")
    (tmp_path / "link.png").symlink_to(original)
    assert list(budget.matches(tmp_path, original)) == [str(copy)]
    with pytest.raises(ValueError):
        list(budget.matches(tmp_path, tmp_path / "link.png"))


def test_peak_includes_scratch_and_block_rounding():
    assert budget.estimate(.001, 2, 1, 4096) == 1008192
    for invalid in [(0, 1, 1), (1, 0, 0), (1, 1, -1), (float("nan"), 1, 0)]:
        with pytest.raises(ValueError):
            budget.estimate(*invalid, 4096)


def test_space_shortfall_stops_plan(tmp_path, monkeypatch, capsys):
    usage = namedtuple("Usage", "free")
    monkeypatch.setattr(budget.shutil, "disk_usage", lambda _: usage(3_000_000))
    assert budget.main("plan --unit-mb 1 --count 2 --extra-mb 2".split(), tmp_path) == 2
    assert "停止批量" in capsys.readouterr().out


def test_before_after_threshold_and_no_persistence(tmp_path, capsys):
    assert budget.main("plan --unit-mb 5 --count 2 --extra-mb 10".split(), tmp_path) == 0
    args = capsys.readouterr().out.split("space_budget.py ")[1].splitlines()[0].split()
    assert not list(tmp_path.iterdir())
    item = tmp_path / "frame.png"
    item.write_bytes(b"x" * 2_000_000)
    assert budget.main(args, tmp_path) == 0
    assert "净变化 +0.002" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == [item]
    with pytest.raises(SystemExit):
        budget.main(["report", "--since", "1", "-4"], tmp_path)


def test_warn_on_peak_or_week(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(budget, "measure", lambda *_: (6*budget.GB, 6*budget.GB, budget.Counter()))
    assert budget.main(["report"], tmp_path) == 0
    assert "提醒本人" in capsys.readouterr().out
    monkeypatch.setattr(budget, "measure", lambda *_: (0, 0, budget.Counter()))
    budget.main("plan --unit-mb 100 --count 21 --extra-mb 0".split(), tmp_path)
    assert "提醒本人" in capsys.readouterr().out
