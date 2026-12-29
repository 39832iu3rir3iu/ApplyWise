
import sqlite3
import io
from pathlib import Path
from datetime import date, datetime, timedelta

import streamlit as st
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak
)

from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


# =========================================================
# CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "database" / "applywise.db"

EXPORT_TABLES = [
    "applications",
    "application_followups",
    "job_alert_history",
    "notifications",
    "saved_searches",
    "productivity_goals",
    "resumes",
    "opportunities",
]

DATE_COLUMNS = [
    "application_date",
    "applied_date",
    "created_at",
    "date",
    "posted_date",
    "followup_date",
    "scheduled_date",
    "updated_at",
]


# =========================================================
# DATABASE HELPERS
# =========================================================

def get_connection():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}"
        )

    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def get_table_columns(conn, table_name):
    cursor = conn.execute(
        f'PRAGMA table_info("{table_name}")'
    )
    return [row["name"] for row in cursor.fetchall()]


def get_available_tables(conn):
    rows = conn.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        """
    ).fetchall()

    return {row["name"] for row in rows}


def detect_date_column(columns):
    for column in DATE_COLUMNS:
        if column in columns:
            return column

    for column in columns:
        if "date" in column.lower() or "created" in column.lower():
            return column

    return None


def load_user_data(user_id, start_date=None, end_date=None):
    """
    Load user-specific records from available database tables.
    """

    result = {}

    conn = get_connection()

    try:
        available_tables = get_available_tables(conn)

        for table in EXPORT_TABLES:

            if table not in available_tables:
                continue

            columns = get_table_columns(conn, table)

            if "user_id" not in columns:
                continue

            query = f'SELECT * FROM "{table}" WHERE user_id = ?'
            params = [user_id]

            date_column = detect_date_column(columns)

            if date_column and start_date and end_date:

                query += (
                    f' AND date("{date_column}") '
                    f'BETWEEN date(?) AND date(?)'
                )

                params.extend([
                    start_date.isoformat(),
                    end_date.isoformat()
                ])

            query += " ORDER BY rowid DESC"

            try:
                rows = conn.execute(
                    query, params
                ).fetchall()

                result[table] = pd.DataFrame(
                    [dict(row) for row in rows]
                )

            except sqlite3.Error:
                result[table] = pd.DataFrame()

    finally:
        conn.close()

    return result


# =========================================================
# DATA ANALYSIS
# =========================================================

def get_application_summary(applications):

    if applications.empty:
        return {
            "total": 0,
            "applied": 0,
            "interviews": 0,
            "offers": 0,
            "rejected": 0,
            "response_rate": 0,
            "conversion_rate": 0,
        }

    status_col = next(
        (
            col for col in ["status", "application_status"]
            if col in applications.columns
        ),
        None
    )

    total = len(applications)

    if not status_col:
        return {
            "total": total,
            "applied": total,
            "interviews": 0,
            "offers": 0,
            "rejected": 0,
            "response_rate": 0,
            "conversion_rate": 0,
        }

    statuses = (
        applications[status_col]
        .fillna("Unknown")
        .astype(str)
        .str.strip()
        .str.lower()
    )

    interviews = statuses.str.contains(
        "interview", regex=False
    ).sum()

    offers = statuses.str.contains(
        "offer", regex=False
    ).sum()

    rejected = statuses.str.contains(
        "reject", regex=False
    ).sum()

    responded = interviews + offers + rejected

    return {
        "total": total,
        "applied": total,
        "interviews": int(interviews),
        "offers": int(offers),
        "rejected": int(rejected),
        "response_rate": round(
            (responded / total) * 100, 2
        ) if total else 0,
        "conversion_rate": round(
            (offers / total) * 100, 2
        ) if total else 0,
    }


def create_insights(applications, summary):

    insights = []

    if summary["total"] == 0:
        return ["No application records found for this period."]

    insights.append(
        f"You submitted {summary['total']} applications during this period."
    )

    insights.append(
        f"Your interview count is {summary['interviews']}."
    )

    insights.append(
        f"Your offer conversion rate is {summary['conversion_rate']}%."
    )

    if summary["response_rate"] < 20:
        insights.append(
            "Your response rate is relatively low. "
            "Review job relevance and application quality."
        )
    else:
        insights.append(
            "Your response rate shows encouraging recruitment activity."
        )

    if summary["offers"] > 0:
        insights.append(
            "You have received offer-stage progress. "
            "Continue tracking your application outcomes."
        )

    return insights


# =========================================================
# EXCEL REPORT GENERATOR
# =========================================================

def generate_excel_report(data, summary, insights):

    output = io.BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        summary_df = pd.DataFrame([
            {"Metric": "Total Applications", "Value": summary["total"]},
            {"Metric": "Interviews", "Value": summary["interviews"]},
            {"Metric": "Offers", "Value": summary["offers"]},
            {"Metric": "Rejected", "Value": summary["rejected"]},
            {"Metric": "Response Rate (%)", "Value": summary["response_rate"]},
            {"Metric": "Offer Conversion Rate (%)", "Value": summary["conversion_rate"]},
        ])

        summary_df.to_excel(
            writer,
            sheet_name="Summary",
            index=False
        )

        pd.DataFrame({
            "Insights": insights
        }).to_excel(
            writer,
            sheet_name="Insights",
            index=False
        )

        for table_name, dataframe in data.items():

            if dataframe.empty:
                continue

            sheet_name = table_name[:31]

            dataframe.to_excel(
                writer,
                sheet_name=sheet_name,
                index=False
            )

        workbook = writer.book

        for worksheet in workbook.worksheets:

            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions

            for cell in worksheet[1]:

                cell.font = Font(
                    bold=True,
                    color="FFFFFF"
                )

                cell.fill = PatternFill(
                    start_color="17365D",
                    end_color="17365D",
                    fill_type="solid"
                )

                cell.alignment = Alignment(
                    horizontal="center"
                )

            for column_cells in worksheet.columns:

                max_length = 0
                column_letter = get_column_letter(
                    column_cells[0].column
                )

                for cell in column_cells:

                    try:
                        max_length = max(
                            max_length,
                            len(str(cell.value or ""))
                        )
                    except Exception:
                        pass

                worksheet.column_dimensions[
                    column_letter
                ].width = min(max_length + 3, 40)

    output.seek(0)

    return output.getvalue()


# =========================================================
# PDF REPORT GENERATOR
# =========================================================

def generate_pdf_report(
    summary,
    insights,
    applications,
    start_date,
    end_date
):

    output = io.BytesIO()

    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=35,
        leftMargin=35,
        topMargin=35,
        bottomMargin=35
    )

    styles = getSampleStyleSheet()
    elements = []

    elements.append(
        Paragraph(
            "APPLYWISE",
            styles["Title"]
        )
    )

    elements.append(
        Paragraph(
            "Job Search Performance Report",
            styles["Heading2"]
        )
    )

    elements.append(
        Paragraph(
            f"Report Period: {start_date} to {end_date}",
            styles["Normal"]
        )
    )

    elements.append(Spacer(1, 20))

    summary_data = [
        ["Performance Metric", "Value"],
        ["Total Applications", summary["total"]],
        ["Interviews", summary["interviews"]],
        ["Offers", summary["offers"]],
        ["Rejected", summary["rejected"]],
        ["Response Rate", f'{summary["response_rate"]}%'],
        ["Offer Conversion Rate", f'{summary["conversion_rate"]}%'],
    ]

    summary_table = Table(
        summary_data,
        colWidths=[3.5 * inch, 2 * inch]
    )

    summary_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F2F5F9")),
        ])
    )

    elements.append(summary_table)
    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph(
            "Performance Insights",
            styles["Heading2"]
        )
    )

    for insight in insights:

        elements.append(
            Paragraph(
                f"- {insight}",
                styles["Normal"]
            )
        )

        elements.append(Spacer(1, 6))

    if not applications.empty:

        elements.append(Spacer(1, 15))

        elements.append(
            Paragraph(
                "Recent Applications",
                styles["Heading2"]
            )
        )

        columns = [
            col for col in [
                "company",
                "company_name",
                "job_title",
                "position",
                "status",
                "application_date",
            ]
            if col in applications.columns
        ]

        if columns:

            report_df = applications[columns].head(15).fillna("")

            table_data = [
                [str(col).replace("_", " ").title() for col in columns]
            ]

            for _, row in report_df.iterrows():
                table_data.append([
                    str(value)[:35]
                    for value in row.tolist()
                ])

            app_table = Table(
                table_data,
                repeatRows=1
            )

            app_table.setStyle(
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ])
            )

            elements.append(app_table)

    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph(
            "Generated by ApplyWise | Job Search Intelligence Platform",
            styles["Italic"]
        )
    )

    document.build(elements)

    output.seek(0)

    return output.getvalue()


# =========================================================
# REPORTING PAGE
# =========================================================

def render_reports(user_id):

    st.title("Reports & Export Center")

    st.caption(
        "Analyze your job search performance and export professional reports."
    )

    if user_id is None:
        st.error("Please log in to access your reports.")
        return

    # -----------------------------------------------------
    # DATE FILTER
    # -----------------------------------------------------

    st.subheader("Report Filters")

    col1, col2 = st.columns(2)

    today = date.today()

    with col1:
        start_date = st.date_input(
            "Start Date",
            value=today - timedelta(days=90),
            key="report_start_date"
        )

    with col2:
        end_date = st.date_input(
            "End Date",
            value=today,
            key="report_end_date"
        )

    if start_date > end_date:
        st.error("Start date cannot be after end date.")
        return

    # -----------------------------------------------------
    # LOAD DATA
    # -----------------------------------------------------

    try:
        with st.spinner("Generating your report data..."):
            data = load_user_data(
                user_id,
                start_date,
                end_date
            )

    except Exception as error:
        st.error(f"Unable to load report data: {error}")
        return

    applications = data.get(
        "applications",
        pd.DataFrame()
    )

    followups = data.get(
        "application_followups",
        pd.DataFrame()
    )

    job_alerts = data.get(
        "job_alert_history",
        pd.DataFrame()
    )

    summary = get_application_summary(
        applications
    )

    insights = create_insights(
        applications,
        summary
    )

    # -----------------------------------------------------
    # KPI METRICS
    # -----------------------------------------------------

    st.divider()
    st.subheader("Application Performance")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Applications",
        summary["total"]
    )

    col2.metric(
        "Interviews",
        summary["interviews"]
    )

    col3.metric(
        "Offers",
        summary["offers"]
    )

    col4, col5, col6 = st.columns(3)

    col4.metric(
        "Rejected",
        summary["rejected"]
    )

    col5.metric(
        "Response Rate",
        f'{summary["response_rate"]}%'
    )

    col6.metric(
        "Offer Conversion",
        f'{summary["conversion_rate"]}%'
    )

    # -----------------------------------------------------
    # CHARTS
    # -----------------------------------------------------

    st.divider()
    st.subheader("Application Analytics")

    if not applications.empty:

        status_col = next(
            (
                col for col in ["status", "application_status"]
                if col in applications.columns
            ),
            None
        )

        if status_col:

            status_counts = (
                applications[status_col]
                .fillna("Unknown")
                .astype(str)
                .value_counts()
            )

            st.write("Application Status Distribution")

            st.bar_chart(status_counts)

        company_col = next(
            (
                col for col in ["company", "company_name"]
                if col in applications.columns
            ),
            None
        )

        if company_col:

            company_counts = (
                applications[company_col]
                .fillna("Unknown")
                .astype(str)
                .value_counts()
                .head(10)
            )

            st.write("Top Companies by Applications")

            st.bar_chart(company_counts)

        date_col = detect_date_column(
            list(applications.columns)
        )

        if date_col:

            dates = pd.to_datetime(
                applications[date_col],
                errors="coerce"
            )

            monthly = (
                dates.dropna()
                .dt.to_period("M")
                .astype(str)
                .value_counts()
                .sort_index()
            )

            if not monthly.empty:

                st.write("Monthly Application Trend")

                st.line_chart(monthly)

    else:
        st.info(
            "No application records found for the selected date range."
        )

    # -----------------------------------------------------
    # OTHER DATA OVERVIEW
    # -----------------------------------------------------

    st.divider()
    st.subheader("Other Activity")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Follow-up Records",
        len(followups)
    )

    col2.metric(
        "Job Alert Records",
        len(job_alerts)
    )

    col3.metric(
        "Available Data Tables",
        len(data)
    )

    # -----------------------------------------------------
    # INSIGHTS
    # -----------------------------------------------------

    st.divider()
    st.subheader("Smart Performance Insights")

    for insight in insights:
        st.info(insight)

    # -----------------------------------------------------
    # DATA PREVIEW
    # -----------------------------------------------------

    st.divider()
    st.subheader("Application Records")

    if not applications.empty:
        st.dataframe(
            applications,
            use_container_width=True,
            hide_index=True
        )

    # -----------------------------------------------------
    # EXPORT
    # -----------------------------------------------------

    st.divider()
    st.subheader("Download Your Reports")

    col1, col2 = st.columns(2)

    try:

        pdf_data = generate_pdf_report(
            summary,
            insights,
            applications,
            start_date,
            end_date
        )

        with col1:

            st.download_button(
                label="Download PDF Report",
                data=pdf_data,
                file_name="ApplyWise_Performance_Report.pdf",
                mime="application/pdf",
                use_container_width=True
            )

        excel_data = generate_excel_report(
            data,
            summary,
            insights
        )

        with col2:

            st.download_button(
                label="Download Excel Report",
                data=excel_data,
                file_name="ApplyWise_Complete_Report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )

    except Exception as error:
        st.error(
            f"Report generation failed: {error}"
        )


# Backward-compatible page function name
render_reporting = render_reports
render_reports_page = render_reports
