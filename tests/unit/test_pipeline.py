from forge.pipeline import Pipeline


def test_pipeline_returns_report(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    pipeline = Pipeline()
    report = pipeline.run(path)
    assert isinstance(report, str)
    assert "Forge Verification Report" in report
    assert "merge_sort" in report
    assert "add" in report


def test_pipeline_detects_pure_functions(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    pipeline = Pipeline()
    report = pipeline.run(path)
    assert "pure" in report.lower()


def test_pipeline_on_impure_file(fixtures_dir):
    path = fixtures_dir / "python" / "impure_functions.py"
    pipeline = Pipeline()
    report = pipeline.run(path)
    assert isinstance(report, str)
    assert "side effecting" in report.lower()


def test_pipeline_on_mixed_file(fixtures_dir):
    path = fixtures_dir / "python" / "mixed_file.py"
    pipeline = Pipeline()
    report = pipeline.run(path)
    assert "double" in report
    assert "max_of_three" in report
