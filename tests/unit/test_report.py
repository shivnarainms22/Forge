from forge.intent.property import FormalProperty, PropertyKind
from forge.utils.report import ReportGenerator, VerificationSummary, FunctionReport
from forge.verifier.orchestrator import VerificationResult, VerificationStatus
from forge.lang.uir import Purity


def test_report_contains_filename():
    gen = ReportGenerator()
    report = gen.generate(
        file_path="src/sort.py",
        function_reports=[],
        gate_summary={"type_check": "PASSED", "lint": "PASSED"},
    )
    assert "sort.py" in report


def test_report_contains_function():
    fn_report = FunctionReport(
        name="merge_sort",
        purity=Purity.PURE,
        properties_checked=1,
        properties_passed=1,
        results=[
            VerificationResult(
                status=VerificationStatus.PASSED,
                property=FormalProperty(
                    kind=PropertyKind.SORTED_OUTPUT,
                    description="output sorted",
                    function_name="merge_sort",
                ),
                examples_tested=500,
            )
        ],
    )
    gen = ReportGenerator()
    report = gen.generate(
        file_path="sort.py",
        function_reports=[fn_report],
        gate_summary={"type_check": "PASSED"},
    )
    assert "merge_sort" in report
    assert "PASSED" in report


def test_report_shows_failure():
    fn_report = FunctionReport(
        name="bad_sort",
        purity=Purity.PURE,
        properties_checked=1,
        properties_passed=0,
        results=[
            VerificationResult(
                status=VerificationStatus.FAILED,
                property=FormalProperty(
                    kind=PropertyKind.SORTED_OUTPUT,
                    description="output sorted",
                    function_name="bad_sort",
                ),
                counterexample="Input: [3, 1]",
            )
        ],
    )
    gen = ReportGenerator()
    report = gen.generate(
        file_path="sort.py",
        function_reports=[fn_report],
        gate_summary={},
    )
    assert "FAILED" in report
    assert "bad_sort" in report
    assert "[3, 1]" in report


def test_report_summary_stats():
    gen = ReportGenerator()
    summary = gen.compute_summary(
        total_functions=5,
        pure_functions=3,
        properties_checked=6,
        properties_passed=5,
    )
    assert summary.total_functions == 5
    assert summary.pure_functions == 3
    assert summary.confidence > 0


def test_report_distinguishes_fix_sources():
    from forge.patcher.patch import FixStrategy, Patch, PatchKind

    rule_patch = Patch(
        file="test.py", line_start=1, line_end=2,
        old_code="old", new_code="new",
        rule_id="FORGE-R001", description="rule fix",
        strategy=FixStrategy.RULE_BASED,
    )
    llm_patch = Patch(
        file="test.py", line_start=5, line_end=6,
        old_code="old2", new_code="new2",
        rule_id="LLM-claude-sonnet-4-6", description="LLM fix",
        strategy=FixStrategy.LLM_ASSISTED,
        confidence=0.7,
    )
    gen = ReportGenerator()
    report = gen.generate(
        file_path="test.py",
        function_reports=[],
        gate_summary={},
        patches=[rule_patch, llm_patch],
    )
    assert "Rule: FORGE-R001" in report
    assert "LLM: LLM-claude-sonnet-4-6" in report


def test_report_splits_fixes_from_findings():
    from forge.patcher.patch import Patch, PatchKind

    fix = Patch(
        file="test.py", line_start=1, line_end=1,
        old_code="x", new_code="y",
        rule_id="FORGE-R006", description="secret",
        kind=PatchKind.SECURITY, auto_fixable=True,
    )
    finding = Patch(
        file="test.py", line_start=3, line_end=3,
        old_code="z", new_code="z",
        rule_id="FORGE-R008", description="eval",
        kind=PatchKind.SECURITY, auto_fixable=False,
    )
    gen = ReportGenerator()
    report = gen.generate(
        file_path="test.py",
        function_reports=[],
        gate_summary={},
        patches=[fix, finding],
    )
    assert "## Proposed Fixes" in report
    assert "## Findings — Manual Review" in report
    # the eval finding must sit under findings, not proposed fixes
    assert report.index("FORGE-R006") < report.index("Findings — Manual Review")
    assert report.index("FORGE-R008") > report.index("Findings — Manual Review")
