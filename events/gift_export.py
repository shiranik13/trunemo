"""Readable event reports with explicit payment coverage and linked totals."""
import math
from copy import copy
from collections import defaultdict

from django.utils.translation import get_language_bidi, gettext as _
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter, quote_sheetname
from openpyxl.workbook.properties import CalcProperties
from openpyxl.worksheet.datavalidation import DataValidation

from .models import Payment
from .queries import filter_payments

HEADER_ROW = 8
FIRST_ROW = 9
INK, SAGE, PALE = "3B4834", "DDE5DF", "F6F1E7"
MONEY = '#,##0.00;[Red](#,##0.00);0.00'


def text(cell, value):
    cell.value = str(value)
    cell.data_type = "s"


def row(sheet, number, values, *, fill=None, bold=False):
    lines = 1
    for column, value in enumerate(values, 2):
        cell = sheet.cell(number, column)
        if isinstance(value, str):
            text(cell, value)
        else:
            cell.value = value
        cell.font = Font(name="Arial", size=10, color=INK, bold=bold)
        cell.alignment = Alignment(
            horizontal=("right" if get_language_bidi() else "left") if isinstance(value, str) else "right",
            vertical="center", wrap_text=True, indent=1, readingOrder=2 if get_language_bidi() else 0,
        )
        if fill:
            cell.fill = PatternFill("solid", fgColor=fill)
        width = sheet.column_dimensions[get_column_letter(column)].width
        lines = max(lines, sum(max(1, math.ceil(len(part) / max(1, width * .85))) for part in str(value or "").split("\n")))
    sheet.row_dimensions[number].height = min(409, max(26, 15 * lines + 10))


def banner(sheet, number, value, end, *, size=10, fill=None):
    sheet.merge_cells(start_row=number, start_column=2, end_row=number, end_column=end)
    cell = sheet.cell(number, 2)
    text(cell, value)
    cell.font = Font(name="Arial", size=size, bold=size >= 14 or bool(fill), color=INK)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True,
                               readingOrder=2 if get_language_bidi() else 0)
    if fill:
        sheet.row_dimensions[number].height = 28
        for cells in sheet.iter_rows(min_row=number, max_row=number, min_col=2, max_col=end):
            for item in cells:
                item.fill = PatternFill("solid", fgColor=fill)
                item.border = Border(bottom=Side(style="medium", color="BDCBB2"))


def report_heading(sheet, event, scope, end, note=""):
    """One bounded header, aligned to the table, without floating metrics."""
    for cells in sheet.iter_rows(min_row=1, max_row=7, min_col=2, max_col=end):
        for cell in cells:
            cell.fill = PatternFill("solid", fgColor="FAFBF7")
    banner(sheet, 1, "Trunemo", end, fill=SAGE)
    banner(sheet, 2, sheet.title, end, size=20)
    banner(sheet, 3, event.name, end, size=12)
    banner(sheet, 5, scope, end, size=11)
    if note:
        banner(sheet, 6, note, end)
    for number, height in [(1, 26), (2, 36), (3, 27), (4, 3), (5, 26), (6, 28 if note else 3), (7, 3)]:
        sheet.row_dimensions[number].height = height
    edge = Side(style="thin", color="BDCBB2")
    for number in range(1, 8):
        for column in range(2, end + 1):
            sheet.cell(number, column).border = Border(
                top=edge if number == 1 else Side(), bottom=edge if number == 7 else Side(),
                left=edge if column == 2 else Side(), right=edge if column == end else Side())
    sheet.freeze_panes = None


def prepare(sheet, event, scope, widths, note):
    sheet.sheet_view.rightToLeft = get_language_bidi()
    sheet.sheet_view.showGridLines = False
    sheet.sheet_view.zoomScale = 100
    sheet.column_dimensions["A"].width = 2
    sheet.column_dimensions["A"].hidden = True
    for index, width in enumerate(widths, 2):
        sheet.column_dimensions[get_column_letter(index)].width = width
    end = len(widths) + 1
    report_heading(sheet, event, scope, end, note)
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A3
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    return end


