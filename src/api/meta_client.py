"""
Meta Ads API Client Module

Provides MetaAdsClient class for connecting to the Meta Marketing API
and retrieving campaign, adset, ad, and account-level advertising data.
"""

import os
import logging
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from facebook_business.api import FacebookAdsApi
from facebook_business.adobjects.adaccount import AdAccount
from facebook_business.adobjects.adsinsights import AdsInsights

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Canonical column order shared between real and mock data
# ---------------------------------------------------------------------------
COMMON_COLUMNS: list[str] = [
    "date_start",
    "date_stop",
    "campaign_name",
    "adset_name",
    "ad_name",
    "impressions",
    "reach",
    "frequency",
    "clicks",
    "ctr",
    "cpc",
    "cpm",
    "spend",
    "purchases",
    "purchase_value",
    "leads",
    "conversions",
    "cost_per_action_type",
    "cpa",
    "roas",
    "conversion_rate",
]

# Fields requested from the Meta API for insights queries
_INSIGHT_FIELDS: list[str] = [
    AdsInsights.Field.date_start,
    AdsInsights.Field.date_stop,
    AdsInsights.Field.campaign_name,
    AdsInsights.Field.adset_name,
    AdsInsights.Field.ad_name,
    AdsInsights.Field.impressions,
    AdsInsights.Field.reach,
    AdsInsights.Field.frequency,
    AdsInsights.Field.clicks,
    AdsInsights.Field.ctr,
    AdsInsights.Field.cpc,
    AdsInsights.Field.cpm,
    AdsInsights.Field.spend,
    AdsInsights.Field.actions,
    AdsInsights.Field.action_values,
    AdsInsights.Field.conversions,
    AdsInsights.Field.cost_per_action_type,
]


