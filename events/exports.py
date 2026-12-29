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
    groups = list(event.groups.prefetch_related("guests"))
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = _("Guest list")
    sheet.append([_("Group name"), _("Guests"), _("Group notes")])
    for group in groups:
        sheet.append([group.name, ", ".join(guest.name for guest in group.guests.all()), group.notes])
        for cell in sheet[sheet.max_row]:
            cell.data_type = "s"
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column, width in zip("ABC", (28, 48, 50)):
        sheet.column_dimensions[column].width = width

    summary = workbook.create_sheet(_("Event summary"))
    summary.append([_("Event details"), event.name])
    summary.append([_("Event date"), event.event_date])
    if event.event_date:
        summary["B2"].number_format = "dd/mm/yyyy"
    summary.append([_("Venue"), event.venue])
    summary.append([_("Event notes"), event.notes])
    summary.append([_("Guest groups"), len(groups)])
    summary.append([_("Guests"), sum(len(group.guests.all()) for group in groups)])
    summary.column_dimensions["A"].width = 25
    summary.column_dimensions["B"].width = 56
    for cell in (summary["B1"], summary["B3"], summary["B4"]):
        cell.data_type = "s"
        cell.alignment = Alignment(wrap_text=True)
    for tab in (sheet, summary):
        tab.sheet_view.rightToLeft = get_language_bidi()
        for cell in tab[1]:
            cell.font = Font(bold=True)
    return workbook_download(workbook, event, _("Guest list"))


def workbook_download(workbook, event, report_name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", event.name).strip(" .")[:100] or str(event.pk)
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return FileResponse(output, as_attachment=True, filename=f"Trunemo - {name} - {report_name}.xlsx")
