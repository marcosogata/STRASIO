import pytest

from strasio.core.report import Check, Report


def _check(name, ratio):
    return Check(name=name, clause="", ratio=ratio)


def test_the_limit_is_exactly_one():
    assert _check("a", 1.0).passes
    assert not _check("a", 1.0001).passes


def test_one_failed_check_rejects_the_member():
    report = Report((_check("a", 0.2), _check("b", 1.01), _check("c", 0.9)), ("x",))
    assert not report.passes
    assert report.governing.name == "b"
    assert report["c"].ratio == 0.9
    with pytest.raises(KeyError):
        report["d"]


def test_an_empty_report_never_passes():
    with pytest.raises(ValueError, match="at least one check"):
        Report((), ())
