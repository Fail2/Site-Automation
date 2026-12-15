import csv

from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font

from .models import TestResult


@admin.register(TestResult)
class TestResultAdmin(admin.ModelAdmin):
    """Manage and export automated test results."""

    list_display = (
        "id",
        "site_name",
        "url",
        "passed",
        "comment",
        "created_at",
    )

    list_filter = ("passed", "site_name", "created_at")

    search_fields = ("site_name", "url", "comment")

    ordering = ("-created_at", "-id")

    list_per_page = 25

    date_hierarchy = "created_at"

    actions = ("export_csv", "export_excel")

    export_headers = (
        "ID",
        "Site Name",
        "URL",
        "Status",
        "Comment",
        "Created At",
    )

    @staticmethod
    def safe_text(value: str) -> str:
        """Prevent spreadsheet formula injection."""
        if value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    def get_export_row(
        self,
        result: TestResult,
    ) -> tuple[int | str, ...]:
        """Convert a test result into an exportable row."""
        return (
            result.pk,
            self.safe_text(result.site_name),
            self.safe_text(result.url),
            "PASS" if result.passed else "FAIL",
            self.safe_text(result.comment),
            result.created_at.isoformat(),
        )

    @admin.action(
        description="Export selected results as CSV",
        permissions=["view"],
    )
    def export_csv(
        self,
        request: HttpRequest,
        queryset: QuerySet[TestResult],
    ) -> HttpResponse:
        """Export selected test results as a CSV file."""

        response = HttpResponse(
            content_type="text/csv; charset=utf-8"
        )

        response["Content-Disposition"] = (
            'attachment; filename="test_results.csv"'
        )

        response.write("\ufeff")

        writer = csv.writer(response)
        writer.writerow(self.export_headers)

        for result in queryset.iterator():
            writer.writerow(self.get_export_row(result))

        return response

    @admin.action(
        description="Export selected results as Excel",
        permissions=["view"],
    )
    def export_excel(
        self,
        request: HttpRequest,
        queryset: QuerySet[TestResult],
    ) -> HttpResponse:
        """Export selected test results as an Excel file."""

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Test Results"

        sheet.append(self.export_headers)

        for result in queryset.iterator():
            sheet.append(self.get_export_row(result))

        # Format the header
        for cell in sheet[1]:
            cell.font = Font(bold=True)

        # Freeze the header and enable filtering
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

        # Configure column widths
        column_widths = {
            "A": 10,
            "B": 30,
            "C": 60,
            "D": 15,
            "E": 70,
            "F": 35,
        }

        for column, width in column_widths.items():
            sheet.column_dimensions[column].width = width

        response = HttpResponse(
            content_type=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            )
        )

        response["Content-Disposition"] = (
            'attachment; filename="test_results.xlsx"'
        )

        workbook.save(response)

        return response