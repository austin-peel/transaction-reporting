"""
Test script for suspicious transactions report generation.

Run this script to test the report generation with sample data.

Usage:
    python test_report_generation.py
"""

import sys
from pathlib import Path

# Add module to path
sys.path.insert(0, str(Path(__file__).parent))

from suspicious_transactions_report import (
    ReportConfig,
    SuspiciousTransactionsReportWorkflow,
    generate_suspicious_transactions_report,
    MODULE_DIR
)


def test_with_sample_data():
    """Test report generation with sample data files."""

    sample_dir = Path(__file__).parent / "sample_data"
    screening_path = sample_dir / "screening_summary.csv"
    transactions_path = sample_dir / "suspicious_transactions.csv"

    # Verify sample files exist
    if not screening_path.exists():
        print(f"ERROR: Screening data not found at {screening_path}")
        return False

    if not transactions_path.exists():
        print(f"ERROR: Transactions data not found at {transactions_path}")
        return False

    print("Sample data files found.")
    print(f"  - Screening: {screening_path}")
    print(f"  - Transactions: {transactions_path}")

    # Generate report
    try:
        output_path = generate_suspicious_transactions_report(
            screening_data_path=screening_path,
            transactions_data_path=transactions_path,
            output_dir="outputs",
            client_name="Test Client",
            project_id="TEST-001",
            use_ai=False,  # Set to True if you have an API key
            top_transactions_count=15,
            risk_score_threshold=33.0
        )

        print(f"\nSUCCESS: Report generated at {output_path}")
        return True

    except Exception as e:
        print(f"\nERROR: Report generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_config_creation():
    """Test ReportConfig creation and validation."""

    print("\nTesting ReportConfig creation...")

    config = ReportConfig(
        screening_data_path="sample_data/screening_summary.csv",
        transactions_data_path="sample_data/suspicious_transactions.csv",
        report_title="Test Suspicious Transactions Report",
        client_name="Acme Corp",
        project_id="ACME-2024-001",
        output_dir="outputs/test",
        use_ai=False
    )

    print(f"  - Output path: {config.output_path}")
    print(f"  - Template path: {config.template_path}")
    print(f"  - Fonts dir: {config.fonts_dir}")
    print("  - Config created successfully!")

    return True


def test_module_imports():
    """Test that all module components can be imported."""

    print("\nTesting module imports...")

    try:
        from suspicious_transactions_report import (
            ReportConfig,
            DataLoader,
            StatisticsCalculator,
            SuspiciousTransactionsAIWriter,
            ReportVisualizations,
            ReportGenerator,
            SuspiciousTransactionsReportWorkflow
        )
        print("  - All components imported successfully!")
        return True

    except ImportError as e:
        print(f"  - Import error: {e}")
        return False


def test_local_assets():
    """Test that all local assets exist."""

    print("\nTesting local assets...")

    module_dir = Path(__file__).parent

    assets = [
        ("Template", module_dir / "templates" / "template.docx"),
        ("Font", module_dir / "fonts" / "muli.ttf"),
        ("Chart module", module_dir / "charts" / "chart_module.py"),
    ]

    all_exist = True
    for name, path in assets:
        if path.exists():
            print(f"  - {name}: OK ({path.stat().st_size / 1024:.1f} KB)")
        else:
            print(f"  - {name}: MISSING ({path})")
            all_exist = False

    return all_exist


if __name__ == "__main__":
    print("=" * 60)
    print("SUSPICIOUS TRANSACTIONS REPORT - TEST SUITE")
    print("=" * 60)

    # Run tests
    results = []

    results.append(("Module imports", test_module_imports()))
    results.append(("Local assets", test_local_assets()))
    results.append(("Config creation", test_config_creation()))
    results.append(("Sample data generation", test_with_sample_data()))

    # Summary
    print("\n" + "=" * 60)
    print("TEST RESULTS")
    print("=" * 60)

    for test_name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"  {test_name}: {status}")

    total_passed = sum(1 for _, passed in results if passed)
    print(f"\nTotal: {total_passed}/{len(results)} tests passed")

    # Exit with appropriate code
    sys.exit(0 if total_passed == len(results) else 1)
