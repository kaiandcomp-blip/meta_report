"""
Meta 광고 리포트 대시보드
========================
Streamlit 기반 Meta(Facebook/Instagram) 광고 성과 분석 대시보드.
Mock 데이터 또는 Meta Ads API 연동을 통해 광고 성과를 시각화합니다.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# ---------------------------------------------------------------------------
# 프로젝트 루트를 sys.path 에 추가하여 src.* 임포트가 동작하도록 설정
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# ---------------------------------------------------------------------------
# 페이지 설정 (반드시 다른 st 호출보다 먼저 실행)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Meta 광고 리포트",
    page_icon="\U0001F4CA",  # 📊
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# 커스텀 CSS
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    /* KPI 카드 스타일 */
    div[data-testid="stMetric"] {
        background-color: rgba(28, 131, 225, 0.05);
        border: 1px solid rgba(28, 131, 225, 0.15);
        border-radius: 0.5rem;
        padding: 0.8rem 1rem;
    }
    div[data-testid="stMetric"] label {
        font-size: 0.85rem;
        font-weight: 600;
    }
    /* 사이드바 스타일 */
    section[data-testid="stSidebar"] > div:first-child {
        padding-top: 1.5rem;
    }
    /* 탭 스타일 */
    .stTabs [data-baseweb="tab-list"] {
        gap: 1.5rem;
    }
    .stTabs [data-baseweb="tab"] {
        font-size: 1rem;
        font-weight: 600;
    }
    /* 테이블 스타일 */
    .dataframe th {
        background-color: rgba(28, 131, 225, 0.1) !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ===================================================================
# 유틸리티 함수
# ===================================================================

def format_currency(amount: float) -> str:
    """통화 형식으로 포맷 (₩1,234,567)"""
    if abs(amount) >= 1_0000_0000:  # 1억 이상
        return f"\u20a9{amount / 1_0000_0000:,.1f}억"
    elif abs(amount) >= 1_0000:  # 1만 이상
        return f"\u20a9{amount / 1_0000:,.0f}만"
    return f"\u20a9{amount:,.0f}"


def format_currency_full(amount: float) -> str:
    """통화 형식 전체 표시 (₩1,234,567)"""
    return f"\u20a9{amount:,.0f}"


def format_percent(rate: float) -> str:
    """백분율 형식으로 포맷 (12.34%)"""
    return f"{rate:.2f}%"


def format_roas(roas: float) -> str:
    """ROAS 형식으로 포맷 (123.4%)"""
    return f"{roas:.1f}%"


def calculate_delta(current: float, previous: float) -> tuple[float, bool]:
    """기간 대비 변화율과 긍정/부정 여부 반환"""
    if previous == 0:
        return (0.0, True)
    delta_pct = ((current - previous) / abs(previous)) * 100
    return (delta_pct, True)


# ===================================================================
# 데이터 로딩 (캐시 적용)
# ===================================================================

@st.cache_data(ttl=300, show_spinner="데이터를 불러오는 중...")
def load_data(date_start: str, date_end: str) -> tuple[dict, str]:
    """
    Meta API 또는 Mock 데이터에서 광고 데이터를 로드합니다.

    Returns:
        (data_dict, data_source_label) 튜플
    """
    try:
        from src.api.meta_client import MetaAdsClient

        client = MetaAdsClient()
        campaign_data = client.get_campaign_insights(date_start, date_end)
        adset_data = client.get_adset_insights(date_start, date_end)
        daily_data = client.get_daily_insights(date_start, date_end)

        data = {
            "campaigns": campaign_data,
            "adsets": adset_data,
            "daily": daily_data,
        }
        return data, "Meta Ads API"
    except Exception:
        pass

    # Meta API 사용 불가 시 Mock 데이터로 폴백
    try:
        from src.api.mock_data import generate_mock_data

        raw = generate_mock_data(date_start, date_end)
        data = {
            "campaigns": raw.get("campaigns", pd.DataFrame()),
            "adsets": raw.get("adsets", pd.DataFrame()),
            "daily": raw.get("account_daily", raw.get("daily", pd.DataFrame())),
        }
        return data, "Mock 데이터 (테스트 모드)"
    except Exception:
        pass

    # 모든 모듈 로드 실패 시 내장 Mock 데이터 생성
    data = _generate_fallback_data(date_start, date_end)
    return data, "내장 Mock 데이터 (테스트 모드)"


def _generate_fallback_data(date_start: str, date_end: str) -> dict:
    """
    외부 모듈이 모두 없을 때 사용하는 내장 폴백 Mock 데이터 생성기.
    대시보드를 독립 실행할 수 있도록 보장합니다.
    """
    import random

    random.seed(42)

    start = datetime.strptime(date_start, "%Y-%m-%d")
    end = datetime.strptime(date_end, "%Y-%m-%d")
    num_days = (end - start).days + 1

    campaign_names = [
        "브랜드 인지도 캠페인",
        "전환 최적화 캠페인",
        "리타겟팅 캠페인",
        "신규 고객 확보",
        "프로모션 캠페인",
    ]

    # -- 일별 데이터 --
    daily_rows = []
    for i in range(num_days):
        dt = start + timedelta(days=i)
        spend = random.uniform(500_000, 2_000_000)
        revenue = spend * random.uniform(1.5, 4.5)
        impressions = random.randint(50_000, 200_000)
        clicks = int(impressions * random.uniform(0.01, 0.04))
        conversions = int(clicks * random.uniform(0.02, 0.08))
        daily_rows.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "spend": round(spend),
                "revenue": round(revenue),
                "impressions": impressions,
                "clicks": clicks,
                "conversions": conversions,
            }
        )
    daily_df = pd.DataFrame(daily_rows)

    # -- 캠페인 데이터 --
    campaign_rows = []
    for name in campaign_names:
        spend = random.uniform(2_000_000, 10_000_000)
        revenue = spend * random.uniform(1.2, 5.0)
        impressions = random.randint(300_000, 1_500_000)
        clicks = int(impressions * random.uniform(0.012, 0.035))
        conversions = int(clicks * random.uniform(0.025, 0.075))
        campaign_rows.append(
            {
                "campaign_name": name,
                "spend": round(spend),
                "revenue": round(revenue),
                "impressions": impressions,
                "clicks": clicks,
                "conversions": conversions,
                "ctr": round(clicks / impressions * 100, 2) if impressions else 0,
                "cpa": round(spend / conversions) if conversions else 0,
                "roas": round(revenue / spend * 100, 1) if spend else 0,
                "conversion_rate": (
                    round(conversions / clicks * 100, 2) if clicks else 0
                ),
            }
        )
    campaigns_df = pd.DataFrame(campaign_rows)

    # -- 광고 세트 데이터 --
    adset_rows = []
    for name in campaign_names:
        for j in range(random.randint(2, 4)):
            spend = random.uniform(500_000, 3_000_000)
            revenue = spend * random.uniform(1.0, 5.0)
            impressions = random.randint(50_000, 400_000)
            clicks = int(impressions * random.uniform(0.01, 0.04))
            conversions = int(clicks * random.uniform(0.02, 0.08))
            adset_rows.append(
                {
                    "campaign_name": name,
                    "adset_name": f"{name} - 세트 {j + 1}",
                    "spend": round(spend),
                    "revenue": round(revenue),
                    "impressions": impressions,
                    "clicks": clicks,
                    "conversions": conversions,
                    "ctr": round(clicks / impressions * 100, 2) if impressions else 0,
                    "cpa": round(spend / conversions) if conversions else 0,
                    "roas": round(revenue / spend * 100, 1) if spend else 0,
                    "conversion_rate": (
                        round(conversions / clicks * 100, 2) if clicks else 0
                    ),
                }
            )
    adsets_df = pd.DataFrame(adset_rows)

    return {
        "campaigns": campaigns_df,
        "adsets": adsets_df,
        "daily": daily_df,
    }


def ensure_dataframes(data: dict) -> dict:
    """data 딕셔너리의 값이 DataFrame이 아니면 변환하고, 컬럼명을 정규화합니다."""
    result = {}
    for key in ("campaigns", "adsets", "daily"):
        val = data.get(key)
        if val is None:
            result[key] = pd.DataFrame()
        elif isinstance(val, pd.DataFrame):
            result[key] = val.copy()
        elif isinstance(val, list):
            result[key] = pd.DataFrame(val)
        else:
            result[key] = pd.DataFrame()

    # 컬럼명 정규화 (Mock/API 데이터 호환)
    for key in result:
        df = result[key]
        if df.empty:
            continue
        rename_map = {}
        if "date_start" in df.columns and "date" not in df.columns:
            rename_map["date_start"] = "date"
        if "purchase_value" in df.columns and "revenue" not in df.columns:
            rename_map["purchase_value"] = "revenue"
        if rename_map:
            result[key] = df.rename(columns=rename_map)
        # revenue 컬럼이 없으면 spend 기반으로 생성
        if "revenue" not in result[key].columns and "spend" in result[key].columns and "roas" in result[key].columns:
            result[key]["revenue"] = result[key]["spend"] * result[key]["roas"] / 100

    return result


def _enrich_for_charts(df: pd.DataFrame) -> pd.DataFrame:
    """차트 모듈이 기대하는 파생 컬럼을 보강합니다."""
    if df.empty:
        return df
    df = df.copy()
    if "revenue" not in df.columns and "purchase_value" in df.columns:
        df["revenue"] = df["purchase_value"]
    if "purchase_value" not in df.columns and "revenue" in df.columns:
        df["purchase_value"] = df["revenue"]
    if "spend" in df.columns and "revenue" in df.columns:
        df["daily_roas"] = (df["revenue"] / df["spend"].replace(0, float("nan"))).fillna(0).round(2)
        df["roas_ma7"] = df["daily_roas"].rolling(window=7, min_periods=1).mean().round(2)
    if "purchases" not in df.columns:
        df["purchases"] = df.get("conversions", pd.Series(0, index=df.index))
    return df


# ===================================================================
# 차트 생성 (charts 모듈 사용 시도, 실패 시 내장 구현)
# ===================================================================

def _try_import_charts():
    """charts 모듈 임포트를 시도합니다."""
    try:
        from src.analysis.charts import (
            create_roas_trend_chart,
            create_spend_revenue_chart,
            create_campaign_performance_chart,
            create_funnel_chart,
            create_cost_efficiency_scatter,
        )
        return {
            "roas_trend": create_roas_trend_chart,
            "spend_revenue": create_spend_revenue_chart,
            "campaign_performance": create_campaign_performance_chart,
            "funnel": create_funnel_chart,
            "cost_efficiency": create_cost_efficiency_scatter,
        }
    except Exception:
        return None


def create_spend_revenue_chart_fallback(daily_df: pd.DataFrame) -> go.Figure:
    """일별 광고비 vs 매출 차트 (내장 구현)"""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=daily_df["date"],
            y=daily_df["spend"],
            name="광고비",
            marker_color="rgba(55, 83, 109, 0.7)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=daily_df["date"],
            y=daily_df["revenue"],
            name="매출",
            mode="lines+markers",
            line=dict(color="rgba(255, 127, 14, 1)", width=2.5),
            marker=dict(size=5),
        )
    )
    fig.update_layout(
        title="일별 광고비 vs 매출",
        xaxis_title="날짜",
        yaxis_title="금액 (원)",
        barmode="group",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=400,
    )
    return fig


def create_roas_trend_chart_fallback(daily_df: pd.DataFrame) -> go.Figure:
    """ROAS 추세 차트 + 7일 이동평균 (내장 구현)"""
    df = daily_df.copy()
    df["roas"] = (df["revenue"] / df["spend"] * 100).round(1)
    df["roas_ma7"] = df["roas"].rolling(window=7, min_periods=1).mean()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["roas"],
            name="일별 ROAS",
            mode="lines+markers",
            line=dict(color="rgba(55, 83, 109, 0.5)", width=1),
            marker=dict(size=4),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["roas_ma7"],
            name="7일 이동평균",
            mode="lines",
            line=dict(color="rgba(255, 127, 14, 1)", width=3),
        )
    )
    fig.update_layout(
        title="ROAS 추세 (7일 이동평균 포함)",
        xaxis_title="날짜",
        yaxis_title="ROAS (%)",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=400,
    )
    return fig


def create_campaign_performance_chart_fallback(
    campaigns_df: pd.DataFrame,
) -> go.Figure:
    """캠페인 ROAS 수평 막대 차트 (내장 구현)"""
    df = campaigns_df.sort_values("roas", ascending=True)
    colors = [
        "rgba(44, 160, 44, 0.7)" if r >= 200 else "rgba(255, 127, 14, 0.7)" if r >= 100 else "rgba(214, 39, 40, 0.7)"
        for r in df["roas"]
    ]
    fig = go.Figure(
        go.Bar(
            x=df["roas"],
            y=df["campaign_name"],
            orientation="h",
            marker_color=colors,
            text=df["roas"].apply(lambda v: f"{v:.1f}%"),
            textposition="outside",
        )
    )
    fig.update_layout(
        title="캠페인별 ROAS 순위",
        xaxis_title="ROAS (%)",
        yaxis_title="",
        height=max(300, len(df) * 60 + 100),
    )
    return fig


def create_funnel_chart_fallback(daily_df: pd.DataFrame) -> go.Figure:
    """퍼널 차트: 노출 -> 클릭 -> 전환 (내장 구현)"""
    total_impressions = int(daily_df["impressions"].sum())
    total_clicks = int(daily_df["clicks"].sum())
    total_conversions = int(daily_df["conversions"].sum())

    fig = go.Figure(
        go.Funnel(
            y=["노출", "클릭", "전환"],
            x=[total_impressions, total_clicks, total_conversions],
            textinfo="value+percent initial+percent previous",
            marker=dict(
                color=[
                    "rgba(55, 83, 109, 0.8)",
                    "rgba(255, 127, 14, 0.8)",
                    "rgba(44, 160, 44, 0.8)",
                ]
            ),
        )
    )
    fig.update_layout(title="광고 퍼널 분석", height=400)
    return fig


def create_cost_efficiency_scatter_fallback(
    campaigns_df: pd.DataFrame,
) -> go.Figure:
    """비용 효율성 산점도: CPA vs ROAS (내장 구현)"""
    fig = px.scatter(
        campaigns_df,
        x="cpa",
        y="roas",
        size="spend",
        color="campaign_name",
        hover_data=["spend", "revenue", "conversions"],
        labels={
            "cpa": "CPA (원)",
            "roas": "ROAS (%)",
            "spend": "광고비",
            "revenue": "매출",
            "conversions": "전환수",
            "campaign_name": "캠페인",
        },
        title="비용 효율성 분석 (CPA vs ROAS)",
    )
    fig.update_layout(height=450)
    return fig


def get_chart_functions() -> dict:
    """차트 함수 딕셔너리를 반환합니다. 외부 모듈 우선, 실패 시 내장 구현 사용."""
    external = _try_import_charts()
    if external is not None:
        return external
    return {
        "roas_trend": create_roas_trend_chart_fallback,
        "spend_revenue": create_spend_revenue_chart_fallback,
        "campaign_performance": create_campaign_performance_chart_fallback,
        "funnel": create_funnel_chart_fallback,
        "cost_efficiency": create_cost_efficiency_scatter_fallback,
    }


# ===================================================================
# 분석 모듈 연동
# ===================================================================

def get_metrics_calculator():
    """MetricsCalculator 임포트를 시도합니다."""
    try:
        from src.analysis.metrics import MetricsCalculator
        return MetricsCalculator
    except Exception:
        return None


def compute_summary_metrics(
    daily_df: pd.DataFrame, prev_daily_df: pd.DataFrame | None = None
) -> dict:
    """
    주요 KPI 요약을 계산합니다.
    MetricsCalculator 사용을 시도하고, 실패 시 직접 계산합니다.
    """
    MetricsCalculator = get_metrics_calculator()
    if MetricsCalculator is not None:
        try:
            calc = MetricsCalculator(daily_df)
            return calc.summary()
        except Exception:
            pass

    total_spend = daily_df["spend"].sum()
    total_revenue = daily_df["revenue"].sum()
    total_impressions = daily_df["impressions"].sum()
    total_clicks = daily_df["clicks"].sum()
    total_conversions = daily_df["conversions"].sum()

    roas = (total_revenue / total_spend * 100) if total_spend else 0
    cpa = (total_spend / total_conversions) if total_conversions else 0
    ctr = (total_clicks / total_impressions * 100) if total_impressions else 0
    cvr = (total_conversions / total_clicks * 100) if total_clicks else 0

    metrics = {
        "total_spend": total_spend,
        "total_revenue": total_revenue,
        "roas": round(roas, 1),
        "cpa": round(cpa),
        "ctr": round(ctr, 2),
        "conversion_rate": round(cvr, 2),
        "total_impressions": total_impressions,
        "total_clicks": total_clicks,
        "total_conversions": total_conversions,
    }

    # 이전 기간 대비 변화율 계산
    if prev_daily_df is not None and not prev_daily_df.empty:
        prev_spend = prev_daily_df["spend"].sum()
        prev_revenue = prev_daily_df["revenue"].sum()
        prev_impressions = prev_daily_df["impressions"].sum()
        prev_clicks = prev_daily_df["clicks"].sum()
        prev_conversions = prev_daily_df["conversions"].sum()

        prev_roas = (prev_revenue / prev_spend * 100) if prev_spend else 0
        prev_cpa = (prev_spend / prev_conversions) if prev_conversions else 0
        prev_ctr = (prev_clicks / prev_impressions * 100) if prev_impressions else 0
        prev_cvr = (prev_conversions / prev_clicks * 100) if prev_clicks else 0

        metrics["delta_spend"] = calculate_delta(total_spend, prev_spend)[0]
        metrics["delta_revenue"] = calculate_delta(total_revenue, prev_revenue)[0]
        metrics["delta_roas"] = round(roas - prev_roas, 1)
        metrics["delta_cpa"] = calculate_delta(cpa, prev_cpa)[0]
        metrics["delta_ctr"] = round(ctr - prev_ctr, 2)
        metrics["delta_cvr"] = round(cvr - prev_cvr, 2)
    else:
        metrics["delta_spend"] = None
        metrics["delta_revenue"] = None
        metrics["delta_roas"] = None
        metrics["delta_cpa"] = None
        metrics["delta_ctr"] = None
        metrics["delta_cvr"] = None

    return metrics


# ===================================================================
# 인사이트 생성
# ===================================================================

def generate_insights(metrics: dict, campaigns_df: pd.DataFrame) -> list[dict]:
    """
    광고 성과 인사이트를 자동 생성합니다.
    각 인사이트는 {'text': str, 'type': 'info'|'success'|'warning'} 형태입니다.
    """
    # 외부 analysis 모듈 사용 시도
    try:
        from src.analysis.metrics import MetricsCalculator

        calc = MetricsCalculator(None)
        if hasattr(calc, "generate_insights"):
            return calc.generate_insights(metrics, campaigns_df)
    except Exception:
        pass

    insights = []

    # ROAS 인사이트
    roas = metrics.get("roas", 0)
    if roas >= 300:
        insights.append(
            {
                "text": f"전체 ROAS가 {roas:.1f}%로 매우 우수합니다. 현재 광고 전략이 효과적으로 작동하고 있습니다.",
                "type": "success",
            }
        )
    elif roas >= 150:
        insights.append(
            {
                "text": f"전체 ROAS가 {roas:.1f}%로 양호한 수준입니다. 추가 최적화를 통해 더 높은 성과를 기대할 수 있습니다.",
                "type": "info",
            }
        )
    else:
        insights.append(
            {
                "text": f"전체 ROAS가 {roas:.1f}%로 목표 대비 낮은 수준입니다. 타겟팅 및 소재 점검이 필요합니다.",
                "type": "warning",
            }
        )

    # CPA 인사이트
    cpa = metrics.get("cpa", 0)
    if cpa > 0:
        insights.append(
            {
                "text": f"평균 전환당 비용(CPA)은 {format_currency_full(cpa)}입니다.",
                "type": "info",
            }
        )

    # 최고/최저 성과 캠페인 인사이트
    if not campaigns_df.empty and "roas" in campaigns_df.columns:
        best = campaigns_df.loc[campaigns_df["roas"].idxmax()]
        worst = campaigns_df.loc[campaigns_df["roas"].idxmin()]

        insights.append(
            {
                "text": (
                    f"최고 성과 캠페인: '{best['campaign_name']}' "
                    f"(ROAS {best['roas']:.1f}%). "
                    f"해당 캠페인의 예산 확대를 검토해 보세요."
                ),
                "type": "success",
            }
        )

        if worst["roas"] < 150:
            insights.append(
                {
                    "text": (
                        f"저조한 캠페인: '{worst['campaign_name']}' "
                        f"(ROAS {worst['roas']:.1f}%). "
                        f"소재 교체 또는 타겟 재설정을 권장합니다."
                    ),
                    "type": "warning",
                }
            )

    # CTR 인사이트
    ctr = metrics.get("ctr", 0)
    if ctr < 1.0:
        insights.append(
            {
                "text": f"전체 CTR이 {ctr:.2f}%로 업계 평균 대비 낮습니다. 광고 소재의 매력도를 높이는 것을 검토하세요.",
                "type": "warning",
            }
        )
    elif ctr >= 2.0:
        insights.append(
            {
                "text": f"전체 CTR이 {ctr:.2f}%로 우수합니다. 현재 광고 소재가 타겟 고객에게 효과적으로 도달하고 있습니다.",
                "type": "success",
            }
        )

    # 전환율 인사이트
    cvr = metrics.get("conversion_rate", 0)
    if cvr >= 5.0:
        insights.append(
            {
                "text": f"전환율이 {cvr:.2f}%로 높은 수준입니다. 랜딩 페이지와 오퍼가 잘 맞아떨어지고 있습니다.",
                "type": "success",
            }
        )
    elif cvr < 2.0:
        insights.append(
            {
                "text": f"전환율이 {cvr:.2f}%로 개선 여지가 있습니다. 랜딩 페이지 최적화를 검토하세요.",
                "type": "warning",
            }
        )

    # ROAS 변화 인사이트
    delta_roas = metrics.get("delta_roas")
    if delta_roas is not None:
        if delta_roas > 0:
            insights.append(
                {
                    "text": f"이전 기간 대비 ROAS가 {delta_roas:+.1f}%p 상승했습니다.",
                    "type": "success",
                }
            )
        elif delta_roas < -10:
            insights.append(
                {
                    "text": f"이전 기간 대비 ROAS가 {delta_roas:+.1f}%p 하락했습니다. 원인 분석이 필요합니다.",
                    "type": "warning",
                }
            )

    return insights


# ===================================================================
# PDF 생성
# ===================================================================

def generate_pdf_report(
    metrics: dict, campaigns_df: pd.DataFrame, daily_df: pd.DataFrame,
    date_start: str, date_end: str, report_type: str,
) -> bytes | None:
    """PDF 리포트를 생성하여 바이트로 반환합니다."""
    try:
        from src.report.pdf_generator import PDFReportGenerator

        generator = PDFReportGenerator()
        pdf_bytes = generator.generate(
            metrics=metrics,
            campaigns=campaigns_df,
            daily=daily_df,
            date_start=date_start,
            date_end=date_end,
            report_type=report_type,
        )
        return pdf_bytes
    except Exception as e:
        st.warning(f"PDF 생성 모듈을 사용할 수 없습니다: {e}")
        return None


# ===================================================================
# 사이드바
# ===================================================================

def render_sidebar() -> dict:
    """사이드바를 렌더링하고 사용자 입력값을 반환합니다."""
    with st.sidebar:
        st.title("Meta 광고 리포트")
        st.markdown("---")

        # 리포트 유형 선택
        report_type = st.radio(
            "리포트 유형",
            options=["주간 리포트", "월간 리포트"],
            index=0,
            horizontal=True,
        )

        st.markdown("---")

        # 날짜 범위 설정
        st.subheader("기간 설정")

        today = datetime.now().date()
        if report_type == "주간 리포트":
            default_start = today - timedelta(days=7)
        else:
            default_start = today - timedelta(days=30)

        col1, col2 = st.columns(2)
        with col1:
            date_start = st.date_input(
                "시작일", value=default_start, max_value=today
            )
        with col2:
            date_end = st.date_input("종료일", value=today, max_value=today)

        if date_start > date_end:
            st.error("시작일은 종료일 이전이어야 합니다.")
            date_start = date_end - timedelta(days=7)

        st.markdown("---")

        # 데이터 새로고침 버튼
        refresh = st.button(
            "데이터 새로고침",
            use_container_width=True,
            type="primary",
        )
        if refresh:
            st.cache_data.clear()

        st.markdown("---")

        # 접속 상태 표시 (데이터 로드 후 업데이트)
        st.subheader("연결 상태")
        status_placeholder = st.empty()

    return {
        "report_type": report_type,
        "date_start": date_start.strftime("%Y-%m-%d"),
        "date_end": date_end.strftime("%Y-%m-%d"),
        "status_placeholder": status_placeholder,
    }


# ===================================================================
# 탭 1: 개요
# ===================================================================

def render_overview_tab(
    metrics: dict,
    daily_df: pd.DataFrame,
    campaigns_df: pd.DataFrame,
    charts: dict,
):
    """개요 탭을 렌더링합니다."""

    # -- KPI 카드 --
    st.subheader("주요 성과 지표 (KPI)")

    cols = st.columns(6)

    # 총 광고비
    with cols[0]:
        delta_spend = metrics.get("delta_spend")
        st.metric(
            label="총 광고비",
            value=format_currency(metrics["total_spend"]),
            delta=f"{delta_spend:+.1f}%" if delta_spend is not None else None,
            delta_color="inverse",  # 광고비 증가는 부정적
        )

    # 총 매출
    with cols[1]:
        delta_rev = metrics.get("delta_revenue")
        st.metric(
            label="총 매출",
            value=format_currency(metrics["total_revenue"]),
            delta=f"{delta_rev:+.1f}%" if delta_rev is not None else None,
        )

    # ROAS
    with cols[2]:
        delta_roas = metrics.get("delta_roas")
        st.metric(
            label="ROAS",
            value=format_roas(metrics["roas"]),
            delta=f"{delta_roas:+.1f}%p" if delta_roas is not None else None,
        )

    # CPA
    with cols[3]:
        delta_cpa = metrics.get("delta_cpa")
        st.metric(
            label="CPA",
            value=format_currency_full(metrics["cpa"]),
            delta=f"{delta_cpa:+.1f}%" if delta_cpa is not None else None,
            delta_color="inverse",  # CPA 증가는 부정적
        )

    # 전환율
    with cols[4]:
        delta_cvr = metrics.get("delta_cvr")
        st.metric(
            label="전환율",
            value=format_percent(metrics["conversion_rate"]),
            delta=f"{delta_cvr:+.2f}%p" if delta_cvr is not None else None,
        )

    # CTR
    with cols[5]:
        delta_ctr = metrics.get("delta_ctr")
        st.metric(
            label="CTR",
            value=format_percent(metrics["ctr"]),
            delta=f"{delta_ctr:+.2f}%p" if delta_ctr is not None else None,
        )

    st.markdown("---")

    # -- 일별 광고비 vs 매출 차트 --
    st.subheader("일별 광고비 vs 매출")
    if not daily_df.empty:
        fig = charts["spend_revenue"](daily_df)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("일별 데이터가 없습니다.")

    st.markdown("---")

    # -- 캠페인 성과 순위 테이블 --
    st.subheader("캠페인 성과 순위")
    if not campaigns_df.empty:
        display_df = campaigns_df.copy()
        display_df = display_df.sort_values("roas", ascending=False).reset_index(
            drop=True
        )
        display_df.index = display_df.index + 1
        display_df.index.name = "순위"

        # 표시용 컬럼 포맷
        formatted = display_df.copy()
        formatted["spend"] = formatted["spend"].apply(format_currency_full)
        formatted["revenue"] = formatted["revenue"].apply(format_currency_full)
        formatted["roas"] = formatted["roas"].apply(lambda v: f"{v:.1f}%")
        formatted["cpa"] = formatted["cpa"].apply(format_currency_full)
        formatted["ctr"] = formatted["ctr"].apply(lambda v: f"{v:.2f}%")
        formatted["conversion_rate"] = formatted["conversion_rate"].apply(
            lambda v: f"{v:.2f}%"
        )

        rename_map = {
            "campaign_name": "캠페인명",
            "spend": "광고비",
            "revenue": "매출",
            "roas": "ROAS",
            "cpa": "CPA",
            "conversions": "전환수",
            "ctr": "CTR",
            "conversion_rate": "전환율",
        }
        cols_to_show = [c for c in rename_map if c in formatted.columns]
        formatted = formatted[cols_to_show].rename(columns=rename_map)
        st.dataframe(formatted, use_container_width=True)
    else:
        st.info("캠페인 데이터가 없습니다.")


# ===================================================================
# 탭 2: 캠페인 분석
# ===================================================================

def render_campaign_tab(
    campaigns_df: pd.DataFrame,
    adsets_df: pd.DataFrame,
    charts: dict,
):
    """캠페인 분석 탭을 렌더링합니다."""

    if campaigns_df.empty:
        st.info("캠페인 데이터가 없습니다.")
        return

    # -- ROAS 순위 수평 막대 차트 --
    st.subheader("캠페인별 ROAS 순위")
    fig_perf = charts["campaign_performance"](campaigns_df)
    st.plotly_chart(fig_perf, use_container_width=True)

    st.markdown("---")

    # -- 비용 효율성 산점도 --
    st.subheader("비용 효율성 분석 (CPA vs ROAS)")
    fig_scatter = charts["cost_efficiency"](campaigns_df)
    st.plotly_chart(fig_scatter, use_container_width=True)

    st.markdown("---")

    # -- 캠페인 상세 테이블 --
    st.subheader("캠페인 상세 데이터")

    display_df = campaigns_df.copy().sort_values("roas", ascending=False).reset_index(drop=True)
    display_df.index = display_df.index + 1

    formatted = display_df.copy()
    formatted["spend"] = formatted["spend"].apply(format_currency_full)
    formatted["revenue"] = formatted["revenue"].apply(format_currency_full)
    formatted["roas"] = formatted["roas"].apply(lambda v: f"{v:.1f}%")
    formatted["cpa"] = formatted["cpa"].apply(format_currency_full)
    formatted["ctr"] = formatted["ctr"].apply(lambda v: f"{v:.2f}%")
    formatted["conversion_rate"] = formatted["conversion_rate"].apply(
        lambda v: f"{v:.2f}%"
    )

    rename_map = {
        "campaign_name": "캠페인명",
        "spend": "광고비",
        "revenue": "매출",
        "roas": "ROAS",
        "cpa": "CPA",
        "conversions": "전환수",
        "conversion_rate": "전환율",
    }
    cols_to_show = [c for c in rename_map if c in formatted.columns]
    formatted = formatted[cols_to_show].rename(columns=rename_map)
    st.dataframe(formatted, use_container_width=True)

    st.markdown("---")

    # -- 광고 세트 분석 --
    st.subheader("광고 세트 분석")

    if adsets_df.empty or "campaign_name" not in adsets_df.columns:
        st.info("광고 세트 데이터가 없습니다.")
        return

    campaign_names = campaigns_df["campaign_name"].tolist()
    selected_campaign = st.selectbox(
        "캠페인 선택",
        options=campaign_names,
        index=0,
    )

    filtered_adsets = adsets_df[
        adsets_df["campaign_name"] == selected_campaign
    ].copy()

    if filtered_adsets.empty:
        st.info(f"'{selected_campaign}' 캠페인에 대한 광고 세트 데이터가 없습니다.")
        return

    filtered_adsets = filtered_adsets.sort_values("roas", ascending=False).reset_index(
        drop=True
    )
    filtered_adsets.index = filtered_adsets.index + 1

    adset_formatted = filtered_adsets.copy()
    adset_formatted["spend"] = adset_formatted["spend"].apply(format_currency_full)
    adset_formatted["revenue"] = adset_formatted["revenue"].apply(
        format_currency_full
    )
    adset_formatted["roas"] = adset_formatted["roas"].apply(lambda v: f"{v:.1f}%")
    adset_formatted["cpa"] = adset_formatted["cpa"].apply(format_currency_full)
    adset_formatted["ctr"] = adset_formatted["ctr"].apply(lambda v: f"{v:.2f}%")
    adset_formatted["conversion_rate"] = adset_formatted["conversion_rate"].apply(
        lambda v: f"{v:.2f}%"
    )

    adset_rename_map = {
        "adset_name": "광고세트명",
        "spend": "광고비",
        "revenue": "매출",
        "roas": "ROAS",
        "cpa": "CPA",
        "conversions": "전환수",
        "ctr": "CTR",
        "conversion_rate": "전환율",
    }
    adset_cols = [c for c in adset_rename_map if c in adset_formatted.columns]
    adset_formatted = adset_formatted[adset_cols].rename(columns=adset_rename_map)
    st.dataframe(adset_formatted, use_container_width=True)


# ===================================================================
# 탭 3: 추세 분석
# ===================================================================

def render_trend_tab(
    daily_df: pd.DataFrame,
    prev_daily_df: pd.DataFrame | None,
    charts: dict,
    metrics: dict,
    prev_metrics: dict | None,
):
    """추세 분석 탭을 렌더링합니다."""

    if daily_df.empty:
        st.info("일별 데이터가 없습니다.")
        return

    # -- ROAS 추세 차트 --
    st.subheader("ROAS 추세")
    fig_roas = charts["roas_trend"](daily_df)
    st.plotly_chart(fig_roas, use_container_width=True)

    st.markdown("---")

    # -- 퍼널 차트 --
    st.subheader("광고 퍼널 분석")
    fig_funnel = charts["funnel"](daily_df)
    st.plotly_chart(fig_funnel, use_container_width=True)

    st.markdown("---")

    # -- 기간 비교 테이블 --
    st.subheader("기간 비교 분석")

    if prev_metrics is None:
        st.info("비교 기간 데이터가 없습니다.")
        return

    comparison_data = {
        "지표": [
            "총 광고비",
            "총 매출",
            "ROAS",
            "CPA",
            "CTR",
            "전환율",
            "노출수",
            "클릭수",
            "전환수",
        ],
        "현재 기간": [
            format_currency_full(metrics["total_spend"]),
            format_currency_full(metrics["total_revenue"]),
            format_roas(metrics["roas"]),
            format_currency_full(metrics["cpa"]),
            format_percent(metrics["ctr"]),
            format_percent(metrics["conversion_rate"]),
            f'{metrics["total_impressions"]:,}',
            f'{metrics["total_clicks"]:,}',
            f'{metrics["total_conversions"]:,}',
        ],
        "이전 기간": [
            format_currency_full(prev_metrics["total_spend"]),
            format_currency_full(prev_metrics["total_revenue"]),
            format_roas(prev_metrics["roas"]),
            format_currency_full(prev_metrics["cpa"]),
            format_percent(prev_metrics["ctr"]),
            format_percent(prev_metrics["conversion_rate"]),
            f'{prev_metrics["total_impressions"]:,}',
            f'{prev_metrics["total_clicks"]:,}',
            f'{prev_metrics["total_conversions"]:,}',
        ],
    }

    # 변화율 계산
    changes = []
    metric_pairs = [
        ("total_spend", True),    # True = 값이므로 %로 표시
        ("total_revenue", True),
        ("roas", False),          # False = 이미 비율, %p 로 표시
        ("cpa", True),
        ("ctr", False),
        ("conversion_rate", False),
        ("total_impressions", True),
        ("total_clicks", True),
        ("total_conversions", True),
    ]

    for key, is_value in metric_pairs:
        curr = metrics.get(key, 0)
        prev = prev_metrics.get(key, 0)
        if is_value:
            if prev != 0:
                pct = ((curr - prev) / abs(prev)) * 100
                changes.append(f"{pct:+.1f}%")
            else:
                changes.append("-")
        else:
            diff = curr - prev
            changes.append(f"{diff:+.2f}%p")

    comparison_data["변화"] = changes

    comparison_df = pd.DataFrame(comparison_data)
    st.dataframe(comparison_df, use_container_width=True, hide_index=True)


# ===================================================================
# 탭 4: 인사이트
# ===================================================================

def render_insights_tab(
    metrics: dict,
    campaigns_df: pd.DataFrame,
    daily_df: pd.DataFrame,
    date_start: str,
    date_end: str,
    report_type: str,
):
    """인사이트 탭을 렌더링합니다."""

    st.subheader("자동 생성 인사이트")
    st.markdown("AI 분석 기반으로 자동 생성된 광고 성과 인사이트입니다.")
    st.markdown("")

    insights = generate_insights(metrics, campaigns_df)

    if not insights:
        st.info("분석할 데이터가 부족합니다.")
    else:
        for insight in insights:
            text = insight["text"]
            insight_type = insight.get("type", "info")

            if insight_type == "success":
                st.success(text)
            elif insight_type == "warning":
                st.warning(text)
            else:
                st.info(text)

    st.markdown("---")

    # -- PDF 다운로드 --
    st.subheader("리포트 다운로드")

    col1, col2 = st.columns([1, 3])
    with col1:
        if st.button("PDF 리포트 다운로드", type="primary", use_container_width=True):
            with st.spinner("PDF 리포트를 생성하는 중..."):
                pdf_bytes = generate_pdf_report(
                    metrics=metrics,
                    campaigns_df=campaigns_df,
                    daily_df=daily_df,
                    date_start=date_start,
                    date_end=date_end,
                    report_type=report_type,
                )
                if pdf_bytes is not None:
                    st.session_state["pdf_bytes"] = pdf_bytes
                    st.session_state["pdf_filename"] = (
                        f"meta_광고리포트_{date_start}_{date_end}.pdf"
                    )
                else:
                    st.error(
                        "PDF 생성에 실패했습니다. PDF 생성 모듈이 설치되어 있는지 확인하세요."
                    )

    # PDF가 세션에 있으면 다운로드 버튼 표시
    if "pdf_bytes" in st.session_state and st.session_state["pdf_bytes"] is not None:
        with col2:
            st.download_button(
                label="생성된 PDF 다운로드",
                data=st.session_state["pdf_bytes"],
                file_name=st.session_state.get(
                    "pdf_filename", "meta_report.pdf"
                ),
                mime="application/pdf",
                use_container_width=True,
            )


# ===================================================================
# 메인 앱
# ===================================================================

def main():
    """대시보드 메인 함수"""

    # --- 사이드바 렌더링 ---
    sidebar_config = render_sidebar()
    date_start = sidebar_config["date_start"]
    date_end = sidebar_config["date_end"]
    report_type = sidebar_config["report_type"]
    status_placeholder = sidebar_config["status_placeholder"]

    # --- 데이터 로드 ---
    try:
        data, data_source = load_data(date_start, date_end)
        data = ensure_dataframes(data)
    except Exception as e:
        st.error(f"데이터 로드 중 오류가 발생했습니다: {e}")
        st.stop()

    daily_df = data["daily"]
    campaigns_df = data["campaigns"]
    adsets_df = data["adsets"]

    # --- 이전 기간 데이터 로드 (비교용) ---
    period_days = (
        datetime.strptime(date_end, "%Y-%m-%d")
        - datetime.strptime(date_start, "%Y-%m-%d")
    ).days + 1
    prev_end = (
        datetime.strptime(date_start, "%Y-%m-%d") - timedelta(days=1)
    ).strftime("%Y-%m-%d")
    prev_start = (
        datetime.strptime(date_start, "%Y-%m-%d") - timedelta(days=period_days)
    ).strftime("%Y-%m-%d")

    try:
        prev_data, _ = load_data(prev_start, prev_end)
        prev_data = ensure_dataframes(prev_data)
        prev_daily_df = prev_data["daily"]
    except Exception:
        prev_daily_df = pd.DataFrame()

    # --- 메트릭 계산 ---
    metrics = compute_summary_metrics(
        daily_df, prev_daily_df if not prev_daily_df.empty else None
    )
    prev_metrics = (
        compute_summary_metrics(prev_daily_df) if not prev_daily_df.empty else None
    )

    # --- 연결 상태 표시 ---
    if "API" in data_source:
        status_placeholder.success(f"**{data_source}** 연결됨")
    else:
        status_placeholder.warning(f"**{data_source}**")

    # --- 차트용 컬럼 보강 ---
    daily_df = _enrich_for_charts(daily_df)
    prev_daily_df = _enrich_for_charts(prev_daily_df)

    # --- 차트 함수 로드 ---
    charts = get_chart_functions()

    # --- 헤더 ---
    st.markdown(
        f"### Meta 광고 성과 대시보드 &mdash; {report_type}"
    )
    st.caption(f"기간: {date_start} ~ {date_end} | 데이터 소스: {data_source}")

    # --- 탭 렌더링 ---
    tab_overview, tab_campaign, tab_trend, tab_insights = st.tabs(
        ["개요", "캠페인 분석", "추세 분석", "인사이트"]
    )

    with tab_overview:
        render_overview_tab(metrics, daily_df, campaigns_df, charts)

    with tab_campaign:
        render_campaign_tab(campaigns_df, adsets_df, charts)

    with tab_trend:
        render_trend_tab(daily_df, prev_daily_df, charts, metrics, prev_metrics)

    with tab_insights:
        render_insights_tab(
            metrics, campaigns_df, daily_df, date_start, date_end, report_type
        )


# ===================================================================
# 엔트리포인트
# ===================================================================

if __name__ == "__main__":
    main()
