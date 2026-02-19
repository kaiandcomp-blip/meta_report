"""
Meta Ads API integration package.

Provides:
- MetaAdsClient: live connection to Meta Marketing API
- generate_mock_data: realistic mock data for offline testing
- COMMON_COLUMNS: canonical column schema shared by both
"""

from src.api.meta_client import MetaAdsClient, COMMON_COLUMNS
from src.api.mock_data import generate_mock_data

__all__ = [
    "MetaAdsClient",
    "COMMON_COLUMNS",
    "generate_mock_data",
]
