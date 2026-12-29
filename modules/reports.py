
import streamlit as st
import pandas as pd

from io import BytesIO
from datetime import date, timedelta

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)

from modules.applications import get_applications
from modules.opportunities import get_opportunities
from modules.followups import get_followups


def records_to_df(records):
    if not records:
        return pd.DataFrame()

    return pd.DataFrame([dict(record) for record in records])


def filter_by_date(df, column, start_date, end_date):

    if df.empty or column not in df.columns:
        return df.copy()

    result = df.copy()

    result["_filter_date"] = pd.to_datetime(
        result[column],
        errors="coerce"
    )

    result = result[
        result["_filter_date"].dt.date.between(
            start_date,
            end_date
        )
    ]

    return result.drop(columns=["_filter_date"])


def clean_dataframe(df):

    if df.empty:
        return df

    result = df.copy()

    for column in result.columns:

        if pd.api.types.is_datetime64_any_dtype(result[column]):
            result[column] = result[column].dt.strftime("%d-%m-%Y")

        result[column] = result[column].fillna("")

    return result


def generate_excel_report(applications, opportunities, followups):

    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:

        clean_dataframe(applications).to_excel(
            writer,
            sheet_name="Applications",
            index=False
        )

        clean_dataframe(opportunities).to_excel(
            writer,
            sheet_name="Opportunities",
            index=False
        )

        clean_dataframe(followups).to_excel(
            writer,
            sheet_name="Follow-ups",
            index=False
        )

        summary_data = {
            "Metric": [
                "Total Applications",
                "Saved Opportunities",
                "Total Follow-ups",
                "Pending Follow-ups",
                "Completed Follow-ups",
                "Offers Received",
                "Rejected Applications"
            ],
            "Value": [
                len(applications),
                len(opportunities),
                len(followups),
                int((followups["status"] == "Pending").sum())
                if not followups.empty and "status" in followups else 0,
                int((followups["status"] == "Completed").sum())
                if not followups.empty and "status" in followups else 0,
                int((applications["status"] == "Offer Received").sum())
                if not applications.empty and "status" in applications else 0,
                int((applications["status"] == "Rejected").sum())
                if not applications.empty and "status" in applications else 0
            ]
        }

        pd.DataFrame(summary_data).to_excel(
            writer,
            sheet_name="Summary",
            index=False
        )

        # Format column widths
        for worksheet in writer.sheets.values():

            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions

            for column_cells in worksheet.columns:

                max_length = max(
                    len(str(cell.value or ""))
                    for cell in column_cells
                )

                worksheet.column_dimensions[
                    column_cells[0].column_letter
                ].width = min(max_length + 3, 35)

    output.seek(0)

    return output.getvalue()


def generate_pdf_report(
    applications,
    opportunities,
    followups,
    full_name,
    start_date,
    end_date
):

    output = BytesIO()

    document = SimpleDocTemplate(
        output,
        pagesize=landscape(A4),
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30
    )

    styles = getSampleStyleSheet()

    story = []

    story.append(
        Paragraph("ApplyWise - Job Search Report", styles["Title"])
    )

    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            f"Prepared for: {full_name}",
            styles["Normal"]
        )
    )

    story.append(
        Paragraph(
            f"Reporting period: {start_date} to {end_date}",
            styles["Normal"]
        )
    )

    story.append(Spacer(1, 18))

    total = len(applications)

    offers = (
        int((applications["status"] == "Offer Received").sum())
        if total and "status" in applications else 0
    )

    rejected = (
        int((applications["status"] == "Rejected").sum())
        if total and "status" in applications else 0
    )

    pending = (
        int((followups["status"] == "Pending").sum())
        if len(followups) and "status" in followups else 0
    )

    summary = [
        ["Metric", "Value"],
        ["Total Applications", str(total)],
        ["Saved Opportunities", str(len(opportunities))],
        ["Total Follow-ups", str(len(followups))],
        ["Pending Follow-ups", str(pending)],
        ["Offers Received", str(offers)],
        ["Rejected Applications", str(rejected)]
    ]

    summary_table = Table(
        summary,
        colWidths=[3 * inch, 2 * inch]
    )

    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183153")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 7),
        ("ALIGN", (1, 1), (1, -1), "CENTER")
    ]))

    story.append(
        Paragraph("Performance Summary", styles["Heading2"])
    )

    story.append(summary_table)
    story.append(Spacer(1, 20))

    def add_section(title, dataframe, columns):

        story.append(
            Paragraph(title, styles["Heading2"])
        )

        if dataframe.empty:
            story.append(
                Paragraph("No records available.", styles["Normal"])
            )
            story.append(Spacer(1, 12))
            return

        available_columns = [
            column for column in columns
            if column in dataframe.columns
        ]

        table_data = [
            [column.replace("_", " ").title()
             for column in available_columns]
        ]

        for _, row in dataframe[available_columns].iterrows():

            table_data.append([
                str(row[column])[:100]
                if pd.notna(row[column]) else ""
                for column in available_columns
            ])

        widths = [
            (landscape(A4)[0] - 60) / len(available_columns)
        ] * len(available_columns)

        table = Table(
            table_data,
            colWidths=widths,
            repeatRows=1
        )

        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183153")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("PADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "TOP")
        ]))

        story.append(table)
        story.append(Spacer(1, 15))

    add_section(
        "Job Applications",
        applications,
        [
            "company_name",
            "job_title",
            "location",
            "application_date",
            "status"
        ]
    )

    add_section(
        "Saved Opportunities",
        opportunities,
        [
            "company_name",
            "job_title",
            "location",
            "job_type",
            "status"
        ]
    )

    add_section(
        "Follow-up Records",
        followups,
        [
            "company_name",
            "job_title",
            "followup_date",
            "status",
            "note"
        ]
    )

    document.build(story)

    output.seek(0)

    return output.getvalue()


