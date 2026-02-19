"""
Mock Data Generator for Meta Ads Reporting

Generates realistic mock advertising data for testing and development
without requiring access to the Meta Marketing API.

All monetary values are in KRW (Korean Won).
"""

from typing import Optional

import numpy as np
import pandas as pd

from src.api.meta_client import COMMON_COLUMNS

# ---------------------------------------------------------------------------
# Campaign and adset definitions (Korean names)
# ---------------------------------------------------------------------------

MOCK_CAMPAIGNS: dict[str, list[str]] = {
    "브랜드 인지도 캠페인": [
        "25-34세 여성",
        "35-44세 남성",
        "관심사 타겟 - 뷰티",
    ],
    "전환 캠페인 - 메인": [
        "핵심 타겟 - 구매 이력",
        "유사 타겟 1%",
        "관심사 타겟 - 패션",
    ],
    "리타겟팅 캠페인": [
        "장바구니 이탈자",
        "상품 조회 7일",
    ],
    "신규 고객 획득": [
        "넓은 타겟 - 18-65세",
        "유사 타겟 3%",
        "관심사 타겟 - 라이프스타일",
    ],
    "시즌 프로모션": [
        "VIP 고객 리스트",
        "프로모션 관심 타겟",
    ],
}

# Per-campaign behavioural profiles: (base_spend, ctr_range, cvr_range, avg_order_value, roas_range)
_CAMPAIGN_PROFILES: dict[str, dict] = {
    "브랜드 인지도 캠페인": {
        "spend_range": (80_000, 250_000),
        "ctr_range": (1.0, 2.5),
        "cvr_range": (0.5, 1.5),
        "aov_range": (30_000, 50_000),
    },
    "전환 캠페인 - 메인": {
        "spend_range": (200_000, 500_000),
        "ctr_range": (2.5, 5.0),
        "cvr_range": (2.0, 4.0),
        "aov_range": (40_000, 80_000),
    },
    "리타겟팅 캠페인": {
        "spend_range": (50_000, 200_000),
        "ctr_range": (3.0, 5.0),
        "cvr_range": (3.0, 4.0),
        "aov_range": (50_000, 80_000),
    },
    "신규 고객 획득": {
        "spend_range": (150_000, 400_000),
        "ctr_range": (1.5, 3.5),
        "cvr_range": (1.0, 2.5),
        "aov_range": (35_000, 60_000),
    },
    "시즌 프로모션": {
        "spend_range": (100_000, 350_000),
        "ctr_range": (2.0, 4.5),
        "cvr_range": (2.0, 3.5),
        "aov_range": (30_000, 70_000),
    },
}

# Random seed for reproducibility
_SEED: int = 42