def headers(sheet, number, labels):
    row(sheet, number, labels, fill=SAGE, bold=True)
    for cell in sheet[number][1:len(labels) + 1]:
        cell.fill = PatternFill("solid", fgColor=SAGE)
        cell.font = Font(name="Arial", size=11, bold=True, color=INK)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True,
                                   readingOrder=2 if get_language_bidi() else 0)
        cell.border = Border(bottom=Side(style="medium", color="BDCBB2"))
    sheet.row_dimensions[number].height = max(34, sheet.row_dimensions[number].height)


def finish_table(sheet, end, last):
    sheet.auto_filter.ref = f"B{HEADER_ROW}:{get_column_letter(end)}{max(HEADER_ROW, last)}"
    sheet.freeze_panes = None
    sheet.print_title_rows = f"{HEADER_ROW}:{HEADER_ROW}"
    sheet.print_area = f"B1:{get_column_letter(end)}{max(FIRST_ROW, last)}"
    style_records(sheet, FIRST_ROW, last, end, group_column=3)


def style_records(sheet, first, last, end, *, group_column=None, row_border="thin"):
    """Keep each record readable across long names, notes and split payments."""
    previous_group = None
    for index in range(first, last + 1):
        group = sheet.cell(index, group_column).value if group_column else None
        starts_group = group_column is not None and index > first and group != previous_group
        for column in range(2, end + 1):
            cell = sheet.cell(index, column)
            cell.fill = PatternFill("solid", fgColor="FFFFFF" if index % 2 else "EEF3E8")
            cell.border = Border(
                top=Side(style="medium", color="B9C7AF") if starts_group else Side(),
                bottom=Side(style=row_border, color="CBD5C2"),
                left=Side(style="thin", color="E0E6DA"),
                right=Side(style="thin", color="E0E6DA"),
            )
            alignment = copy(cell.alignment)
            alignment.vertical = "top"
            cell.alignment = alignment
        sheet.row_dimensions[index].height = max(32, sheet.row_dimensions[index].height or 26)
        previous_group = group


def formula(sheet, address, value):
    sheet[address] = value
    sheet[address].number_format = MONEY


def detail_range(details, column, last):
    return "%s!$%s$%s:$%s$%s" % (quote_sheetname(details.title), column, FIRST_ROW, column, max(FIRST_ROW, last))


def payment_sum(details, last, currency_ref, status_ref, *, gift_ref=None, method=None):
    criteria = [detail_range(details, "H", last), currency_ref, detail_range(details, "J", last), status_ref]
    if gift_ref:
        criteria += [detail_range(details, "C", last), gift_ref]
    if method is not None:
        escaped = method.replace("~", "~~").replace("*", "~*").replace("?", "~?").replace('"', '""')
        criteria += [detail_range(details, "I", last), f'"{escaped}"']
    return f'=SUMIFS({detail_range(details, "G", last)},{",".join(criteria)})'


def payer_name(payment):
    payer = payment.payer
    if payer.group_id != payment.gift.group_id:
        return f"{payer.name} ({payer.group.name})"
    return payer.name


def report_scope(method, currency):
    filters = []
    if method:
        filters.append(f"{_('Payment method')}: {dict(Payment.Method.choices)[method]}")
    if currency:
        filters.append(f"{_('Currency')}: {currency}")
    return f"{_('Filtered report')}: {', '.join(filters)}" if filters else _("All gifts and payments")


