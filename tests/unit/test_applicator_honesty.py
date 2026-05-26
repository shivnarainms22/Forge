import tempfile
from pathlib import Path

from forge.patcher.applicator import PatchApplicator
from forge.patcher.patch import Patch, PatchKind


def _write(code):
    d = tempfile.mkdtemp()
    f = Path(d) / "m.py"
    f.write_text(code)
    return f


def test_detect_only_patch_is_flagged_not_applied():
    f = _write("def f(a, b):\n    return a / b\n")
    p = Patch(file=str(f), line_start=2, line_end=2,
              old_code="    return a / b", new_code="    return a / b",
              rule_id="FORGE-R004", description="div", kind=PatchKind.CORRECTNESS,
              confidence=0.7, auto_fixable=False)
    [res] = PatchApplicator().apply_with_gates([p])
    assert res.applied is False
    assert "manual" in res.message.lower()
    assert f.read_text() == "def f(a, b):\n    return a / b\n"


def test_auto_fixable_noop_is_reported_as_rule_error():
    f = _write("x = 1\n")
    p = Patch(file=str(f), line_start=1, line_end=1,
              old_code="x = 1", new_code="x = 1",
              rule_id="FORGE-RXXX", description="noop", kind=PatchKind.STYLE,
              confidence=0.9, auto_fixable=True)
    [res] = PatchApplicator().apply_with_gates([p])
    assert res.applied is False
    assert "no-op" in res.message.lower()
