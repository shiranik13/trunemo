from io import BytesIO
import re

from django.http import FileResponse
from django.utils.translation import gettext as _


def event_workbook(event, gifts, method, currency="", *, scope=None):
    from .gift_export import build_event_workbook

    workbook = build_event_workbook(event, gifts, method, currency, scope=scope)
    return workbook_download(workbook, event, _("Gifts"))


def guest_workbook(event):
    from .guest_export import build_guest_workbook

    return workbook_download(build_guest_workbook(event), event, _("Guest list"))


def workbook_download(workbook, event, report_name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", event.name).strip(" .")[:100] or str(event.pk)
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return FileResponse(output, as_attachment=True, filename=f"Trunemo - {name} - {report_name}.xlsx")
