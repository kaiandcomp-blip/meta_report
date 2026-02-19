"""
PDF Report Generator for Meta Ads Reporting System

Generates professional weekly/monthly PDF reports with embedded charts,
formatted tables, and Korean-language insights using fpdf2.
"""

import logging
import os
import tempfile
from datetime import datetime
from typing import Optional

import pandas as pd
from fpdf import FPDF

from src.report.templates import (
    REPORT_TITLE,
    WEEKLY_SUBTITLE,
    MONTHLY_SUBTITLE,
    EXECUTIVE_SUMMARY_TITLE,
    DAILY_TREND_TITLE,
    CAMPAIGN_PERF_TITLE,
    INSIGHTS_TITLE,
    ACTION_ITEMS_TITLE,
    KPI_HEADERS,
    CAMPAIGN_HEADERS,
    KPI_LABELS,
    COVER_COMPANY_PLACEHOLDER,
    COVER_GENERATED_PREFIX,
    COVER_PERIOD_PREFIX,
    EXECUTIVE_KEY_INSIGHTS_TITLE,
    EXECUTIVE_KPI_TABLE_TITLE,
    CAMPAIGN_RANKING_TITLE,
    TOP_PERFORMER_LABEL,
    BOTTOM_PERFORMER_LABEL,
    AUTO_INSIGHTS_TITLE,
    ACTION_ITEMS_PLACEHOLDER,
    CHANGE_UP,
    CHANGE_DOWN,
    CHANGE_FLAT,
    FOOTER_TEXT,
    FOOTER_CONFIDENTIAL,
    PAGE_LABEL,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Color palette for the report
# ---------------------------------------------------------------------------
COLOR_PRIMARY = (24, 119, 242)       # Meta blue
COLOR_PRIMARY_DARK = (16, 80, 170)   # Darker blue for headers
COLOR_SECONDARY = (66, 183, 42)      # Green accent
COLOR_DANGER = (220, 53, 69)         # Red for negative changes
COLOR_TEXT_DARK = (33, 37, 41)       # Near-black text
COLOR_TEXT_MUTED = (108, 117, 125)   # Grey text
COLOR_BG_LIGHT = (248, 249, 250)     # Light grey background
COLOR_BG_TABLE_HEADER = (24, 119, 242)  # Table header background
COLOR_WHITE = (255, 255, 255)
COLOR_BORDER = (222, 226, 230)       # Light border

# ---------------------------------------------------------------------------
# Font configuration
# ---------------------------------------------------------------------------
# macOS system Korean font
_MACOS_CJK_FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
_FONT_FAMILY = "AppleSDGothicNeo"


class PDFReportGenerator:
    """Creates professional weekly/monthly PDF reports for Meta ad campaigns.

    Uses fpdf2 with a macOS system CJK font to render Korean text properly.
    Charts created with plotly are exported to temporary PNG files and embedded
    in the PDF. If kaleido is not installed, chart images are skipped with a
    warning.

    Parameters
    ----------
    report_type : str
        Either ``"weekly"`` or ``"monthly"``.
    """

    def __init__(self, report_type: str = "weekly") -> None:
        if report_type not in ("weekly", "monthly"):
            raise ValueError(f"report_type must be 'weekly' or 'monthly', got '{report_type}'")
        self.report_type = report_type
        self.pdf: Optional[FPDF] = None
        self._temp_files: list[str] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(
        self,
        data: dict,
        metrics: dict,
        insights: list[str],
        charts: dict,
        output_path: str,
    ) -> str:
        """Generate the full PDF report and save it to *output_path*.

        Parameters
        ----------
        data : dict
            Raw DataFrames dict with keys ``account_daily``, ``campaigns``,
            ``adsets``.
        metrics : dict
            Calculated summary metrics dict containing keys like
            ``total_spend``, ``total_revenue``, ``roas``, ``cpa``, ``ctr``,
            ``conversion_rate``, and optionally ``prev_*`` variants for
            period comparison.
        insights : list[str]
            List of Korean insight strings to display.
        charts : dict
            Dict of plotly ``Figure`` objects keyed by chart name
            (e.g. ``spend_revenue``, ``roas_trend``, ``campaign_roas``).
        output_path : str
            File path where the PDF will be saved.

        Returns
        -------
        str
            The absolute path of the generated PDF file.
        """
        self.pdf = FPDF(orientation="P", unit="mm", format="A4")
        self.pdf.set_auto_page_break(auto=True, margin=20)

        self._setup_fonts()

        # Build the report pages
        self._add_cover_page(metrics)
        self._add_executive_summary_page(metrics, insights)
        self._add_daily_trend_page(charts)
        self._add_campaign_performance_page(data, metrics, charts)
        self._add_insights_page(insights)

        # Ensure the output directory exists
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        self.pdf.output(output_path)
        logger.info("PDF report generated: %s", output_path)

        # Clean up temporary chart image files
        self._cleanup_temp_files()

        return os.path.abspath(output_path)

    # ------------------------------------------------------------------
    # Font setup
    # ------------------------------------------------------------------

    def _setup_fonts(self) -> None:
        """Register the macOS system Korean font with fpdf2."""
        if os.path.exists(_MACOS_CJK_FONT):
            self.pdf.add_font(_FONT_FAMILY, "", _MACOS_CJK_FONT)
            self.pdf.add_font(_FONT_FAMILY, "B", _MACOS_CJK_FONT)
            logger.info("Loaded CJK font from %s", _MACOS_CJK_FONT)
        else:
            # Fallback: try to find any available CJK font
            fallback_paths = [
                "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
                "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            ]
            loaded = False
            for path in fallback_paths:
                if os.path.exists(path):
                    self.pdf.add_font(_FONT_FAMILY, "", path)
                    self.pdf.add_font(_FONT_FAMILY, "B", path)
                    logger.info("Loaded fallback CJK font from %s", path)
                    loaded = True
                    break
            if not loaded:
                logger.warning(
                    "No CJK font found. Korean text may not render correctly. "
                    "Expected font at %s",
                    _MACOS_CJK_FONT,
                )
                # Use built-in Helvetica as last resort
                return

    # ------------------------------------------------------------------
    # Page builders
    # ------------------------------------------------------------------

    def _add_cover_page(self, metrics: dict) -> None:
        """Add the title/cover page."""
        self.pdf.add_page()

        # Full-page blue gradient effect via a colored rectangle
        self.pdf.set_fill_color(*COLOR_PRIMARY)
        self.pdf.rect(0, 0, 210, 120, "F")

        # White decorative accent line
        self.pdf.set_fill_color(*COLOR_WHITE)
        self.pdf.rect(20, 115, 170, 0.8, "F")

        # Title
        self.pdf.set_font(_FONT_FAMILY, "B", 32)
        self.pdf.set_text_color(*COLOR_WHITE)
        self.pdf.set_y(35)
        self.pdf.cell(0, 18, REPORT_TITLE, new_x="LMARGIN", new_y="NEXT", align="C")

        # Subtitle (weekly / monthly)
        subtitle = WEEKLY_SUBTITLE if self.report_type == "weekly" else MONTHLY_SUBTITLE
        self.pdf.set_font(_FONT_FAMILY, "", 20)
        self.pdf.set_text_color(220, 230, 255)
        self.pdf.cell(0, 14, subtitle, new_x="LMARGIN", new_y="NEXT", align="C")

        # Report period
        period_start = metrics.get("period_start", "2026.02.10")
        period_end = metrics.get("period_end", "2026.02.16")
        period_str = f"{period_start} ~ {period_end}"

        self.pdf.set_y(80)
        self.pdf.set_font(_FONT_FAMILY, "", 14)
        self.pdf.set_text_color(*COLOR_WHITE)
        self.pdf.cell(0, 10, f"{COVER_PERIOD_PREFIX}: {period_str}", new_x="LMARGIN", new_y="NEXT", align="C")

        # Company / Brand name placeholder
        self.pdf.set_y(145)
        self.pdf.set_font(_FONT_FAMILY, "B", 24)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)
        company = metrics.get("company_name", COVER_COMPANY_PLACEHOLDER)
        self.pdf.cell(0, 16, company, new_x="LMARGIN", new_y="NEXT", align="C")

        # Decorative divider
        self.pdf.set_y(170)
        self.pdf.set_fill_color(*COLOR_PRIMARY)
        self.pdf.rect(85, 170, 40, 1.2, "F")

        # Generated date
        generated_date = datetime.now().strftime("%Y.%m.%d %H:%M")
        self.pdf.set_y(180)
        self.pdf.set_font(_FONT_FAMILY, "", 11)
        self.pdf.set_text_color(*COLOR_TEXT_MUTED)
        self.pdf.cell(0, 8, f"{COVER_GENERATED_PREFIX}: {generated_date}", new_x="LMARGIN", new_y="NEXT", align="C")

        # Footer note
        self.pdf.set_y(250)
        self.pdf.set_font(_FONT_FAMILY, "", 9)
        self.pdf.set_text_color(*COLOR_TEXT_MUTED)
        self.pdf.cell(0, 6, FOOTER_TEXT, new_x="LMARGIN", new_y="NEXT", align="C")
        self.pdf.cell(0, 6, FOOTER_CONFIDENTIAL, new_x="LMARGIN", new_y="NEXT", align="C")

    def _add_executive_summary_page(self, metrics: dict, insights: list[str]) -> None:
        """Add the executive summary page with KPI table and key insights."""
        self.pdf.add_page()
        self._add_header(EXECUTIVE_SUMMARY_TITLE)

        # KPI Summary Table title
        self.pdf.set_y(self.pdf.get_y() + 5)
        self.pdf.set_font(_FONT_FAMILY, "B", 13)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)
        self.pdf.cell(0, 10, EXECUTIVE_KPI_TABLE_TITLE, new_x="LMARGIN", new_y="NEXT")

        # Build KPI table data
        kpi_rows = self._build_kpi_rows(metrics)
        col_widths = [45, 40, 40, 45]
        self._add_table(KPI_HEADERS, kpi_rows, col_widths)

        # Key Insights section
        self.pdf.set_y(self.pdf.get_y() + 10)
        self.pdf.set_font(_FONT_FAMILY, "B", 13)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)
        self.pdf.cell(0, 10, EXECUTIVE_KEY_INSIGHTS_TITLE, new_x="LMARGIN", new_y="NEXT")

        self.pdf.set_font(_FONT_FAMILY, "", 10)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)

        # Show up to 5 insights as bullet points
        display_insights = insights[:5] if len(insights) > 5 else insights
        for insight in display_insights:
            self.pdf.set_x(20)
            # Bullet point with colored marker
            self.pdf.set_fill_color(*COLOR_PRIMARY)
            bullet_y = self.pdf.get_y() + 3
            self.pdf.rect(20, bullet_y, 2.5, 2.5, "F")
            self.pdf.set_x(26)
            self.pdf.multi_cell(160, 7, insight, new_x="LMARGIN", new_y="NEXT")
            self.pdf.set_y(self.pdf.get_y() + 2)

        self._add_page_footer()

    def _add_daily_trend_page(self, charts: dict) -> None:
        """Add the daily trend page with spend/revenue and ROAS charts."""
        self.pdf.add_page()
        self._add_header(DAILY_TREND_TITLE)

        y_position = self.pdf.get_y() + 5

        # Spend / Revenue chart
        spend_revenue_fig = charts.get("spend_revenue")
        if spend_revenue_fig is not None:
            self.pdf.set_y(y_position)
            self.pdf.set_font(_FONT_FAMILY, "B", 11)
            self.pdf.set_text_color(*COLOR_TEXT_DARK)
            self.pdf.cell(0, 8, "광고비 / 매출 추이", new_x="LMARGIN", new_y="NEXT")
            self._add_chart_image(spend_revenue_fig, width=170, height=100)
            y_position = self.pdf.get_y() + 8
        else:
            self.pdf.set_y(y_position)
            self._add_chart_placeholder("광고비 / 매출 추이 차트")
            y_position = self.pdf.get_y() + 8

        # ROAS Trend chart
        roas_fig = charts.get("roas_trend")
        if roas_fig is not None:
            self.pdf.set_y(y_position)
            self.pdf.set_font(_FONT_FAMILY, "B", 11)
            self.pdf.set_text_color(*COLOR_TEXT_DARK)
            self.pdf.cell(0, 8, "ROAS 추이", new_x="LMARGIN", new_y="NEXT")
            self._add_chart_image(roas_fig, width=170, height=100)
        else:
            self.pdf.set_y(y_position)
            self._add_chart_placeholder("ROAS 추이 차트")

        self._add_page_footer()

    def _add_campaign_performance_page(
        self,
        data: dict,
        metrics: dict,
        charts: dict,
    ) -> None:
        """Add the campaign performance page with table, chart, and highlights."""
        self.pdf.add_page()
        self._add_header(CAMPAIGN_PERF_TITLE)

        campaigns_df = data.get("campaigns")
        if campaigns_df is not None and not campaigns_df.empty:
            # Build campaign table rows
            table_rows = self._build_campaign_rows(campaigns_df)
            col_widths = [38, 25, 25, 20, 22, 20, 20]
            self._add_table(CAMPAIGN_HEADERS, table_rows, col_widths)

            # Top / Bottom performer highlights
            self.pdf.set_y(self.pdf.get_y() + 8)
            self._add_performer_highlights(campaigns_df)
        else:
            self.pdf.set_font(_FONT_FAMILY, "", 11)
            self.pdf.set_text_color(*COLOR_TEXT_MUTED)
            self.pdf.cell(0, 10, "캠페인 데이터가 없습니다.", new_x="LMARGIN", new_y="NEXT")

        # Campaign ROAS ranking chart
        campaign_roas_fig = charts.get("campaign_roas")
        if campaign_roas_fig is not None:
            self.pdf.set_y(self.pdf.get_y() + 5)
            self.pdf.set_font(_FONT_FAMILY, "B", 11)
            self.pdf.set_text_color(*COLOR_TEXT_DARK)
            self.pdf.cell(0, 8, CAMPAIGN_RANKING_TITLE, new_x="LMARGIN", new_y="NEXT")
            self._add_chart_image(campaign_roas_fig, width=170, height=90)

        self._add_page_footer()

    def _add_insights_page(self, insights: list[str]) -> None:
        """Add the insights and recommendations page."""
        self.pdf.add_page()
        self._add_header(INSIGHTS_TITLE)

        # Auto-generated insights
        self.pdf.set_y(self.pdf.get_y() + 5)
        self.pdf.set_font(_FONT_FAMILY, "B", 13)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)
        self.pdf.cell(0, 10, AUTO_INSIGHTS_TITLE, new_x="LMARGIN", new_y="NEXT")

        self.pdf.set_font(_FONT_FAMILY, "", 10)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)

        for idx, insight in enumerate(insights, start=1):
            # Numbered insight with background card
            card_y = self.pdf.get_y()
            self.pdf.set_fill_color(*COLOR_BG_LIGHT)
            self.pdf.rect(15, card_y, 180, 12, "F")

            # Number circle
            self.pdf.set_fill_color(*COLOR_PRIMARY)
            self.pdf.set_text_color(*COLOR_WHITE)
            self.pdf.set_font(_FONT_FAMILY, "B", 9)
            circle_x = 18
            circle_y = card_y + 1.5
            self.pdf.rect(circle_x, circle_y, 8, 8, "F")
            self.pdf.set_xy(circle_x, circle_y + 0.5)
            self.pdf.cell(8, 7, str(idx), align="C")

            # Insight text
            self.pdf.set_text_color(*COLOR_TEXT_DARK)
            self.pdf.set_font(_FONT_FAMILY, "", 10)
            self.pdf.set_xy(30, card_y + 1)
            self.pdf.multi_cell(160, 6, insight, new_x="LMARGIN", new_y="NEXT")
            self.pdf.set_y(max(self.pdf.get_y(), card_y + 14))

        # Action Items section
        self.pdf.set_y(self.pdf.get_y() + 10)

        # Divider line
        self.pdf.set_draw_color(*COLOR_BORDER)
        self.pdf.line(15, self.pdf.get_y(), 195, self.pdf.get_y())
        self.pdf.set_y(self.pdf.get_y() + 5)

        self.pdf.set_font(_FONT_FAMILY, "B", 13)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)
        self.pdf.cell(0, 10, ACTION_ITEMS_TITLE, new_x="LMARGIN", new_y="NEXT")

        self.pdf.set_font(_FONT_FAMILY, "", 10)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)

        for item in ACTION_ITEMS_PLACEHOLDER:
            self.pdf.set_x(20)
            # Checkbox style bullet
            check_y = self.pdf.get_y() + 2
            self.pdf.set_draw_color(*COLOR_PRIMARY)
            self.pdf.set_line_width(0.4)
            self.pdf.rect(20, check_y, 4, 4)
            self.pdf.set_x(28)
            self.pdf.cell(0, 8, item, new_x="LMARGIN", new_y="NEXT")

        self._add_page_footer()

    # ------------------------------------------------------------------
    # Helper: header and footer
    # ------------------------------------------------------------------

    def _add_header(self, title: str) -> None:
        """Add a styled page header with the section title.

        Parameters
        ----------
        title : str
            The section title to display.
        """
        # Header background bar
        self.pdf.set_fill_color(*COLOR_PRIMARY)
        self.pdf.rect(0, 0, 210, 28, "F")

        # Title text on the header bar
        self.pdf.set_font(_FONT_FAMILY, "B", 16)
        self.pdf.set_text_color(*COLOR_WHITE)
        self.pdf.set_xy(15, 6)
        self.pdf.cell(0, 16, title)

        # Report type badge
        badge_text = WEEKLY_SUBTITLE if self.report_type == "weekly" else MONTHLY_SUBTITLE
        self.pdf.set_font(_FONT_FAMILY, "", 9)
        badge_w = self.pdf.get_string_width(badge_text) + 8
        self.pdf.set_fill_color(255, 255, 255)
        self.pdf.set_xy(195 - badge_w, 8)
        self.pdf.cell(badge_w, 12, badge_text, new_x="LMARGIN", new_y="NEXT", align="C", fill=True)

        # Reset position below header
        self.pdf.set_y(35)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)

    def _add_page_footer(self) -> None:
        """Add a footer with page number and confidential notice."""
        page_num = self.pdf.page_no()
        self.pdf.set_y(-18)
        self.pdf.set_draw_color(*COLOR_BORDER)
        self.pdf.line(15, self.pdf.get_y(), 195, self.pdf.get_y())
        self.pdf.set_y(-15)
        self.pdf.set_font(_FONT_FAMILY, "", 8)
        self.pdf.set_text_color(*COLOR_TEXT_MUTED)
        self.pdf.cell(0, 6, f"{FOOTER_CONFIDENTIAL}  |  {FOOTER_TEXT}", align="L")
        self.pdf.cell(0, 6, f"{PAGE_LABEL} {page_num}", new_x="LMARGIN", new_y="NEXT", align="R")

    # ------------------------------------------------------------------
    # Helper: tables
    # ------------------------------------------------------------------

    def _add_table(
        self,
        headers: list[str],
        data: list[list[str]],
        col_widths: list[float],
    ) -> None:
        """Add a professionally styled table to the current page.

        Parameters
        ----------
        headers : list[str]
            Column header labels.
        data : list[list[str]]
            List of rows, each row being a list of string cell values.
        col_widths : list[float]
            Width in mm for each column.
        """
        x_start = 15.0

        # Table header row
        self.pdf.set_font(_FONT_FAMILY, "B", 9)
        self.pdf.set_fill_color(*COLOR_BG_TABLE_HEADER)
        self.pdf.set_text_color(*COLOR_WHITE)
        self.pdf.set_draw_color(*COLOR_BG_TABLE_HEADER)
        self.pdf.set_line_width(0.3)

        self.pdf.set_x(x_start)
        for i, header in enumerate(headers):
            self.pdf.cell(
                col_widths[i], 9, header,
                border=1, fill=True, align="C",
            )
        self.pdf.ln()

        # Table data rows
        self.pdf.set_font(_FONT_FAMILY, "", 8)
        self.pdf.set_draw_color(*COLOR_BORDER)

        for row_idx, row in enumerate(data):
            # Alternate row background
            if row_idx % 2 == 0:
                self.pdf.set_fill_color(*COLOR_WHITE)
            else:
                self.pdf.set_fill_color(*COLOR_BG_LIGHT)

            self.pdf.set_text_color(*COLOR_TEXT_DARK)
            self.pdf.set_x(x_start)

            for i, cell_value in enumerate(row):
                align = "L" if i == 0 else "R"
                self.pdf.cell(
                    col_widths[i], 8, str(cell_value),
                    border=1, fill=True, align=align,
                )
            self.pdf.ln()

    # ------------------------------------------------------------------
    # Helper: chart embedding
    # ------------------------------------------------------------------

    def _add_chart_image(self, fig, width: int = 170, height: int = 100) -> None:
        """Export a plotly Figure to a temporary PNG and embed it in the PDF.

        Parameters
        ----------
        fig : plotly.graph_objects.Figure
            The plotly figure to embed.
        width : int
            Display width in mm in the PDF.
        height : int
            Display height in mm in the PDF.
        """
        try:
            import plotly.graph_objects as go  # noqa: F401

            # Create a temporary file for the chart image
            tmp = tempfile.NamedTemporaryFile(
                suffix=".png", delete=False, prefix="meta_report_chart_",
            )
            tmp_path = tmp.name
            tmp.close()
            self._temp_files.append(tmp_path)

            # Export the plotly figure to PNG
            # kaleido (or orca) is required for write_image
            fig.write_image(
                tmp_path,
                width=width * 5,   # Higher resolution for print quality
                height=height * 5,
                scale=2,
            )

            self.pdf.image(tmp_path, x=15, w=width)
            self.pdf.set_y(self.pdf.get_y() + 3)

        except (ImportError, ValueError, OSError) as exc:
            logger.warning(
                "차트 이미지를 내보낼 수 없습니다 (kaleido가 설치되지 않았을 수 있음): %s",
                exc,
            )
            self._add_chart_placeholder("차트를 렌더링할 수 없습니다")

    def _add_chart_placeholder(self, message: str) -> None:
        """Add a grey placeholder box where a chart would be displayed.

        Parameters
        ----------
        message : str
            Message to display inside the placeholder.
        """
        y = self.pdf.get_y()
        self.pdf.set_fill_color(240, 240, 240)
        self.pdf.set_draw_color(*COLOR_BORDER)
        self.pdf.rect(15, y, 180, 60, "DF")
        self.pdf.set_font(_FONT_FAMILY, "", 11)
        self.pdf.set_text_color(*COLOR_TEXT_MUTED)
        self.pdf.set_xy(15, y + 25)
        self.pdf.cell(180, 10, message, align="C")
        self.pdf.set_y(y + 65)

    # ------------------------------------------------------------------
    # Helper: formatting
    # ------------------------------------------------------------------

    @staticmethod
    def _format_currency(value: float) -> str:
        """Format a numeric value as Korean won currency.

        Parameters
        ----------
        value : float
            The monetary value to format.

        Returns
        -------
        str
            Formatted string like ``\\u20a9123,456``.
        """
        if abs(value) >= 1_000_000:
            return f"\u20a9{value / 10000:,.0f}만"
        return f"\u20a9{value:,.0f}"

    @staticmethod
    def _format_percent(value: float) -> str:
        """Format a numeric value as a percentage string.

        Parameters
        ----------
        value : float
            The percentage value (e.g. 3.45 for 3.45%).

        Returns
        -------
        str
            Formatted string like ``3.45%``.
        """
        return f"{value:.2f}%"

    # ------------------------------------------------------------------
    # Helper: KPI table construction
    # ------------------------------------------------------------------

    def _build_kpi_rows(self, metrics: dict) -> list[list[str]]:
        """Build the KPI comparison table rows from the metrics dict.

        Expects metrics to contain current-period values and optionally
        ``prev_*`` keys for the previous period. Computes change percentage
        and direction arrows.

        Parameters
        ----------
        metrics : dict
            Summary metrics dictionary.

        Returns
        -------
        list[list[str]]
            Table rows: [label, current_value, prev_value, change_str].
        """
        kpi_keys = [
            ("total_spend", self._format_currency),
            ("total_revenue", self._format_currency),
            ("roas", lambda v: f"{v:.2f}"),
            ("cpa", self._format_currency),
            ("ctr", self._format_percent),
            ("conversion_rate", self._format_percent),
        ]

        rows: list[list[str]] = []
        for key, fmt_func in kpi_keys:
            label = KPI_LABELS.get(key, key)
            current = metrics.get(key, 0)
            prev_key = f"prev_{key}"
            prev = metrics.get(prev_key, None)

            current_str = fmt_func(current)

            if prev is not None and prev != 0:
                prev_str = fmt_func(prev)
                change_pct = ((current - prev) / abs(prev)) * 100

                # For CPA and spend, lower is better -- but we still show
                # the raw direction (up/down) and let the reader interpret.
                if change_pct > 0.5:
                    arrow = CHANGE_UP
                elif change_pct < -0.5:
                    arrow = CHANGE_DOWN
                else:
                    arrow = CHANGE_FLAT

                change_str = f"{arrow} {abs(change_pct):.1f}%"
            else:
                prev_str = "-"
                change_str = CHANGE_FLAT

            rows.append([label, current_str, prev_str, change_str])

        return rows

    # ------------------------------------------------------------------
    # Helper: campaign table construction
    # ------------------------------------------------------------------

    def _build_campaign_rows(self, campaigns_df: pd.DataFrame) -> list[list[str]]:
        """Build campaign performance table rows from the campaigns DataFrame.

        Parameters
        ----------
        campaigns_df : pd.DataFrame
            Campaign-level data with columns like ``campaign_name``,
            ``spend``, ``purchase_value``, ``roas``, ``cpa``, ``purchases``,
            ``conversion_rate``.

        Returns
        -------
        list[list[str]]
            Table rows for the campaign table.
        """
        rows: list[list[str]] = []
        for _, row in campaigns_df.iterrows():
            name = str(row.get("campaign_name", ""))
            # Truncate long names for table readability
            if len(name) > 18:
                name = name[:16] + ".."

            spend = self._format_currency(float(row.get("spend", 0)))
            revenue = self._format_currency(float(row.get("purchase_value", 0)))
            roas = f"{float(row.get('roas', 0)):.2f}"
            cpa = self._format_currency(float(row.get("cpa", 0)))
            conversions = str(int(row.get("purchases", 0)))
            conv_rate = self._format_percent(float(row.get("conversion_rate", 0)))

            rows.append([name, spend, revenue, roas, cpa, conversions, conv_rate])

        return rows

    # ------------------------------------------------------------------
    # Helper: performer highlights
    # ------------------------------------------------------------------

    def _add_performer_highlights(self, campaigns_df: pd.DataFrame) -> None:
        """Add top and bottom performer highlight boxes.

        Parameters
        ----------
        campaigns_df : pd.DataFrame
            Campaign data sorted or unsorted; will sort by ROAS internally.
        """
        if campaigns_df.empty:
            return

        sorted_df = campaigns_df.sort_values("roas", ascending=False)

        # Top performer
        top = sorted_df.iloc[0]
        self._add_highlight_box(
            label=TOP_PERFORMER_LABEL,
            campaign_name=str(top.get("campaign_name", "")),
            roas=float(top.get("roas", 0)),
            spend=float(top.get("spend", 0)),
            color=COLOR_SECONDARY,
        )

        # Bottom performer (only if more than 1 campaign)
        if len(sorted_df) > 1:
            bottom = sorted_df.iloc[-1]
            self._add_highlight_box(
                label=BOTTOM_PERFORMER_LABEL,
                campaign_name=str(bottom.get("campaign_name", "")),
                roas=float(bottom.get("roas", 0)),
                spend=float(bottom.get("spend", 0)),
                color=COLOR_DANGER,
            )

    def _add_highlight_box(
        self,
        label: str,
        campaign_name: str,
        roas: float,
        spend: float,
        color: tuple,
    ) -> None:
        """Draw a colored highlight card for a campaign.

        Parameters
        ----------
        label : str
            Box label (e.g. top/bottom performer).
        campaign_name : str
            Campaign name to display.
        roas : float
            ROAS value.
        spend : float
            Spend value.
        color : tuple
            RGB color tuple for the left accent bar.
        """
        y = self.pdf.get_y()
        box_h = 18

        # Background
        self.pdf.set_fill_color(*COLOR_BG_LIGHT)
        self.pdf.rect(15, y, 180, box_h, "F")

        # Left accent bar
        self.pdf.set_fill_color(*color)
        self.pdf.rect(15, y, 3, box_h, "F")

        # Label
        self.pdf.set_font(_FONT_FAMILY, "B", 9)
        self.pdf.set_text_color(*color)
        self.pdf.set_xy(22, y + 1)
        self.pdf.cell(50, 7, label)

        # Campaign name
        self.pdf.set_font(_FONT_FAMILY, "", 9)
        self.pdf.set_text_color(*COLOR_TEXT_DARK)
        self.pdf.set_xy(22, y + 8)
        self.pdf.cell(90, 7, campaign_name)

        # ROAS and Spend on the right
        self.pdf.set_font(_FONT_FAMILY, "B", 10)
        self.pdf.set_text_color(*color)
        self.pdf.set_xy(130, y + 2)
        self.pdf.cell(30, 6, f"ROAS {roas:.2f}", align="R")

        self.pdf.set_font(_FONT_FAMILY, "", 9)
        self.pdf.set_text_color(*COLOR_TEXT_MUTED)
        self.pdf.set_xy(130, y + 9)
        self.pdf.cell(30, 6, f"{self._format_currency(spend)}", align="R")

        self.pdf.set_y(y + box_h + 3)

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def _cleanup_temp_files(self) -> None:
        """Remove temporary chart image files created during generation."""
        for path in self._temp_files:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError as exc:
                logger.warning("임시 파일 삭제 실패: %s (%s)", path, exc)
        self._temp_files.clear()