class MetaAdsClient:
    """Client for retrieving advertising data from the Meta Marketing API.

    Credentials are loaded from environment variables (or a ``.env`` file):

    * ``META_APP_ID``
    * ``META_APP_SECRET``
    * ``META_ACCESS_TOKEN``
    * ``META_AD_ACCOUNT_ID`` (including the ``act_`` prefix)
    """

    def __init__(self) -> None:
        """Initialise the Meta Ads API connection using env-var credentials."""
        load_dotenv()

        self.app_id: str = os.environ.get("META_APP_ID", "")
        self.app_secret: str = os.environ.get("META_APP_SECRET", "")
        self.access_token: str = os.environ.get("META_ACCESS_TOKEN", "")
        self.ad_account_id: str = os.environ.get("META_AD_ACCOUNT_ID", "")

        if not all([self.app_id, self.app_secret, self.access_token, self.ad_account_id]):
            raise ValueError(
                "Missing Meta API credentials. Ensure META_APP_ID, META_APP_SECRET, "
                "META_ACCESS_TOKEN, and META_AD_ACCOUNT_ID are set in your .env file."
            )

        FacebookAdsApi.init(self.app_id, self.app_secret, self.access_token)
        self.account: AdAccount = AdAccount(self.ad_account_id)
        logger.info("MetaAdsClient initialised for account %s", self.ad_account_id)

    # ------------------------------------------------------------------
    # Public data-retrieval methods
    # ------------------------------------------------------------------

    def get_campaigns(self, date_start: str, date_end: str) -> pd.DataFrame:
        """Fetch campaign-level insight data between *date_start* and *date_end*.

        Parameters
        ----------
        date_start : str
            Start date in ``YYYY-MM-DD`` format.
        date_end : str
            End date in ``YYYY-MM-DD`` format.

        Returns
        -------
        pd.DataFrame
            One row per campaign with aggregated metrics.
        """
        params = self._build_params(date_start, date_end, level="campaign")
        fields = [f for f in _INSIGHT_FIELDS if f != AdsInsights.Field.ad_name]
        return self._fetch_insights(fields, params)

    def get_adsets(self, date_start: str, date_end: str) -> pd.DataFrame:
        """Fetch adset-level insight data between *date_start* and *date_end*.

        Parameters
        ----------
        date_start : str
            Start date in ``YYYY-MM-DD`` format.
        date_end : str
            End date in ``YYYY-MM-DD`` format.

        Returns
        -------
        pd.DataFrame
            One row per adset with aggregated metrics.
        """
        params = self._build_params(date_start, date_end, level="adset")
        fields = [f for f in _INSIGHT_FIELDS if f != AdsInsights.Field.ad_name]
        return self._fetch_insights(fields, params)

    def get_ads(self, date_start: str, date_end: str) -> pd.DataFrame:
        """Fetch ad-level insight data between *date_start* and *date_end*.

        Parameters
        ----------
        date_start : str
            Start date in ``YYYY-MM-DD`` format.
        date_end : str
            End date in ``YYYY-MM-DD`` format.

        Returns
        -------
        pd.DataFrame
            One row per ad with aggregated metrics.
        """
        params = self._build_params(date_start, date_end, level="ad")
        return self._fetch_insights(_INSIGHT_FIELDS, params)

    def get_account_insights(
        self,
        date_start: str,
        date_end: str,
        breakdown: str = "day",
    ) -> pd.DataFrame:
        """Fetch account-level daily (or other breakdown) insights.

        Parameters
        ----------
        date_start : str
            Start date in ``YYYY-MM-DD`` format.
        date_end : str
            End date in ``YYYY-MM-DD`` format.
        breakdown : str, optional
            Time breakdown granularity (default ``"day"``).

        Returns
        -------
        pd.DataFrame
            One row per breakdown period with account-level metrics.
        """
        params = self._build_params(date_start, date_end, level="account")
        params["time_increment"] = 1 if breakdown == "day" else breakdown
        # Account-level: no adset_name / ad_name
        fields = [
            f
            for f in _INSIGHT_FIELDS
            if f not in (AdsInsights.Field.adset_name, AdsInsights.Field.ad_name)
        ]
        return self._fetch_insights(fields, params)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_params(
        date_start: str,
        date_end: str,
        level: str = "campaign",
    ) -> dict:
        """Build the parameter dict for an insights API call."""
        return {
            "time_range": {"since": date_start, "until": date_end},
            "level": level,
            "filtering": [],
            "breakdowns": [],
        }

    def _fetch_insights(
        self,
        fields: list[str],
        params: dict,
    ) -> pd.DataFrame:
        """Execute the insights query, parse results, and return a DataFrame."""
        logger.debug("Fetching insights with params=%s", params)
        cursor = self.account.get_insights(fields=fields, params=params)

        rows: list[dict] = []
        for insight in cursor:
            row = self._parse_insight(dict(insight))
            rows.append(row)

        if not rows:
            logger.warning("No data returned for params=%s", params)
            return pd.DataFrame(columns=COMMON_COLUMNS)

        df = pd.DataFrame(rows)
        df = self._coerce_dtypes(df)
        return df

    # ------------------------------------------------------------------
    # Parsing helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_action_value(
        actions: Optional[list[dict]],
        target_types: list[str],
    ) -> float:
        """Return the numeric *value* for the first matching action type."""
        if not actions:
            return 0.0
        for action in actions:
            if action.get("action_type") in target_types:
                return float(action.get("value", 0))
        return 0.0

    @classmethod
    def _parse_insight(cls, raw: dict) -> dict:
        """Convert a single raw insight dict into a flat row dict.

        Extracts purchases, purchase_value, and leads from the nested
        ``actions`` / ``action_values`` fields and derives CPA, ROAS, and
        conversion_rate.
        """
        actions: Optional[list[dict]] = raw.get("actions")
        action_values: Optional[list[dict]] = raw.get("action_values")
        cost_per_action: Optional[list[dict]] = raw.get("cost_per_action_type")

        purchases = cls._extract_action_value(
            actions, ["omni_purchase", "purchase"]
        )
        purchase_value = cls._extract_action_value(
            action_values, ["omni_purchase", "purchase"]
        )
        leads = cls._extract_action_value(actions, ["lead"])
        cpa_value = cls._extract_action_value(
            cost_per_action, ["omni_purchase", "purchase"]
        )

        spend = float(raw.get("spend", 0))
        clicks = int(raw.get("clicks", 0))

        # Derived metrics
        cpa = cpa_value if cpa_value else (spend / purchases if purchases else 0.0)
        roas = purchase_value / spend if spend else 0.0
        conversion_rate = (purchases / clicks * 100) if clicks else 0.0

        return {
            "date_start": raw.get("date_start", ""),
            "date_stop": raw.get("date_stop", ""),
            "campaign_name": raw.get("campaign_name", ""),
            "adset_name": raw.get("adset_name", ""),
            "ad_name": raw.get("ad_name", ""),
            "impressions": int(raw.get("impressions", 0)),
            "reach": int(raw.get("reach", 0)),
            "frequency": float(raw.get("frequency", 0)),
            "clicks": clicks,
            "ctr": float(raw.get("ctr", 0)),
            "cpc": float(raw.get("cpc", 0)),
            "cpm": float(raw.get("cpm", 0)),
            "spend": spend,
            "purchases": int(purchases),
            "purchase_value": round(purchase_value, 2),
            "leads": int(leads),
            "conversions": int(raw.get("conversions", 0)) if raw.get("conversions") else int(purchases + leads),
            "cost_per_action_type": round(cpa_value, 2),
            "cpa": round(cpa, 2),
            "roas": round(roas, 4),
            "conversion_rate": round(conversion_rate, 4),
        }

    @staticmethod
    def _coerce_dtypes(df: pd.DataFrame) -> pd.DataFrame:
        """Ensure numeric columns have the correct dtype."""
        numeric_cols = [
            "impressions", "reach", "clicks", "purchases", "leads", "conversions",
        ]
        float_cols = [
            "frequency", "ctr", "cpc", "cpm", "spend",
            "purchase_value", "cost_per_action_type",
            "cpa", "roas", "conversion_rate",
        ]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
        for col in float_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0).astype(float)
        return df
