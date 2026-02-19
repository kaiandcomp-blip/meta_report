"""Chart Generator for Meta Ads Reporting.

All functions return ``plotly.graph_objects.Figure`` instances ready for
rendering in Dash, Streamlit, or export to HTML/PNG.

Design conventions:
- Korean labels and titles throughout
- KRW amounts formatted as ₩{amount:,}
- Rates shown to 2 decimal places
- Consistent colour palette across all charts
- Responsive layout via Plotly config
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

# ------------------------------------------------------------------ #
#  Shared palette & layout helpers
# ------------------------------------------------------------------ #

COLORS = {
    "primary": "#4361EE",
    "secondary": "#3A0CA3",
    "accent": "#7209B7",
    "success": "#06D6A0",
    "warning": "#FFD166",
    "danger": "#EF476F",
    "spend_bar": "#4361EE",
    "revenue_line": "#06D6A0",
    "roas_line": "#3A0CA3",
    "ma_line": "#EF476F",
    "target_line": "#FFD166",
    "background": "#FFFFFF",
    "grid": "#E8E8E8",
    "text": "#2B2D42",
}

CAMPAIGN_PALETTE = [
    "#4361EE", "#3A0CA3", "#7209B7", "#F72585", "#06D6A0",
    "#FFD166", "#EF476F", "#118AB2", "#073B4C", "#8338EC",
]

PLOTLY_CONFIG: dict = {
    "responsive": True,
    "displayModeBar": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}


def _base_layout(**overrides) -> dict:
    """Return a reusable Plotly layout dict with sensible defaults."""
    layout = dict(
        font=dict(family="Pretendard, Noto Sans KR, sans-serif", color=COLORS["text"]),
        plot_bgcolor=COLORS["background"],
        paper_bgcolor=COLORS["background"],
        margin=dict(l=60, r=40, t=60, b=60),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode="x unified",
    )
    layout.update(overrides)
    return layout


def _format_krw(value: float) -> str:
    """Format a number as KRW: ₩1,234,567."""
    return f"\u20a9{value:,.0f}"


def _format_rate(value: float) -> str:
    """Format a rate/percentage to 2 decimal places."""
    return f"{value:.2f}"


# ------------------------------------------------------------------ #
#  1. ROAS Trend Chart
# ------------------------------------------------------------------ #

def create_roas_trend_chart(df: pd.DataFrame) -> go.Figure:
    """Line chart showing daily ROAS and its 7-day moving average.

    Parameters
    ----------
    df : pd.DataFrame
        Must contain columns: ``date``, ``daily_roas``, ``roas_ma7``.
        Typically the output of ``MetricsCalculator.calculate_roas_trend()``.

    Returns
    -------
    go.Figure
    """
    fig = go.Figure()

    # Daily ROAS
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["daily_roas"],
            mode="lines+markers",
            name="일별 ROAS",
            line=dict(color=COLORS["roas_line"], width=2),
            marker=dict(size=5),
            hovertemplate="날짜: %{x}<br>ROAS: %{y:.2f}<extra></extra>",
        )
    )

    # 7-day MA
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["roas_ma7"],
            mode="lines",
            name="7일 이동평균",
            line=dict(color=COLORS["ma_line"], width=2, dash="dash"),
            hovertemplate="7일 평균: %{y:.2f}<extra></extra>",
        )
    )

    # Target ROAS line at 3.0
    fig.add_hline(
        y=3.0,
        line_dash="dot",
        line_color=COLORS["target_line"],
        line_width=2,
        annotation_text="목표 ROAS (3.0)",
        annotation_position="top right",
        annotation_font_color=COLORS["target_line"],
    )

    fig.update_layout(
        **_base_layout(
            title="일별 ROAS 추이",
            xaxis_title="날짜",
            yaxis_title="ROAS",
            xaxis=dict(showgrid=True, gridcolor=COLORS["grid"]),
            yaxis=dict(showgrid=True, gridcolor=COLORS["grid"]),
        )
    )
    return fig


# ------------------------------------------------------------------ #
#  2. Spend vs Revenue Chart (dual-axis)
# ------------------------------------------------------------------ #

def create_spend_revenue_chart(df: pd.DataFrame) -> go.Figure:
    """Dual-axis chart: daily spend as bars, daily revenue as a line.

    Parameters
    ----------
    df : pd.DataFrame
        Must contain columns: ``date``, ``spend``, ``purchase_value``.
        Typically the output of ``MetricsCalculator.calculate_daily_summary()``.

    Returns
    -------
    go.Figure
    """
    fig = go.Figure()

    # Spend bars (primary y-axis)
    fig.add_trace(
        go.Bar(
            x=df["date"],
            y=df["spend"],
            name="광고비",
            marker_color=COLORS["spend_bar"],
            opacity=0.75,
            hovertemplate="광고비: ₩%{y:,.0f}<extra></extra>",
            yaxis="y",
        )
    )

    # Revenue line (secondary y-axis)
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["revenue"] if "revenue" in df.columns else df["purchase_value"],
            name="매출",
            mode="lines+markers",
            line=dict(color=COLORS["revenue_line"], width=3),
            marker=dict(size=6),
            hovertemplate="매출: ₩%{y:,.0f}<extra></extra>",
            yaxis="y2",
        )
    )

    fig.update_layout(
        **_base_layout(
            title="일별 광고비 vs 매출",
            xaxis_title="날짜",
            xaxis=dict(showgrid=True, gridcolor=COLORS["grid"]),
            yaxis=dict(
                title="광고비 (₩)",
                showgrid=True,
                gridcolor=COLORS["grid"],
                tickformat=",",
            ),
            yaxis2=dict(
                title="매출 (₩)",
                overlaying="y",
                side="right",
                showgrid=False,
                tickformat=",",
            ),
        )
    )
    return fig


# ------------------------------------------------------------------ #
#  3. Campaign Performance (horizontal bar ranked by ROAS)
# ------------------------------------------------------------------ #

def create_campaign_performance_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart with campaigns ranked by ROAS.

    Parameters
    ----------
    df : pd.DataFrame
        Must contain columns: ``campaign_name``, ``roas``.
        Typically the output of ``MetricsCalculator.calculate_campaign_summary()``.

    Returns
    -------
    go.Figure
    """
    # Sort ascending so highest ROAS appears at top of horizontal bar chart
    sorted_df = df.sort_values("roas", ascending=True).reset_index(drop=True)

    # Build a red-to-green colour gradient based on ROAS values
    roas_values = sorted_df["roas"].values
    roas_min = roas_values.min() if len(roas_values) else 0
    roas_max = roas_values.max() if len(roas_values) else 1
    roas_range = roas_max - roas_min if roas_max != roas_min else 1.0
    normalised = (roas_values - roas_min) / roas_range

    bar_colors = [
        f"rgb({int(255 * (1 - v))}, {int(200 * v)}, {int(80 * v)})"
        for v in normalised
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=sorted_df["roas"],
            y=sorted_df["campaign_name"],
            orientation="h",
            marker_color=bar_colors,
            text=sorted_df["roas"].apply(lambda v: f"{v:.2f}"),
            textposition="outside",
            hovertemplate=(
                "캠페인: %{y}<br>ROAS: %{x:.2f}<extra></extra>"
            ),
        )
    )

    fig.update_layout(
        **_base_layout(
            title="캠페인별 ROAS 순위",
            xaxis_title="ROAS",
            yaxis_title="캠페인",
            xaxis=dict(showgrid=True, gridcolor=COLORS["grid"]),
            yaxis=dict(showgrid=False),
            showlegend=False,
        )
    )
    return fig


