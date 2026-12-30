"""Guest reports with the compact hierarchy of the approved design."""
import math

from django.utils.translation import get_language_bidi, gettext as _
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .gift_export import text, report_heading, SAGE

INK = "35432E"
RULE = "BDCBB2"


def put(sheet, address, value, *, size=11, bold=False, center=False):
    cell = sheet[address]
    if isinstance(value, str):
        text(cell, value)
    else:
        cell.value = value
    cell.font = Font(name="Arial", size=size, bold=bold, color=INK)
    cell.alignment = Alignment(
        horizontal="center" if center else ("right" if get_language_bidi() else "left"),
        vertical="top", wrap_text=True, indent=0 if center else 1,
        readingOrder=2 if get_language_bidi() else 0,
    )
    return cell


def merged(sheet, address, value, **style):
    sheet.merge_cells(address)
    return put(sheet, address.split(":")[0], value, **style)


def base(sheet, event, widths):
    sheet.sheet_view.rightToLeft = get_language_bidi()
    sheet.sheet_view.showGridLines = False
    sheet.sheet_view.zoomScale = 100
    sheet.column_dimensions["A"].width = 3
    sheet.column_dimensions["A"].hidden = True
    for col, width in enumerate(widths, 2):
        sheet.column_dimensions[get_column_letter(col)].width = width
    report_heading(sheet, event, "", 5)
    sheet.freeze_panes = None
    sheet.sheet_properties.tabColor = INK
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.print_options.horizontalCentered = True


def band(sheet, number, *, fill, end=5, strong=False):
    for col in range(2, end + 1):
        cell = sheet.cell(number, col)
        cell.fill = PatternFill("solid", fgColor=fill)
        cell.border = Border(bottom=Side(style="medium" if strong else "thin", color=RULE),
                             left=Side(style="hair", color="DFE6D8"),
                             right=Side(style="hair", color="DFE6D8"))


def build_guest_workbook(event):
    groups = list(event.groups.prefetch_related("guests"))
    count = sum(len(group.guests.all()) for group in groups)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = _("Guest list")
    base(sheet, event, [24, 13, 35, 37])
    # A single compact line follows natural reading order in each language.
    marker = "\u200f" if get_language_bidi() else ""
    stats = f"{marker}{count} {_('Guests')}     {marker}{len(groups)} {_('Guest groups')}"
    if event.event_date:
        stats += "     " + event.event_date.strftime("%d/%m/%Y")
    text(sheet["B5"], stats)
    for col, label in zip("BCDE", [_("Group name"), _("Number of guests"), _("Guest names"), _("Group notes")]):
        cell = put(sheet, f"{col}8", label, bold=True, center=col == "C")
        cell.alignment = Alignment(horizontal="center",
                                   vertical="center", wrap_text=True,
                                   readingOrder=2 if get_language_bidi() else 0)
    sheet.row_dimensions[8].height = 38
    band(sheet, 8, fill=SAGE, strong=True)
    for cell in sheet[8][1:5]:
        cell.font = Font(name="Arial", size=11, bold=True, color=INK)
    for number, group in enumerate(groups, 9):
        guests = list(group.guests.all())
        values = [group.name, len(guests), "\n".join(g.name for g in guests), group.notes]
        lines = 1
        for col, value, width in zip("BCDE", values, [24, 13, 35, 37]):
            put(sheet, f"{col}{number}", value, bold=col == "B", center=col == "C")
            lines = max(lines, sum(max(1, math.ceil(len(part) / (width * .8))) for part in str(value or "").split("\n")))
        sheet.row_dimensions[number].height = min(409, max(45, lines * 18 + 18))
        band(sheet, number, fill="FFFFFF" if number % 2 else "F3F6EE", strong=True)
    last = max(8, 8 + len(groups))
    sheet.auto_filter.ref = f"B8:E{last}"
    sheet.print_title_rows = "8:8"
    sheet.print_area = f"B1:E{max(9, last)}"

    summary = workbook.create_sheet(_("Event summary"))
    base(summary, event, [27, 45, 1, 1])
    summary.column_dimensions["D"].hidden = True
    summary.column_dimensions["E"].hidden = True
    for number in (5, 6):
        summary.row_dimensions[number].hidden = True
    # A quiet label/value layout rather than another oversized report banner.
    for number, (label, value) in enumerate([
        (_("Event date"), event.event_date), (_("Venue"), event.venue),
        (_("Guest groups"), len(groups)), (_("Guests"), count), (_("Event notes"), event.notes),
    ], 8):
        label_cell = put(summary, f"B{number}", label, bold=True, center=True)
        merged(summary, f"C{number}:E{number}", value, bold=True, center=True)
        band(summary, number, fill="F3F6EE" if number % 2 == 0 else "FFFFFF")
        label_cell.fill = PatternFill("solid", fgColor=SAGE)
        label_cell.font = Font(name="Arial", size=11, bold=True, color=INK)
        summary.row_dimensions[number].height = max(34, 18 * math.ceil(len(str(value or "")) / 35) + 16)
    summary["C8"].number_format = "dd/mm/yyyy"
    summary.print_area = "B1:E12"
    workbook.active = 0
    return workbook
