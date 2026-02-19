"""Core Metrics Calculator for Meta Ads Reporting.

Provides KPI computation, period comparisons, and auto-generated insights
for Meta (Facebook/Instagram) advertising campaign data.
"""

from __future__ import annotations

import pandas as pd
import numpy as np


class MetricsCalculator:
    """Calculates advertising KPIs from Meta Ads campaign data.

    Expected DataFrame columns:
        date, campaign_name, adset_name, impressions, clicks, spend,
        purchases, purchase_value, leads, reach, frequency
    """

    # Thresholds for insight generation
    ROAS_TARGET: float = 3.0
    SIGNIFICANT_CHANGE_PCT: float = 20.0
    LOW_CTR_THRESHOLD: float = 1.0
    HIGH_CPA_MULTIPLIER: float = 1.5

    # ------------------------------------------------------------------ #
    #  Derived-metric helpers (reused across aggregation methods)
    # ------------------------------------------------------------------ #

    @staticmethod
    def _add_derived_metrics(df: pd.DataFrame) -> pd.DataFrame:
        """Compute CTR, CPC, CPM, CPA, ROAS, and conversion_rate on an
        already-aggregated DataFrame that contains the base columns:
        impressions, clicks, spend, purchases, purchase_value.
        """
        df = df.copy()
        df["ctr"] = np.where(
            df["impressions"] > 0,
            (df["clicks"] / df["impressions"]) * 100,
            0.0,
        )
        df["cpc"] = np.where(
            df["clicks"] > 0,
            df["spend"] / df["clicks"],
            0.0,
        )
        df["cpm"] = np.where(
            df["impressions"] > 0,
            (df["spend"] / df["impressions"]) * 1000,
            0.0,
        )
        df["cpa"] = np.where(
            df["purchases"] > 0,
            df["spend"] / df["purchases"],
            0.0,
        )
        df["roas"] = np.where(
            df["spend"] > 0,
            df["purchase_value"] / df["spend"],
            0.0,
        )
        df["conversion_rate"] = np.where(
            df["clicks"] > 0,
            (df["purchases"] / df["clicks"]) * 100,
            0.0,
        )
        return df

    # ------------------------------------------------------------------ #
    #  1. Daily Summary
    # ------------------------------------------------------------------ #

    @staticmethod
    def _normalize_date_column(df: pd.DataFrame) -> pd.DataFrame:
        """Ensure a 'date' column exists (Meta API returns 'date_start')."""
        df = df.copy()
        if "date" not in df.columns and "date_start" in df.columns:
            df["date"] = df["date_start"]
        return df

    def calculate_daily_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Aggregate all metrics by date.

        Returns a DataFrame indexed/sorted by *date* with totals for
        spend, impressions, clicks, purchases, purchase_value and the
        standard derived metrics (CTR, CPC, CPM, CPA, ROAS, conversion_rate).
        """
        df = self._normalize_date_column(df)
        agg_map: dict[str, str] = {
            "spend": "sum",
            "impressions": "sum",
            "clicks": "sum",
            "purchases": "sum",
            "purchase_value": "sum",
            "reach": "sum",
            "leads": "sum",
        }
        daily = (
            df.groupby("date", as_index=False)
            .agg(agg_map)
            .sort_values("date")
            .reset_index(drop=True)
        )
        daily = self._add_derived_metrics(daily)
        return daily

    # ------------------------------------------------------------------ #
    #  2. Campaign Summary
    # ------------------------------------------------------------------ #

    def calculate_campaign_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Aggregate metrics by campaign_name and rank by ROAS descending."""
        df = self._normalize_date_column(df)
        agg_map: dict[str, str] = {
            "spend": "sum",
            "impressions": "sum",
            "clicks": "sum",
            "purchases": "sum",
            "purchase_value": "sum",
            "reach": "sum",
            "leads": "sum",
        }
        campaign = (
            df.groupby("campaign_name", as_index=False)
            .agg(agg_map)
        )
        campaign = self._add_derived_metrics(campaign)
        campaign["roas_rank"] = (
            campaign["roas"].rank(ascending=False, method="min").astype(int)
        )
        campaign = campaign.sort_values("roas", ascending=False).reset_index(drop=True)
        return campaign

    # ------------------------------------------------------------------ #
    #  3. Period Comparison (WoW / MoM)
    # ------------------------------------------------------------------ #

    def calculate_period_comparison(
        self,
        df_current: pd.DataFrame,
        df_previous: pd.DataFrame,
    ) -> pd.DataFrame:
        """Compare aggregated totals of two periods (e.g. WoW or MoM).

        Returns one row per metric with columns:
            metric, previous, current, change, change_pct, significant
        where *significant* is True when |change_pct| > 20%.
        """
        metrics_to_compare = [
            "spend",
            "impressions",
            "clicks",
            "purchases",
            "purchase_value",
            "leads",
            "reach",
        ]

        # Aggregate each period to single-row totals
        prev_totals = df_previous[metrics_to_compare].sum()
        curr_totals = df_current[metrics_to_compare].sum()

        # Also compute derived metrics for each period
        derived_prev = self._derived_from_totals(prev_totals)
        derived_curr = self._derived_from_totals(curr_totals)

        all_metrics_prev = pd.concat([prev_totals, derived_prev])
        all_metrics_curr = pd.concat([curr_totals, derived_curr])

        comparison = pd.DataFrame(
            {
                "metric": all_metrics_prev.index,
                "previous": all_metrics_prev.values,
                "current": all_metrics_curr.values,
            }
        )
        comparison["change"] = comparison["current"] - comparison["previous"]
        comparison["change_pct"] = np.where(
            comparison["previous"] != 0,
            (comparison["change"] / comparison["previous"].abs()) * 100,
            0.0,
        )
        comparison["significant"] = comparison["change_pct"].abs() > self.SIGNIFICANT_CHANGE_PCT
        return comparison.reset_index(drop=True)

    @staticmethod
    def _derived_from_totals(totals: pd.Series) -> pd.Series:
        """Compute derived KPIs from a Series of base totals."""
        impressions = totals.get("impressions", 0)
        clicks = totals.get("clicks", 0)
        spend = totals.get("spend", 0)
        purchases = totals.get("purchases", 0)
        purchase_value = totals.get("purchase_value", 0)

        return pd.Series(
            {
                "ctr": (clicks / impressions * 100) if impressions else 0.0,
                "cpc": (spend / clicks) if clicks else 0.0,
                "cpm": (spend / impressions * 1000) if impressions else 0.0,
                "cpa": (spend / purchases) if purchases else 0.0,
                "roas": (purchase_value / spend) if spend else 0.0,
                "conversion_rate": (purchases / clicks * 100) if clicks else 0.0,
            }
        )

    # ------------------------------------------------------------------ #
    #  4. Top Performers
    # ------------------------------------------------------------------ #

    def calculate_top_performers(
        self,
        df: pd.DataFrame,
        metric: str,
        top_n: int = 5,
    ) -> pd.DataFrame:
        """Return top *top_n* campaigns/adsets by the given *metric*.

        The method first builds a campaign-level summary, then selects
        the top rows sorted descending by *metric*.
        """
        campaign_summary = self.calculate_campaign_summary(df)
        if metric not in campaign_summary.columns:
            raise ValueError(
                f"지표 '{metric}'이(가) 유효하지 않습니다. "
                f"사용 가능한 지표: {list(campaign_summary.columns)}"
            )
        top = (
            campaign_summary.nlargest(top_n, metric)
            .reset_index(drop=True)
        )
        return top

    # ------------------------------------------------------------------ #
    #  5. ROAS Trend (daily + 7-day MA)
    # ------------------------------------------------------------------ #

    def calculate_roas_trend(self, df: pd.DataFrame) -> pd.DataFrame:
        """Daily ROAS with a 7-day moving average.

        Returns columns: date, daily_roas, roas_ma7
        """
        daily = self.calculate_daily_summary(df)
        trend = daily[["date", "roas"]].copy()
        trend = trend.rename(columns={"roas": "daily_roas"})
        trend["roas_ma7"] = trend["daily_roas"].rolling(window=7, min_periods=1).mean()
        return trend

    # ------------------------------------------------------------------ #
    #  6. Auto-generated Insights (Korean)
    # ------------------------------------------------------------------ #

    def generate_insights(self, df: pd.DataFrame) -> list[str]:
        """Auto-generate Korean text insights from the data.

        Insight categories:
        - Best / worst ROAS campaigns
        - Spend change vs previous half of the period
        - Low conversion-rate campaigns needing optimisation
        - Spend efficiency warnings
        """
        insights: list[str] = []
        campaign_summary = self.calculate_campaign_summary(df)

        if campaign_summary.empty:
            return ["데이터가 충분하지 않아 인사이트를 생성할 수 없습니다."]

        # --- Best ROAS campaign ---
        best = campaign_summary.iloc[0]
        insights.append(
            f"ROAS가 가장 높은 캠페인: {best['campaign_name']} "
            f"(ROAS: {best['roas']:.2f})"
        )

        # --- Worst ROAS campaign ---
        worst = campaign_summary.iloc[-1]
        if len(campaign_summary) > 1:
            insights.append(
                f"ROAS가 가장 낮은 캠페인: {worst['campaign_name']} "
                f"(ROAS: {worst['roas']:.2f})"
            )

        # --- Campaigns below target ROAS ---
        below_target = campaign_summary[campaign_summary["roas"] < self.ROAS_TARGET]
        if not below_target.empty:
            names = ", ".join(below_target["campaign_name"].tolist())
            insights.append(
                f"목표 ROAS({self.ROAS_TARGET:.1f}) 미달 캠페인: {names}"
            )

        # --- Period spend change (split dataset in half) ---
        daily = self.calculate_daily_summary(df)
        if len(daily) >= 2:
            mid = len(daily) // 2
            prev_spend = daily.iloc[:mid]["spend"].sum()
            curr_spend = daily.iloc[mid:]["spend"].sum()
            if prev_spend > 0:
                spend_change = ((curr_spend - prev_spend) / prev_spend) * 100
                direction = "증가" if spend_change >= 0 else "감소"
                insights.append(
                    f"전주 대비 광고비 {abs(spend_change):.1f}% {direction}"
                )

        # --- Low conversion-rate campaigns ---
        low_cvr = campaign_summary[campaign_summary["conversion_rate"] <= 0]
        if not low_cvr.empty:
            for _, row in low_cvr.iterrows():
                insights.append(
                    f"전환율이 가장 낮은 캠페인: {row['campaign_name']} - 최적화 필요"
                )

        # --- Low CTR campaigns ---
        low_ctr = campaign_summary[
            campaign_summary["ctr"] < self.LOW_CTR_THRESHOLD
        ]
        if not low_ctr.empty:
            for _, row in low_ctr.iterrows():
                insights.append(
                    f"CTR이 낮은 캠페인: {row['campaign_name']} "
                    f"(CTR: {row['ctr']:.2f}%) - 크리에이티브 개선 필요"
                )

        # --- High CPA campaigns (above 1.5x average) ---
        active_campaigns = campaign_summary[campaign_summary["cpa"] > 0]
        if not active_campaigns.empty:
            avg_cpa = active_campaigns["cpa"].mean()
            high_cpa = active_campaigns[
                active_campaigns["cpa"] > avg_cpa * self.HIGH_CPA_MULTIPLIER
            ]
            for _, row in high_cpa.iterrows():
                insights.append(
                    f"CPA가 높은 캠페인: {row['campaign_name']} "
                    f"(CPA: ₩{row['cpa']:,.0f}, 평균 대비 "
                    f"{(row['cpa'] / avg_cpa - 1) * 100:.0f}% 높음) - 비용 효율 점검 필요"
                )

        # --- Total spend summary ---
        total_spend = campaign_summary["spend"].sum()
        total_revenue = campaign_summary["purchase_value"].sum()
        overall_roas = total_revenue / total_spend if total_spend > 0 else 0
        insights.append(
            f"전체 광고비: ₩{total_spend:,.0f} / 전체 매출: ₩{total_revenue:,.0f} "
            f"/ 전체 ROAS: {overall_roas:.2f}"
        )

        return insights