# ------------------------------------------------------------------ #
#  4. Funnel Chart (노출 → 클릭 → 전환)
# ------------------------------------------------------------------ #

def create_funnel_chart(df: pd.DataFrame) -> go.Figure:
    """Funnel visualisation: Impressions -> Clicks -> Purchases.

    Parameters
    ----------
    df : pd.DataFrame
        Must contain columns: ``impressions``, ``clicks``, ``purchases``.
        Can be a raw or aggregated DataFrame (values will be summed).

    Returns
    -------
    go.Figure
    """
    total_impressions = df["impressions"].sum()
    total_clicks = df["clicks"].sum()
    total_purchases = df["purchases"].sum()

    # Conversion rates between stages
    ctr = (total_clicks / total_impressions * 100) if total_impressions else 0
    cvr = (total_purchases / total_clicks * 100) if total_clicks else 0

    stages = ["노출 (Impressions)", "클릭 (Clicks)", "전환 (Purchases)"]
    values = [total_impressions, total_clicks, total_purchases]
    rate_labels = [
        "",
        f"CTR: {ctr:.2f}%",
        f"전환율: {cvr:.2f}%",
    ]

    # Custom text showing both the count and the rate from previous stage
    text_labels = []
    for i, (stage, val) in enumerate(zip(stages, values)):
        formatted_val = f"{val:,.0f}"
        if rate_labels[i]:
            text_labels.append(f"{formatted_val}  ({rate_labels[i]})")
        else:
            text_labels.append(formatted_val)

    fig = go.Figure()

    fig.add_trace(
        go.Funnel(
            y=stages,
            x=values,
            text=text_labels,
            textinfo="text",
            textposition="inside",
            marker=dict(
                color=[COLORS["primary"], COLORS["accent"], COLORS["success"]],
                line=dict(width=1, color="white"),
            ),
            connector=dict(line=dict(color=COLORS["grid"], width=1)),
            hovertemplate="%{y}: %{x:,.0f}<extra></extra>",
        )
    )

    fig.update_layout(
        **_base_layout(
            title="광고 퍼널: 노출 → 클릭 → 전환",
            showlegend=False,
        )
    )
    return fig


