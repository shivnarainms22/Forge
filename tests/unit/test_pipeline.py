from forge.pipeline import Pipeline


def test_pipeline_returns_report(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    pipeline = Pipeline()
    result = pipeline.run(path)
    assert isinstance(result.report, str)
    assert "Forge Verification Report" in result.report
    assert "merge_sort" in result.report
    assert "add" in result.report


def test_pipeline_detects_pure_functions(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    pipeline = Pipeline()
    result = pipeline.run(path)
    assert "pure" in result.report.lower()


def test_pipeline_on_impure_file(fixtures_dir):
    path = fixtures_dir / "python" / "impure_functions.py"
    pipeline = Pipeline()
    result = pipeline.run(path)
    assert isinstance(result.report, str)
    assert "side effecting" in result.report.lower()


def test_pipeline_on_mixed_file(fixtures_dir):
    path = fixtures_dir / "python" / "mixed_file.py"
    pipeline = Pipeline()
    result = pipeline.run(path)
    assert "double" in result.report
    assert "max_of_three" in result.report


def test_pipeline_finds_patches(fixtures_dir):
    path = fixtures_dir / "python" / "fixable_code.py"
    pipeline = Pipeline()
    result = pipeline.run(path)
    assert len(result.patches) > 0
    assert "Proposed Fixes" in result.report


def test_pipeline_dry_run(fixtures_dir):
    path = fixtures_dir / "python" / "fixable_code.py"
    pipeline = Pipeline()
    result = pipeline.run(path, dry_run=True)
    assert len(result.apply_results) > 0
    assert all(not r.applied for r in result.apply_results)


def test_pipeline_directory(fixtures_dir):
    pipeline = Pipeline()
    result = pipeline.run(fixtures_dir / "python")
    assert "pure_functions" in result.report or "add" in result.report


def test_pipeline_numpy_functions(fixtures_dir):
    """Pipeline should verify numpy functions with array strategies."""
    path = fixtures_dir / "python" / "numpy_functions.py"
    pipeline = Pipeline()
    result = pipeline.run(path)
    assert "lrelu" in result.report
    assert "sigmoid" in result.report
    # Pure numpy functions should have properties checked
    assert "PASSED" in result.report


def test_pipeline_skips_llm_when_no_key(fixtures_dir):
    """Pipeline should run without LLM when no API key is set."""
    path = fixtures_dir / "python" / "pure_functions.py"
    pipeline = Pipeline()
    result = pipeline.run(path)
    assert isinstance(result.report, str)


def test_pipeline_respects_no_llm_flag(fixtures_dir):
    """Pipeline should skip LLM fixes when no_llm=True."""
    path = fixtures_dir / "python" / "pure_functions.py"
    pipeline = Pipeline()
    result = pipeline.run(path, no_llm=True)
    assert isinstance(result.report, str)
