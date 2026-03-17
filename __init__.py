"""
Suspicious Transactions Report Generator

A self-contained module for generating compliance reports from
address screening and suspicious transaction data.
"""

from .suspicious_transactions_report import (
    ReportConfig,
    DataLoader,
    StatisticsCalculator,
    SuspiciousTransactionsAIWriter,
    ReportVisualizations,
    ReportGenerator,
    SuspiciousTransactionsReportWorkflow,
    generate_suspicious_transactions_report,
)

__version__ = "1.0.0"
__all__ = [
    "ReportConfig",
    "DataLoader",
    "StatisticsCalculator",
    "SuspiciousTransactionsAIWriter",
    "ReportVisualizations",
    "ReportGenerator",
    "SuspiciousTransactionsReportWorkflow",
    "generate_suspicious_transactions_report",
]