def render_reports(user_id, full_name):

    st.title("Reports & Data Export")
    st.caption(
        "Generate professional reports and export your job-search records."
    )

    applications = records_to_df(get_applications(user_id))
    opportunities = records_to_df(get_opportunities(user_id))
    followups = records_to_df(get_followups(user_id))

    # DATE FILTER
    st.subheader("Report Configuration")

    col1, col2 = st.columns(2)

    today = date.today()

    with col1:
        start_date = st.date_input(
            "Start Date",
            value=today - timedelta(days=365),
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

    filtered_applications = filter_by_date(
        applications,
        "application_date",
        start_date,
        end_date
    )

    filtered_opportunities = filter_by_date(
        opportunities,
        "created_at",
        start_date,
        end_date
    )

    filtered_followups = filter_by_date(
        followups,
        "followup_date",
        start_date,
        end_date
    )

    st.divider()

    # REPORT SUMMARY
    st.subheader("Report Overview")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Applications", len(filtered_applications))
    c2.metric("Opportunities", len(filtered_opportunities))
    c3.metric("Follow-ups", len(filtered_followups))

    offers = (
        int(
            (filtered_applications["status"] == "Offer Received").sum()
        )
        if not filtered_applications.empty else 0
    )

    c4.metric("Offers", offers)

    st.divider()

    # DATA PREVIEW
    st.subheader("Data Preview")

    tab1, tab2, tab3 = st.tabs([
        "Applications",
        "Opportunities",
        "Follow-ups"
    ])

    with tab1:
        st.dataframe(
            clean_dataframe(filtered_applications),
            use_container_width=True,
            hide_index=True
        )

    with tab2:
        st.dataframe(
            clean_dataframe(filtered_opportunities),
            use_container_width=True,
            hide_index=True
        )

    with tab3:
        st.dataframe(
            clean_dataframe(filtered_followups),
            use_container_width=True,
            hide_index=True
        )

    st.divider()

    # DOWNLOADS
    st.subheader("Download Your Reports")

    try:

        excel_data = generate_excel_report(
            filtered_applications,
            filtered_opportunities,
            filtered_followups
        )

        pdf_data = generate_pdf_report(
            filtered_applications,
            filtered_opportunities,
            filtered_followups,
            full_name,
            start_date,
            end_date
        )

        col1, col2 = st.columns(2)

        with col1:

            st.markdown("### Excel Report")

            st.caption(
                "Four worksheets: Summary, Applications, "
                "Opportunities and Follow-ups."
            )

            st.download_button(
                "Download Excel Report",
                data=excel_data,
                file_name="ApplyWise_Report.xlsx",
                mime=(
                    "application/vnd.openxmlformats-officedocument."
                    "spreadsheetml.sheet"
                ),
                use_container_width=True
            )

        with col2:

            st.markdown("### PDF Report")

            st.caption(
                "Professional summary with application, "
                "opportunity and follow-up records."
            )

            st.download_button(
                "Download PDF Report",
                data=pdf_data,
                file_name="ApplyWise_Report.pdf",
                mime="application/pdf",
                use_container_width=True
            )

        st.success("Your reports are ready to download.")

    except Exception as error:

        st.error(f"Unable to generate reports: {error}")
        st.info(
            "Check that openpyxl and reportlab are installed."
        )
