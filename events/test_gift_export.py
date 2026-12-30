from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from .models import Event, GuestGroup, Guest, Gift, Payment


class GiftExportTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="export-owner")
        self.event = Event.objects.create(owner=self.owner, name="Example")
        self.group = GuestGroup.objects.create(event=self.event, name="Family")
        self.a = Guest.objects.create(group=self.group, name="Ari")
        self.b = Guest.objects.create(group=self.group, name="Noa")
        self.gift = Gift.objects.create(group=self.group, description="A shared gift")
        self.gift.recipients.set([self.a, self.b])
        self.client.force_login(self.owner)

    def pay(self, amount=100, *, payer=None, currency="ILS", status="received", method="bit", guests=None, **extra):
        payment = Payment.objects.create(gift=self.gift, payer=payer or self.a, amount=amount, currency=currency, status=status, method=method, **extra)
        payment.covered_guests.set([self.a, self.b] if guests is None else guests)
        return payment

    def export(self, filters=None, language="en"):
        self.client.cookies["django_language"] = language
        response = self.client.get(reverse("event_export", args=[self.event.pk]), filters or {})
        return load_workbook(BytesIO(b"".join(response.streaming_content)))

    def test_split_payments_keep_assignment_and_count_unique_guests(self):
        self.pay(100)
        self.pay(50, payer=self.b, status="pending")
        workbook = self.export()
        self.assertEqual(workbook.sheetnames, ["Event summary", "Gifts by group", "Payment details"])
        self.assertEqual(workbook.active.title, "Event summary")
        details, grouped, summary = workbook.worksheets[2], workbook.worksheets[1], workbook.worksheets[0]
        self.assertEqual(details["D9"].value, "Ari")
        self.assertEqual(details["D10"].value, "Noa")
        self.assertEqual(details["E9"].value, "Ari\nNoa")
        self.assertEqual(details["E10"].value, "Ari\nNoa")
        self.assertEqual(details["F9"].value, 2)
        self.assertEqual(grouped["F9"].value, 2)
        self.assertEqual(summary["C11"].value, 2)
        self.assertEqual(grouped["K9"].value, "A shared gift")
        self.assertTrue(grouped["H9"].value.startswith("=SUMIFS("))
        self.assertIn("$C9", grouped["H9"].value)
        self.assertEqual(grouped["C9"].hyperlink.target, "#'Payment details'!C9")
        self.assertIsNone(details.freeze_panes)
        self.assertEqual(details.auto_filter.ref, "B8:K10")
        self.assertEqual(details["K10"].alignment.wrap_text, True)
        self.assertEqual(len(details.data_validations.dataValidation), 1)
        self.assertEqual(len(details.conditional_formatting), 1)

    def test_no_assignment_is_reported_without_guessing_from_recipients(self):
        self.pay(100, guests=[])
        workbook = self.export()
        self.assertEqual(workbook.worksheets[2]["E9"].value, "Not specified")
        self.assertIsNone(workbook.worksheets[2]["F9"].value)
        self.assertIn("Some payments have no guest assignment", workbook.worksheets[1]["E9"].value)
        self.assertEqual(workbook.worksheets[0]["E11"].value, 1)

    def test_multiple_currencies_and_separate_gifts_keep_stable_identifiers(self):
        self.pay(100)
        self.pay(25, currency="EUR")
        second = Gift.objects.create(group=self.group, description="Another gift")
        Payment.objects.create(gift=second, payer=self.b, amount=50, method="cash", currency="ILS")
        workbook = self.export()
        grouped = workbook.worksheets[1]
        ids = [grouped.cell(index, 3).value for index in range(9, 12)]
        self.assertEqual(ids, [self.gift.pk, self.gift.pk, second.pk])
        self.assertEqual([grouped.cell(index, 7).value for index in range(9, 12)], ["ILS", "EUR", "ILS"])
        self.assertEqual(workbook.active["C10"].value, 2)
        self.assertEqual(workbook.active["E10"].value, 3)
        self.assertEqual(workbook.active["G10"].value, 1)

    def test_filtered_export_explains_scope_on_every_sheet(self):
        self.pay(100)
        self.pay(25, currency="EUR", method="cash")
        workbook = self.export({"q": "Family", "group": self.group.pk, "method": "cash", "currency": "EUR"})
        for sheet in workbook:
            self.assertIn("Filtered report", sheet["B5"].value)
            for term in ("Family", "Cash", "EUR"):
                self.assertIn(term, sheet["B5"].value)
        self.assertEqual(workbook.worksheets[2]["G9"].value, 25)
        self.assertEqual(workbook.worksheets[2].max_row, 9)
        self.assertEqual(workbook.active["B15"].value, "EUR")
        empty = self.export({"method": "paypal"})
        self.assertEqual(empty.worksheets[2].max_row, 8)
        self.assertEqual(empty.active["C10"].value, 0)
        self.assertEqual(empty.active["B15"].value, "No payments recorded")

    def test_foreign_group_payer_is_identified_without_changing_coverage(self):
        other = GuestGroup.objects.create(event=self.event, name="Friends")
        external = Guest.objects.create(group=other, name="Lee")
        self.pay(payer=external, guests=[self.b])
        details = self.export().worksheets[2]
        self.assertEqual(details["D9"].value, "Lee (Friends)")
        self.assertEqual(details["E9"].value, "Noa")
        self.assertEqual(details["F9"].value, 1)

    def test_long_notes_and_formula_like_text_remain_literal(self):
        self.group.name = "=1+1"
        self.group.save()
        self.gift.description = "=SUM(1,2)"
        self.gift.save()
        self.pay(method="app", app_name='Wild*?~"App', notes="=1+1")
        workbook = self.export()
        self.assertEqual(workbook.worksheets[2]["B9"].data_type, "s")
        self.assertEqual(workbook.worksheets[1]["K9"].data_type, "s")
        self.assertEqual(workbook.worksheets[2]["K9"].data_type, "s")
        self.assertIn('Wild~*~?~~""App', workbook.active["D20"].value)
        self.assertTrue(workbook.calculation.fullCalcOnLoad)

    def test_language_direction_and_headings_are_consistent(self):
        self.pay(notes="A long payment note " * 20)
        for language, names in [
            ("en", ["Event summary", "Gifts by group", "Payment details"]),
            ("he", ["סיכום אירוע", "מתנות לפי קבוצה", "פירוט תשלומים"]),
            ("ru", ["Сводка события", "Подарки по группам", "Детали платежей"]),
        ]:
            with self.subTest(language=language):
                workbook = self.export(language=language)
                self.assertEqual(workbook.sheetnames, names)
                for sheet in workbook:
                    self.assertEqual(sheet.sheet_view.rightToLeft, language == "he")
                    self.assertEqual(sheet["B2"].value, sheet.title)
                    self.assertEqual(sheet["B3"].value, self.event.name)
                    self.assertIsNone(sheet.freeze_panes)
                details = workbook.worksheets[2]
                self.assertEqual(details["E9"].alignment.readingOrder, 2 if language == "he" else 0)
                self.assertGreater(details.row_dimensions[9].height, 26)
                self.assertTrue(details["K9"].alignment.wrap_text)
