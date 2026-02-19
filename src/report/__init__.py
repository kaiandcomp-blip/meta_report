"""Report generation package for Meta Ads reporting system."""

from src.report.pdf_generator import PDFReportGenerator
from src.report.templates import (
    REPORT_TITLE,
    WEEKLY_SUBTITLE,
    MONTHLY_SUBTITLE,
    EXECUTIVE_SUMMARY_TITLE,
    DAILY_TREND_TITLE,
    CAMPAIGN_PERF_TITLE,
    INSIGHTS_TITLE,
    KPI_HEADERS,
    CAMPAIGN_HEADERS,
)

__all__ = [
    "PDFReportGenerator",
    "REPORT_TITLE",
    "WEEKLY_SUBTITLE",
    "MONTHLY_SUBTITLE",
    "EXECUTIVE_SUMMARY_TITLE",
    "DAILY_TREND_TITLE",
    "CAMPAIGN_PERF_TITLE",
    "INSIGHTS_TITLE",
    "KPI_HEADERS",
    "CAMPAIGN_HEADERS",
]