def build_event_workbook(event, gifts, method="", currency="", *, scope=None):
    scope = scope or report_scope(method, currency)
    payments = list(filter_payments(
        Payment.objects.filter(gift__in=gifts.order_by().values("pk")), method, currency,
    ).select_related("gift__group", "payer__group").prefetch_related(
        "covered_guests",
    ).order_by("gift__group__name", "gift__group_id", "gift_id", "pk"))
    workbook = Workbook()
    summary = workbook.active
    summary.title = _("Event summary")
    grouped = workbook.create_sheet(_("Gifts by group"))
    details = workbook.create_sheet(_("Payment details"))
    workbook.calculation = CalcProperties(calcId=0, calcMode="auto", fullCalcOnLoad=True, forceFullCalc=True)
    workbook.active = 0
    for sheet in workbook:
        sheet.sheet_properties.tabColor = INK

    end = prepare(details, event, scope, [22, 11, 24, 44, 12, 16, 12, 25, 19, 45],
                  _("One row per payment. Guest counts can repeat between payments. No amount is allocated to individual guests."))
    headers(details, HEADER_ROW, [_("Group name"), _("Gift number"), _("Payer"), _("Paid for"),
                                 _("Number of guests"), _("Amount"), _("Currency"), _("Payment method"),
                                 _("Payment status"), _("Payment note")])
    by_gift_currency = defaultdict(list)
    coverage, payment_rows = {}, {}
    for index, payment in enumerate(payments, FIRST_ROW):
        # Missing coverage is unknown; never infer it from the payer or gift recipients.
        people = coverage[payment.pk] = list(payment.covered_guests.all())
        payment_rows[payment.pk] = index
        row(details, index, [
            payment.gift.group.name, payment.gift_id, payer_name(payment),
            "\n".join(guest.name for guest in people) or _("Not specified"),
            len(people) if people else None, payment.amount, payment.currency,
            payment.method_label, str(payment.get_status_display()), payment.notes,
        ], fill="FFFFFF" if index % 2 else "F7F9F5")
        details.cell(index, 7).number_format = MONEY
        by_gift_currency[payment.gift_id, payment.currency].append(payment)
    last = FIRST_ROW + len(payments) - 1
    finish_table(details, end, last)
    if payments:
        status_range = f"J{FIRST_ROW}:J{last}"
        validation = DataValidation(
            type="list", formula1='"' + ",".join(str(label) for label in Payment.Status.labels) + '"',
            allow_blank=False, showErrorMessage=True, errorStyle="stop",
        )
        validation.errorTitle = _("Payment status")
        validation.error = _("Choose a status from the list.")
        details.add_data_validation(validation)
        validation.add(status_range)
        for label, color in [(Payment.Status.RECEIVED.label, SAGE), (Payment.Status.PENDING.label, "FFF2D5")]:
            details.conditional_formatting.add(status_range, CellIsRule(
                operator="equal", formula=['"' + str(label).replace('"', '""') + '"'],
                fill=PatternFill("solid", fgColor=color),
            ))

    end = prepare(grouped, event, scope, [22, 11, 27, 44, 12, 12, 17, 19, 17, 42],
                  _("One row per gift and currency. Guests are counted once within each row; do not add guest counts across rows."))
    headers(grouped, HEADER_ROW, [_("Group name"), _("Gift number"), _("Payers"), _("Paid for"),
                                 _("Unique guests"), _("Currency"), _("Received"), _("Pending receipt"),
                                 _("Recorded total"), _("Gift note")])
    for index, ((gift_id, code), parts) in enumerate(by_gift_currency.items(), FIRST_ROW):
        gift = parts[0].gift
        people = {guest.pk: guest for part in parts for guest in coverage[part.pk]}
        names = "\n".join(guest.name for guest in sorted(people.values(), key=lambda guest: (guest.name, guest.pk)))
        if any(not coverage[part.pk] for part in parts):
            names = "\n".join(filter(None, [names, _("Some payments have no guest assignment")]))
        payers = {part.payer_id: payer_name(part) for part in parts}
        row(grouped, index, [
            gift.group.name, gift_id, "\n".join(payers.values()), names,
            len(people) if people else None, code, None, None, None, gift.description,
        ], fill="FFFFFF" if index % 2 else "F7F9F5")
        formula(grouped, f"H{index}", payment_sum(details, last, f"$G{index}", "H$8", gift_ref=f"$C{index}"))
        formula(grouped, f"I{index}", payment_sum(details, last, f"$G{index}", "I$8", gift_ref=f"$C{index}"))
        formula(grouped, f"J{index}", f"=SUM(H{index}:I{index})")
        grouped.cell(index, 3).hyperlink = f"#{quote_sheetname(details.title)}!C{payment_rows[parts[0].pk]}"
    finish_table(grouped, end, FIRST_ROW + len(by_gift_currency) - 1)

    prepare(summary, event, scope, [27, 24, 24, 24, 22, 24],
            _("Amounts are separate by currency. Received totals exclude pending payments. This file is separate from the website."))
    row(summary, 8, [_("Event date"), event.event_date, None, _("Venue"), event.venue, None])
    summary["C8"].number_format = "dd/mm/yyyy"
    row(summary, 10, [_("Gifts in report"), len({part.gift_id for part in payments}),
                      _("Payments in report"), len(payments), _("Groups in report"), len({part.gift.group_id for part in payments})], fill=PALE, bold=True)
    row(summary, 11, [_("Unique assigned guests"), len({guest.pk for people in coverage.values() for guest in people}),
                      _("Unassigned payments"), sum(not people for people in coverage.values()), None, None])
    summary.row_dimensions[9].hidden = True
    for number in (8, 10, 11):
        style_records(summary, number, number, 7)
        summary.row_dimensions[number].height = max(40, summary.row_dimensions[number].height)
        for column in range(2, 8):
            summary.cell(number, column).alignment = Alignment(
                horizontal="center", vertical="center", wrap_text=True,
                readingOrder=2 if get_language_bidi() else 0)
        for column in (3, 5, 7):
            cell = summary.cell(number, column)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True,
                                       readingOrder=2 if get_language_bidi() else 0)
            if number != 8 and cell.value is not None:
                cell.font = Font(name="Arial", size=14, bold=True, color=INK)
    summary.merge_cells("C8:D8")
    summary.merge_cells("F8:G8")
    summary.merge_cells("E11:G11")
    banner(summary, 13, _("Amounts by currency"), 7, fill=SAGE)
    headers(summary, 14, [_("Currency"), _("Received"), _("Pending receipt"), _("Recorded total"),
                          _("Received payments"), _("Pending payments")])
    codes = [code for code in Payment.Currency.values if any(part.currency == code for part in payments)]
    for index, code in enumerate(codes, 15):
        row(summary, index, [code, None, None, None, None, None], fill=PALE)
        for column in ("C", "D"):
            formula(summary, f"{column}{index}", payment_sum(details, last, f"$B{index}", f"{column}$14"))
        formula(summary, f"E{index}", f"=SUM(C{index}:D{index})")
        for column, status_ref in [("F", "C$14"), ("G", "D$14")]:
            summary[f"{column}{index}"] = (
                f'=COUNTIFS({detail_range(details, "H", last)},$B{index},'
                f'{detail_range(details, "J", last)},{status_ref})'
            )
    if not payments:
        banner(summary, 15, _("No payments recorded"), 7)
    style_records(summary, 15, 14 + len(codes), 7)

    heading = max(18, 17 + len(codes))
    banner(summary, heading, _("Payment breakdown"), 7, fill=SAGE)
    headers(summary, heading + 1, [_("Payment method"), _("Currency"), _("Received"), "", _("Pending receipt"), ""])
    summary.merge_cells(start_row=heading + 1, start_column=4, end_row=heading + 1, end_column=5)
    summary.merge_cells(start_row=heading + 1, start_column=6, end_row=heading + 1, end_column=7)
    methods = list(dict.fromkeys((part.method_label, part.currency) for part in payments))
    for index, (label, code) in enumerate(methods, heading + 2):
        row(summary, index, [label, code, None, None, None, None], fill="FFFFFF" if index % 2 else "F7F9F5")
        summary.merge_cells(start_row=index, start_column=4, end_row=index, end_column=5)
        summary.merge_cells(start_row=index, start_column=6, end_row=index, end_column=7)
        for column in ("D", "F"):
            formula(summary, f"{column}{index}", payment_sum(details, last, f"$C{index}", f"{column}" + "$" + str(heading + 1), method=label))
    style_records(summary, heading + 2, heading + 1 + len(methods), 7)
    bottom = heading + len(methods) + 3
    banner(summary, bottom, _("Change amounts and statuses in Payment details to update the monetary summaries. Changes are not saved to the website."), 7)
    summary.row_dimensions[bottom].height = 36
    for number in range(8, bottom):
        if all(summary.cell(number, column).value is None for column in range(2, 8)):
            summary.row_dimensions[number].hidden = True
    summary.print_area = f"B1:G{bottom}"
    return workbook
