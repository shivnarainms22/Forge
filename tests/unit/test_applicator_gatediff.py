import tempfile
from collections import Counter
from pathlib import Path

from forge.patcher.applicator import PatchApplicator
from forge.patcher.patch import Patch, PatchKind
from forge.safety.gate_runner import DiagnosticSet


def _write(code):
    f = Path(tempfile.mkdtemp()) / "m.py"
    f.write_text(code)
    return f


def test_fix_applies_despite_unrelated_preexisting_error():
    # pre-existing F841 (unused `dead`) is unrelated to the secret fix
    code = (
        "import os\n\n\n"
        "def f():\n    dead = 1\n    return 2\n\n\n"
        'TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"\n'
    )
    f = _write(code)
    p = Patch(
        file=str(f), line_start=9, line_end=9,
        old_code='TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"',
        new_code='TOKEN = os.environ["TOKEN"]  # FORGE',
        rule_id="FORGE-R006", description="secret", kind=PatchKind.SECURITY,
        confidence=0.85, auto_fixable=True,
    )
    [res] = PatchApplicator().apply_with_gates([p])
    assert res.applied is True
    assert 'os.environ["TOKEN"]' in f.read_text()


def test_patch_introducing_new_error_is_rolled_back():
    code = "def f():\n    return 1\n"
    f = _write(code)
    p = Patch(
        file=str(f), line_start=2, line_end=2,
        old_code="    return 1", new_code="    return undefined_name",
        rule_id="FORGE-RTEST", description="bad", kind=PatchKind.CORRECTNESS,
        confidence=0.9, auto_fixable=True,
    )
    [res] = PatchApplicator().apply_with_gates([p])
    assert res.applied is False
    assert f.read_text() == code  # rolled back


def test_independent_rules_are_decoupled():
    # one rule introduces an error; a different rule's clean fix still applies
    code = "X = 1\nY = 1\n"
    f = _write(code)
    good = Patch(file=str(f), line_start=1, line_end=1, old_code="X = 1", new_code="X = 2",
                 rule_id="FORGE-RGOOD", description="g", auto_fixable=True)
    bad = Patch(file=str(f), line_start=2, line_end=2, old_code="Y = 1",
                new_code="Y = undefined_name", rule_id="FORGE-RBAD", description="b",
                auto_fixable=True)
    results = {r.patch.rule_id: r for r in PatchApplicator().apply_with_gates([good, bad])}
    assert results["FORGE-RGOOD"].applied is True
    assert results["FORGE-RBAD"].applied is False
    out = f.read_text()
    assert "X = 2" in out and "undefined_name" not in out


def test_inconclusive_gate_rolls_back(monkeypatch):
    code = "x = 1\n"
    f = _write(code)
    p = Patch(
        file=str(f), line_start=1, line_end=1, old_code="x = 1", new_code="x = 2",
        rule_id="R", description="d", auto_fixable=True,
    )
    app = PatchApplicator()
    monkeypatch.setattr(
        app._gate_runner, "diagnostics",
        lambda path: DiagnosticSet(counts=Counter(), inconclusive=True),
    )
    [res] = app.apply_with_gates([p])
    assert res.applied is False
    assert "inconclusive" in res.message.lower()
    assert f.read_text() == code
