from datetime import date, datetime
from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from .models import Event, GuestGroup, Guest


class GuestExportTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="guest-report")
        self.event = Event.objects.create(owner=self.owner, name="Example event", event_date=date(2027, 4, 15), venue="A garden")
        self.group = GuestGroup.objects.create(event=self.event, name="Family", notes="High chair\nVegetarian meals")
        Guest.objects.create(group=self.group, name="Ari")
        Guest.objects.create(group=self.group, name="Noa")
        self.client.force_login(self.owner)

    def export(self, language="en"):
        self.client.cookies["django_language"] = language
        response = self.client.get(reverse("guest_export", args=[self.event.pk]))
        return load_workbook(BytesIO(b"".join(response.streaming_content)))

    def test_groups_keep_counts_names_and_notes_in_separate_columns(self):
        other = GuestGroup.objects.create(event=self.event, name="Friends")
        Guest.objects.create(group=other, name="Ari")
        workbook = self.export()
        self.assertEqual(workbook.sheetnames, ["Guest list", "Event summary"])
        self.assertEqual(workbook.active.title, "Guest list")
        sheet, summary = workbook.worksheets
        self.assertEqual(
            list(sheet.iter_rows(min_row=9, min_col=2, max_col=5, values_only=True)),
            [("Family", 2, "Ari\nNoa", "High chair\nVegetarian meals"), ("Friends", 1, "Ari", None)],
        )
        self.assertEqual(summary["C10"].value, 2)
        self.assertEqual(summary["C11"].value, 3)
        self.assertEqual(summary["C8"].value, datetime(2027, 4, 15))
        self.assertIsNone(sheet.freeze_panes)
        self.assertEqual(sheet.auto_filter.ref, "B8:E10")

    def test_duplicate_names_still_count_as_separate_guests(self):
        Guest.objects.create(group=self.group, name="Ari")
        sheet, summary = self.export().worksheets
        self.assertEqual(sheet["C9"].value, 3)
        self.assertEqual(sheet["D9"].value.splitlines(), ["Ari", "Ari", "Noa"])
        self.assertEqual(summary["C11"].value, 3)

    def test_guest_report_is_localized_and_preserves_readable_long_notes(self):
        self.group.notes = "A long note about the group's seating. " * 15
        self.group.save()
        for lang, names, guest_header in [
            ("en", ["Guest list", "Event summary"], "Guest names"),
            ("he", ["רשימת אורחים", "סיכום אירוע"], "שמות האורחים"),
            ("ru", ["Список гостей", "Сводка события"], "Имена гостей"),
        ]:
            with self.subTest(language=lang):
                workbook = self.export(lang)
                self.assertEqual(workbook.sheetnames, names)
                for sheet in workbook:
                    self.assertEqual(sheet.sheet_view.rightToLeft, lang == "he")
                    self.assertEqual(sheet["B2"].value, sheet.title)
                    self.assertEqual(sheet["B3"].value, self.event.name)
                    self.assertIsNone(sheet.freeze_panes)
                sheet = workbook.worksheets[0]
                self.assertEqual(sheet["D8"].value, guest_header)
                self.assertEqual(sheet["E9"].value, self.group.notes)
                self.assertTrue(sheet["E9"].alignment.wrap_text)
                self.assertGreater(sheet.row_dimensions[9].height, 32)
                self.assertEqual(sheet["D9"].alignment.readingOrder, 2 if lang == "he" else 0)

    def test_formula_like_guest_and_event_text_stays_literal(self):
        self.group.name = "=1+1"
        self.group.notes = "=SUM(1,2)"
        self.group.save()
        Guest.objects.create(group=self.group, name="=1+1")
        self.event.name = "=SUM(1,2)"
        self.event.save()
        workbook = self.export()
        for sheet in workbook:
            self.assertEqual(sheet["B3"].value, "=SUM(1,2)")
            self.assertEqual(sheet["B3"].data_type, "s")
            self.assertFalse(any(cell.data_type == "f" for cells in sheet for cell in cells))
        sheet = workbook.worksheets[0]
        self.assertEqual(sheet["B9"].data_type, "s")
        self.assertEqual(sheet["E9"].data_type, "s")
        self.assertIn("=1+1", sheet["D9"].value)
