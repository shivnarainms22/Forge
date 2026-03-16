from pathlib import Path

from forge.fixers.rule_engine import RuleEngine
from forge.patcher.applicator import PatchApplicator
from forge.patcher.patch import Patch, PatchKind


def test_apply_dry_run(fixtures_dir):
    engine = RuleEngine()
    patches = engine.scan(fixtures_dir / "python" / "fixable_code.py")
    applicator = PatchApplicator()
    results = applicator.apply_with_gates(patches, dry_run=True)
    # All should be "not applied" in dry run
    assert all(not r.applied for r in results)
    assert all("Dry run" in r.message for r in results)


def test_apply_bare_except_fix(tmp_path):
    code = '''def foo():
    try:
        return 1 / 0
    except:
        return 0
'''
    f = tmp_path / "test_fix.py"
    f.write_text(code)

    engine = RuleEngine()
    patches = engine.scan(f)
    assert len(patches) == 1

    applicator = PatchApplicator()
    results = applicator.apply_with_gates(patches)

    # Check the fix was applied
    fixed = f.read_text()
    assert "except Exception:" in fixed
    assert "except:" not in fixed.replace("except Exception:", "")


def test_preview_patches():
    patches = [
        Patch(
            file="test.py", line_start=5, line_end=5,
            old_code="except:", new_code="except Exception:",
            rule_id="FORGE-R002", description="Bare except",
        ),
    ]
    applicator = PatchApplicator()
    preview = applicator.preview_patches(patches)
    assert "FORGE-R002" in preview
    assert "except:" in preview
    assert "except Exception:" in preview


def test_preview_empty():
    applicator = PatchApplicator()
    preview = applicator.preview_patches([])
    assert "No patches" in preview
