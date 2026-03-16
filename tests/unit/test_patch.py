from forge.patcher.patch import Patch, PatchKind, FixStrategy


def test_patch_creation():
    p = Patch(
        file="test.py",
        line_start=5,
        line_end=5,
        old_code="except:",
        new_code="except Exception:",
        rule_id="FORGE-R001",
        description="Bare except",
    )
    assert p.file == "test.py"
    assert p.rule_id == "FORGE-R001"


def test_patch_unified_diff():
    p = Patch(
        file="test.py",
        line_start=5,
        line_end=5,
        old_code="except:",
        new_code="except Exception:",
        rule_id="FORGE-R001",
        description="Bare except",
    )
    diff = p.unified_diff()
    assert "-except:" in diff
    assert "+except Exception:" in diff
    assert "--- test.py" in diff


def test_patch_kind_default():
    p = Patch(
        file="a.py", line_start=1, line_end=1,
        old_code="x", new_code="y",
        rule_id="R1", description="test",
    )
    assert p.kind == PatchKind.STYLE
    assert p.strategy == FixStrategy.RULE_BASED
    assert p.confidence == 0.9