def generate_mock_data(
    date_start: str,
    date_end: str,
    seed: Optional[int] = None,
) -> dict[str, pd.DataFrame]:
    """Generate realistic mock Meta Ads data for the given date range.

    Parameters
    ----------
    date_start : str
        Start date in ``YYYY-MM-DD`` format.
    date_end : str
        End date in ``YYYY-MM-DD`` format.
    seed : int, optional
        NumPy random seed. Defaults to ``42``.

    Returns
    -------
    dict[str, pd.DataFrame]
        Dictionary with keys:
        - ``"account_daily"``: account-level daily metrics
        - ``"campaigns"``: campaign-level aggregated metrics
        - ``"adsets"``: adset-level aggregated metrics
    """
    rng = np.random.default_rng(seed if seed is not None else _SEED)
    dates = pd.date_range(start=date_start, end=date_end, freq="D")

    adset_rows: list[dict] = []

    for date in dates:
        date_str = date.strftime("%Y-%m-%d")
        is_weekend = date.dayofweek >= 5  # Saturday=5, Sunday=6

        for campaign_name, adsets in MOCK_CAMPAIGNS.items():
            profile = _CAMPAIGN_PROFILES[campaign_name]

            for adset_name in adsets:
                row = _generate_adset_day(
                    rng=rng,
                    date_str=date_str,
                    campaign_name=campaign_name,
                    adset_name=adset_name,
                    profile=profile,
                    is_weekend=is_weekend,
                )
                adset_rows.append(row)

    adsets_df = pd.DataFrame(adset_rows, columns=COMMON_COLUMNS)
    adsets_df = _coerce_mock_dtypes(adsets_df)

    # ---- Campaign-level aggregation ----
    campaigns_df = _aggregate_campaigns(adsets_df)

    # ---- Account-level daily aggregation ----
    account_daily_df = _aggregate_account_daily(adsets_df)

    return {
        "account_daily": account_daily_df,
        "campaigns": campaigns_df,
        "adsets": adsets_df,
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _generate_adset_day(
    rng: np.random.Generator,
    date_str: str,
    campaign_name: str,
    adset_name: str,
    profile: dict,
    is_weekend: bool,
) -> dict:
    """Generate a single row of adset-level data for one day."""
    weekend_factor: float = rng.uniform(0.70, 0.85) if is_weekend else 1.0

    # Spend (KRW)
    lo, hi = profile["spend_range"]
    # Distribute spend across adsets (each adset gets roughly 1/n of campaign spend)
    n_adsets = len(MOCK_CAMPAIGNS[campaign_name])
    spend = rng.uniform(lo / n_adsets, hi / n_adsets) * weekend_factor
    spend = round(spend, 0)

    # CPM and impressions
    cpm = rng.uniform(3_000, 12_000)  # KRW per 1000 impressions
    impressions = int(spend / cpm * 1000) if cpm else 0

    # CTR and clicks
    ctr_lo, ctr_hi = profile["ctr_range"]
    ctr = rng.uniform(ctr_lo, ctr_hi)
    clicks = max(1, int(impressions * ctr / 100))

    # CPC
    cpc = spend / clicks if clicks else 0.0

    # Reach and frequency
    reach = int(impressions * rng.uniform(0.65, 0.90))
    frequency = round(impressions / reach, 2) if reach else 0.0

    # Conversions
    cvr_lo, cvr_hi = profile["cvr_range"]
    cvr = rng.uniform(cvr_lo, cvr_hi)
    purchases = max(0, int(clicks * cvr / 100))

    # Purchase value (AOV)
    aov_lo, aov_hi = profile["aov_range"]
    aov = rng.uniform(aov_lo, aov_hi)
    purchase_value = round(purchases * aov, 0)

    # Leads (small fraction of clicks)
    leads = max(0, int(clicks * rng.uniform(0.002, 0.02)))

    # Derived
    conversions = purchases + leads
    cpa = spend / purchases if purchases else 0.0
    roas = purchase_value / spend if spend else 0.0
    conversion_rate = (purchases / clicks * 100) if clicks else 0.0
    cost_per_action = spend / conversions if conversions else 0.0

    return {
        "date_start": date_str,
        "date_stop": date_str,
        "campaign_name": campaign_name,
        "adset_name": adset_name,
        "ad_name": "",
        "impressions": impressions,
        "reach": reach,
        "frequency": frequency,
        "clicks": clicks,
        "ctr": round(ctr, 4),
        "cpc": round(cpc, 2),
        "cpm": round(cpm, 2),
        "spend": spend,
        "purchases": purchases,
        "purchase_value": purchase_value,
        "leads": leads,
        "conversions": conversions,
        "cost_per_action_type": round(cost_per_action, 2),
        "cpa": round(cpa, 2),
        "roas": round(roas, 4),
        "conversion_rate": round(conversion_rate, 4),
    }


def _aggregate_campaigns(adsets_df: pd.DataFrame) -> pd.DataFrame:
    """Roll adset rows up to campaign level across the full date range."""
    if adsets_df.empty:
        return pd.DataFrame(columns=COMMON_COLUMNS)

    agg = (
        adsets_df.groupby("campaign_name", as_index=False)
        .agg(
            date_start=("date_start", "min"),
            date_stop=("date_stop", "max"),
            impressions=("impressions", "sum"),
            reach=("reach", "sum"),
            clicks=("clicks", "sum"),
            spend=("spend", "sum"),
            purchases=("purchases", "sum"),
            purchase_value=("purchase_value", "sum"),
            leads=("leads", "sum"),
            conversions=("conversions", "sum"),
        )
    )

    agg["adset_name"] = ""
    agg["ad_name"] = ""
    agg["frequency"] = (agg["impressions"] / agg["reach"]).round(2).fillna(0)
    agg["ctr"] = (agg["clicks"] / agg["impressions"] * 100).round(4).fillna(0)
    agg["cpc"] = (agg["spend"] / agg["clicks"]).round(2).fillna(0)
    agg["cpm"] = (agg["spend"] / agg["impressions"] * 1000).round(2).fillna(0)
    agg["cpa"] = agg.apply(
        lambda r: round(r["spend"] / r["purchases"], 2) if r["purchases"] else 0.0,
        axis=1,
    )
    agg["cost_per_action_type"] = agg.apply(
        lambda r: round(r["spend"] / r["conversions"], 2) if r["conversions"] else 0.0,
        axis=1,
    )
    agg["roas"] = (agg["purchase_value"] / agg["spend"]).round(4).fillna(0)
    agg["conversion_rate"] = (agg["purchases"] / agg["clicks"] * 100).round(4).fillna(0)

    return agg[COMMON_COLUMNS].copy()


def _aggregate_account_daily(adsets_df: pd.DataFrame) -> pd.DataFrame:
    """Roll adset rows up to account level per day."""
    if adsets_df.empty:
        return pd.DataFrame(columns=COMMON_COLUMNS)

    agg = (
        adsets_df.groupby("date_start", as_index=False)
        .agg(
            date_stop=("date_stop", "first"),
            impressions=("impressions", "sum"),
            reach=("reach", "sum"),
            clicks=("clicks", "sum"),
            spend=("spend", "sum"),
            purchases=("purchases", "sum"),
            purchase_value=("purchase_value", "sum"),
            leads=("leads", "sum"),
            conversions=("conversions", "sum"),
        )
    )

    agg["campaign_name"] = ""
    agg["adset_name"] = ""
    agg["ad_name"] = ""
    agg["frequency"] = (agg["impressions"] / agg["reach"]).round(2).fillna(0)
    agg["ctr"] = (agg["clicks"] / agg["impressions"] * 100).round(4).fillna(0)
    agg["cpc"] = (agg["spend"] / agg["clicks"]).round(2).fillna(0)
    agg["cpm"] = (agg["spend"] / agg["impressions"] * 1000).round(2).fillna(0)
    agg["cpa"] = agg.apply(
        lambda r: round(r["spend"] / r["purchases"], 2) if r["purchases"] else 0.0,
        axis=1,
    )
    agg["cost_per_action_type"] = agg.apply(
        lambda r: round(r["spend"] / r["conversions"], 2) if r["conversions"] else 0.0,
        axis=1,
    )
    agg["roas"] = (agg["purchase_value"] / agg["spend"]).round(4).fillna(0)
    agg["conversion_rate"] = (agg["purchases"] / agg["clicks"] * 100).round(4).fillna(0)

    return agg[COMMON_COLUMNS].copy()


def _coerce_mock_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure consistent dtypes in the mock DataFrame."""
    int_cols = ["impressions", "reach", "clicks", "purchases", "leads", "conversions"]
    float_cols = [
        "frequency", "ctr", "cpc", "cpm", "spend",
        "purchase_value", "cost_per_action_type",
        "cpa", "roas", "conversion_rate",
    ]
    for col in int_cols:
        if col in df.columns:
            df[col] = df[col].astype(int)
    for col in float_cols:
        if col in df.columns:
            df[col] = df[col].astype(float)
    return df