# ------------------------------------------------------------------ #
#  5. Cost-Efficiency Scatter (CPA vs ROAS)
# ------------------------------------------------------------------ #

def create_cost_efficiency_scatter(df: pd.DataFrame) -> go.Figure:
    """Scatter plot: X = CPA, Y = ROAS, size = spend, colour = campaign.

    Quadrant lines divide the chart into efficiency zones:
    - Top-left: high ROAS, low CPA (best)
    - Bottom-right: low ROAS, high CPA (worst)

    Parameters
    ----------
    df : pd.DataFrame
        Must contain columns: ``campaign_name``, ``cpa``, ``roas``, ``spend``.
        Typically the output of ``MetricsCalculator.calculate_campaign_summary()``.

    Returns
    -------
    go.Figure
    """
    # Filter out rows with zero CPA (no purchases)
    plot_df = df[df["cpa"] > 0].copy()

    fig = go.Figure()

    # One trace per campaign so the legend shows individual campaigns
    for idx, (_, row) in enumerate(plot_df.iterrows()):
        color = CAMPAIGN_PALETTE[idx % len(CAMPAIGN_PALETTE)]
        fig.add_trace(
            go.Scatter(
                x=[row["cpa"]],
                y=[row["roas"]],
                mode="markers+text",
                name=row["campaign_name"],
                text=[row["campaign_name"]],
                textposition="top center",
                textfont=dict(size=10),
                marker=dict(
                    size=max(10, min(60, row["spend"] / (plot_df["spend"].max() or 1) * 60)),
                    color=color,
                    opacity=0.8,
                    line=dict(width=1, color="white"),
                ),
                hovertemplate=(
                    f"캠페인: {row['campaign_name']}<br>"
                    f"CPA: ₩{row['cpa']:,.0f}<br>"
                    f"ROAS: {row['roas']:.2f}<br>"
                    f"광고비: ₩{row['spend']:,.0f}"
                    "<extra></extra>"
                ),
            )
        )

    # Quadrant lines at median values
    if not plot_df.empty:
        median_cpa = plot_df["cpa"].median()
        median_roas = plot_df["roas"].median()

        fig.add_vline(
            x=median_cpa,
            line_dash="dash",
            line_color=COLORS["grid"],
            line_width=1,
            annotation_text=f"중간 CPA: ₩{median_cpa:,.0f}",
            annotation_position="top",
            annotation_font_size=10,
        )
        fig.add_hline(
            y=median_roas,
            line_dash="dash",
            line_color=COLORS["grid"],
            line_width=1,
            annotation_text=f"중간 ROAS: {median_roas:.2f}",
            annotation_position="right",
            annotation_font_size=10,
        )

        # Zone annotations
        x_range = plot_df["cpa"].max() - plot_df["cpa"].min()
        y_range = plot_df["roas"].max() - plot_df["roas"].min()
        x_pad = x_range * 0.05 if x_range else median_cpa * 0.1
        y_pad = y_range * 0.05 if y_range else median_roas * 0.1

        # Top-left: best zone
        fig.add_annotation(
            x=plot_df["cpa"].min() - x_pad,
            y=plot_df["roas"].max() + y_pad,
            text="고효율 구간",
            showarrow=False,
            font=dict(color=COLORS["success"], size=12, family="Pretendard, sans-serif"),
        )
        # Bottom-right: worst zone
        fig.add_annotation(
            x=plot_df["cpa"].max() + x_pad,
            y=plot_df["roas"].min() - y_pad,
            text="저효율 구간",
            showarrow=False,
            font=dict(color=COLORS["danger"], size=12, family="Pretendard, sans-serif"),
        )

    fig.update_layout(
        **_base_layout(
            title="비용 효율 분석 (CPA vs ROAS)",
            xaxis_title="CPA (₩)",
            yaxis_title="ROAS",
            xaxis=dict(showgrid=True, gridcolor=COLORS["grid"], tickformat=","),
            yaxis=dict(showgrid=True, gridcolor=COLORS["grid"]),
        )
    )
    return fig
