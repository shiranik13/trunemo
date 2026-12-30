from io import BytesIO
import re

from django.http import FileResponse
from django.utils.translation import get_language_bidi, gettext as _
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font


def event_workbook(event, gifts, method, currency="", *, scope=None):
    from .gift_export import build_event_workbook

    workbook = build_event_workbook(event, gifts, method, currency, scope=scope)
    return workbook_download(workbook, event, _("Gifts"))


def guest_workbook(event):
    from .gift_export import FIRST_ROW, HEADER_ROW, headers, prepare, row, style_records

    groups = list(event.groups.prefetch_related("guests"))
    guest_count = sum(len(group.guests.all()) for group in groups)
    scope = _("%(guests)s guests in %(groups)s groups.") % {"guests": guest_count, "groups": len(groups)}
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = _("Guest list")
    prepare(sheet, event, scope, [26, 14, 38, 48],
            _("One row per group. Each guest is listed on a separate line."))
    headers(sheet, HEADER_ROW, [_("Group name"), _("Number of guests"), _("Guest names"), _("Group notes")])
    for index, group in enumerate(groups, FIRST_ROW):
        guests = list(group.guests.all())
        row(sheet, index, [group.name, len(guests), "\n".join(guest.name for guest in guests), group.notes])
        sheet.cell(index, 2).font = Font(name="Arial", size=10, color="3B4834", bold=True)
        sheet.cell(index, 3).alignment = Alignment(horizontal="center", vertical="top", readingOrder=2 if get_language_bidi() else 0)
        sheet.cell(index, 3).number_format = "#,##0"
    last = FIRST_ROW + len(groups) - 1
    style_records(sheet, FIRST_ROW, last, 5, row_border="medium")
    sheet.freeze_panes = f"D{FIRST_ROW}"
    sheet.auto_filter.ref = f"B{HEADER_ROW}:E{max(HEADER_ROW, last)}"
    sheet.print_title_rows = f"1:{HEADER_ROW}"
    sheet.print_area = f"B2:E{max(FIRST_ROW, last)}"

    summary = workbook.create_sheet(_("Event summary"))
    prepare(summary, event, scope, [30, 58], _("Event details and guest counts."))
    for index, values in enumerate([
        [_("Event date"), event.event_date],
        [_("Venue"), event.venue],
        [_("Guest groups"), len(groups)],
        [_("Guests"), guest_count],
        [_("Event notes"), event.notes],
    ], 8):
        row(summary, index, values)
    style_records(summary, 8, 12, 3, row_border="medium")
    if event.event_date:
        summary["C8"].number_format = "dd/mm/yyyy"
    summary.print_area = "B2:C12"
    for tab in (sheet, summary):
        tab.sheet_properties.tabColor = "3B4834"
        tab.page_setup.paperSize = tab.PAPERSIZE_A4
    workbook.active = 0
    return workbook_download(workbook, event, _("Guest list"))


def workbook_download(workbook, event, report_name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", event.name).strip(" .")[:100] or str(event.pk)
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return FileResponse(output, as_attachment=True, filename=f"Trunemo - {name} - {report_name}.xlsx")
