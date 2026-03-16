from forge.fixers.rule_engine import RuleEngine


def test_engine_finds_issues(fixtures_dir):
    engine = RuleEngine()
    patches = engine.scan(fixtures_dir / "python" / "fixable_code.py")
    assert len(patches) > 0
    rule_ids = [p.rule_id for p in patches]
    assert any("mutable-default" in r for r in rule_ids)
    assert any("bare-except" in r for r in rule_ids)


def test_engine_on_clean_file(fixtures_dir):
    engine = RuleEngine()
    patches = engine.scan(fixtures_dir / "python" / "pure_functions.py")
    assert len(patches) == 0


def test_engine_scan_source():
    engine = RuleEngine()
    source = '''def foo(items=[]):
    try:
        pass
    except:
        pass
'''
    patches = engine.scan_source(source, "test.py")
    assert len(patches) == 2
