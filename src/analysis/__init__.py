"""Analysis package for Meta Ads reporting.

Public API:
    MetricsCalculator - Core KPI computation and insight generation.
    charts           - Plotly chart generators (imported as submodule).
"""

from src.analysis.metrics import MetricsCalculator
from src.analysis import charts

__all__ = [
    "MetricsCalculator",
    "charts",
]
