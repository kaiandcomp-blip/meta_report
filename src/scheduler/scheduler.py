"""주간/월간 리포트 자동 생성 스케줄러."""

from datetime import datetime, timedelta
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
import yaml
import os
import sys

# 프로젝트 루트를 path에 추가
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.api.mock_data import generate_mock_data
from src.analysis.metrics import MetricsCalculator
from src.analysis.charts import (
    create_roas_trend_chart,
    create_spend_revenue_chart,
    create_campaign_performance_chart,
)
from src.report.pdf_generator import PDFReportGenerator


def load_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.yaml")
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def generate_report(report_type: str = "weekly") -> str:
    """리포트를 생성하고 PDF 파일 경로를 반환합니다."""
    today = datetime.now()

    if report_type == "weekly":
        date_start = (today - timedelta(days=7)).strftime("%Y-%m-%d")
        date_end = (today - timedelta(days=1)).strftime("%Y-%m-%d")
        prev_start = (today - timedelta(days=14)).strftime("%Y-%m-%d")
        prev_end = (today - timedelta(days=8)).strftime("%Y-%m-%d")
    else:
        date_start = (today - timedelta(days=30)).strftime("%Y-%m-%d")
        date_end = (today - timedelta(days=1)).strftime("%Y-%m-%d")
        prev_start = (today - timedelta(days=60)).strftime("%Y-%m-%d")
        prev_end = (today - timedelta(days=31)).strftime("%Y-%m-%d")

    # 데이터 수집 (API 또는 Mock)
    try:
        from src.api.meta_client import MetaAdsClient
        client = MetaAdsClient()
        data = {
            "account_daily": client.get_account_insights(date_start, date_end),
            "campaigns": client.get_campaigns(date_start, date_end),
        }
        prev_data = {
            "account_daily": client.get_account_insights(prev_start, prev_end),
        }
    except Exception:
        print(f"[INFO] Mock 데이터를 사용합니다.")
        data = generate_mock_data(date_start, date_end)
        prev_data = generate_mock_data(prev_start, prev_end)

    # 분석 (adsets 데이터로 캠페인별 분석, account_daily로 일별 추이)
    calc = MetricsCalculator()
    adset_data = data.get("adsets", data["account_daily"])
    daily = calc.calculate_daily_summary(adset_data)
    campaign = calc.calculate_campaign_summary(adset_data)
    trend = calc.calculate_roas_trend(adset_data)
    insights = calc.generate_insights(adset_data)

    # 기간 비교 메트릭 계산
    current_totals = daily.sum(numeric_only=True)
    prev_adset_data = prev_data.get("adsets", prev_data["account_daily"])
    prev_daily = calc.calculate_daily_summary(prev_adset_data)
    prev_totals = prev_daily.sum(numeric_only=True)

    metrics = {
        "total_spend": current_totals.get("spend", 0),
        "total_revenue": current_totals.get("purchase_value", 0),
        "roas": current_totals.get("purchase_value", 0) / max(current_totals.get("spend", 1), 1),
        "cpa": current_totals.get("spend", 0) / max(current_totals.get("purchases", 1), 1),
        "ctr": current_totals.get("clicks", 0) / max(current_totals.get("impressions", 1), 1) * 100,
        "conversion_rate": current_totals.get("purchases", 0) / max(current_totals.get("clicks", 1), 1) * 100,
        "prev_total_spend": prev_totals.get("spend", 0),
        "prev_total_revenue": prev_totals.get("purchase_value", 0),
        "prev_roas": prev_totals.get("purchase_value", 0) / max(prev_totals.get("spend", 1), 1),
        "prev_cpa": prev_totals.get("spend", 0) / max(prev_totals.get("purchases", 1), 1),
        "prev_ctr": prev_totals.get("clicks", 0) / max(prev_totals.get("impressions", 1), 1) * 100,
        "prev_conversion_rate": prev_totals.get("purchases", 0) / max(prev_totals.get("clicks", 1), 1) * 100,
    }

    # 차트 생성
    charts = {
        "roas_trend": create_roas_trend_chart(trend),
        "spend_revenue": create_spend_revenue_chart(daily),
        "campaign_roas": create_campaign_performance_chart(campaign),
    }

    # PDF 생성
    output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "output")
    os.makedirs(output_dir, exist_ok=True)
    filename = f"meta_report_{report_type}_{today.strftime('%Y%m%d')}.pdf"
    output_path = os.path.join(output_dir, filename)

    generator = PDFReportGenerator(report_type=report_type)
    result_path = generator.generate(
        data=data,
        metrics=metrics,
        insights=insights,
        charts=charts,
        output_path=output_path,
    )

    print(f"[완료] {report_type} 리포트 생성: {result_path}")
    return result_path


def run_weekly():
    """주간 리포트 생성 작업."""
    print(f"[{datetime.now()}] 주간 리포트 생성 시작...")
    generate_report("weekly")


def run_monthly():
    """월간 리포트 생성 작업."""
    print(f"[{datetime.now()}] 월간 리포트 생성 시작...")
    generate_report("monthly")


def start_scheduler():
    """스케줄러를 시작합니다."""
    config = load_config()
    weekly_day = config.get("report", {}).get("weekly_day", "monday")
    monthly_day = config.get("report", {}).get("monthly_day", 1)

    scheduler = BlockingScheduler(timezone="Asia/Seoul")

    # 매주 월요일 오전 9시 주간 리포트
    scheduler.add_job(
        run_weekly,
        CronTrigger(day_of_week=weekly_day[:3].lower(), hour=9, minute=0),
        id="weekly_report",
        name="주간 리포트 생성",
    )

    # 매월 1일 오전 9시 월간 리포트
    scheduler.add_job(
        run_monthly,
        CronTrigger(day=monthly_day, hour=9, minute=0),
        id="monthly_report",
        name="월간 리포트 생성",
    )

    print("=" * 50)
    print("  Meta 광고 리포트 스케줄러 시작")
    print(f"  주간: 매주 {weekly_day} 09:00")
    print(f"  월간: 매월 {monthly_day}일 09:00")
    print("=" * 50)

    scheduler.start()


if __name__ == "__main__":
    start_scheduler()
