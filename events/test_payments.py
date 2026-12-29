from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from .models import Event, Gift, Guest, GuestGroup, Payment
from .queries import event_gifts


class PaymentReceiptTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="payment-owner")
        self.event = Event.objects.create(owner=self.owner, name="Party")
        self.group = GuestGroup.objects.create(event=self.event, name="Family")
        self.guest = Guest.objects.create(group=self.group, name="Ari")
        self.gift = Gift.objects.create(group=self.group)
        self.gift.recipients.add(self.guest)
        self.client.force_login(self.owner)

    def payment_url(self, name="payment_add", payment=None):
        args = [self.event.pk, self.gift.pk]
        if payment:
            args.append(payment.pk)
        return reverse(name, args=args)

    def payload(self, **extra):
        return {"payer": self.guest.pk, "amount": "100.00", "currency": "ILS", "method": "bit", **extra}

    def test_new_methods_and_existing_app_records_round_trip(self):
        for method in ("bit", "paybox", "paypal", "app"):
            with self.subTest(method=method):
                response = self.client.post(self.payment_url(), self.payload(method=method))
                self.assertEqual(response.status_code, 302)
                payment = self.gift.payments.latest("pk")
                self.assertEqual(payment.method, method)
                self.assertEqual(payment.status, Payment.Status.RECEIVED)
        legacy = self.gift.payments.get(method="app")
        response = self.client.post(self.payment_url("payment_edit", legacy), self.payload(method="app", app_name="Another app", notes="Paid by parents"))
        self.assertEqual(response.status_code, 302)
        legacy.refresh_from_db()
        self.assertEqual(legacy.app_name, "Another app")
        self.assertEqual(legacy.notes, "Paid by parents")
        self.assertContains(self.client.get(reverse("gift_detail", args=[self.event.pk, self.gift.pk])), "Other payment app: Another app")
        self.client.post(self.payment_url("payment_edit", legacy), self.payload(method="paybox", app_name="Stale name"))
        legacy.refresh_from_db()
        self.assertEqual(legacy.app_name, "")

    def test_pending_edit_preserves_status_and_receipt_moves_totals(self):
        payment = Payment.objects.create(gift=self.gift, payer=self.guest, amount=100, method="check", status="pending")
        edit_url = self.payment_url("payment_edit", payment)
        self.assertEqual(self.client.get(edit_url).context["form"]["status"].value(), "pending")
        self.client.post(edit_url, self.payload(method="check", amount="120.00"))
        payment.refresh_from_db()
        self.assertEqual(payment.status, "pending")
        stats_url = reverse("event_statistics", args=[self.event.pk])
        self.assertEqual(self.client.get(stats_url).context["total"], [])
        self.assertEqual(self.client.get(stats_url).context["pending_total"], [("₪", Decimal("120.00"))])
        self.client.post(edit_url, self.payload(method="check", amount="120.00", status="received"))
        stats = self.client.get(stats_url)
        self.assertEqual(stats.context["total"], [("₪", Decimal("120.00"))])
        self.assertEqual(stats.context["pending_total"], [])

    def test_totals_keep_pending_separate_by_currency_and_filter(self):
        for amount, currency, method, status in [
            (100, "ILS", "bit", "received"),
            (25, "ILS", "bit", "pending"),
            (50, "EUR", "paybox", "pending"),
            (10, "EUR", "paypal", "received"),
        ]:
            Payment.objects.create(gift=self.gift, payer=self.guest, amount=amount, currency=currency, method=method, status=status)
        gift = event_gifts(self.event, search="Ari").get()
        self.assertEqual(gift.currency_totals, [("₪", Decimal(100)), ("€", Decimal(10))])
        self.assertEqual(gift.pending_currency_totals, [("₪", Decimal(25)), ("€", Decimal(50))])
        response = self.client.get(reverse("event_actions", args=[self.event.pk]), {"method": "bit"})
        self.assertEqual(response.context["results_totals"], [("₪", Decimal(100))])
        self.assertEqual(response.context["pending_totals"], [("₪", Decimal(25))])
        stats = self.client.get(reverse("event_statistics", args=[self.event.pk]), {"currency": "EUR"})
        self.assertEqual(stats.context["total"], [("€", Decimal(10))])
        self.assertEqual(stats.context["pending_total"], [("€", Decimal(50))])
        self.assertEqual(stats.context["breakdown"], [("PayPal", "€", Decimal(10))])
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_group_setup_saves_details_for_each_split_payment(self):
        response = self.client.post(reverse("group_add", args=[self.event.pk]), {
            "name": "Friends", "guests-TOTAL_FORMS": "1", "guests-INITIAL_FORMS": "0",
            "guests-0-name": "Lee", "guests-0-payer": "on",
            "guests-0-amount": "100", "guests-0-method": "bit",
            "guests-0-status": "received", "guests-0-notes": "First part",
            "guests-0-amount_1": "25", "guests-0-method_1": "app",
            "guests-0-app_name_1": "Another app", "guests-0-status_1": "pending",
            "guests-0-notes_1": "Still waiting",
        })
        self.assertEqual(response.status_code, 302)
        gift = GuestGroup.objects.get(name="Friends").gifts.get()
        self.assertEqual(gift.payments.count(), 2)
        pending = gift.payments.get(status="pending")
        self.assertEqual(pending.app_name, "Another app")
        self.assertEqual(pending.notes, "Still waiting")
        self.assertEqual(pending.covered_guests.get().name, "Lee")
        self.assertEqual(gift.payments.get(method="bit").notes, "First part")

    def test_invalid_status_and_incomplete_extra_payment_do_not_save(self):
        response = self.client.post(self.payment_url(), self.payload(status="unexpected"))
        self.assertIn("status", response.context["form"].errors)
        self.assertFalse(self.gift.payments.exists())
        data = {
            "name": "Incomplete", "guests-TOTAL_FORMS": "1", "guests-INITIAL_FORMS": "0",
            "guests-0-name": "Lee", "guests-0-payer": "on",
            "guests-0-amount": "100", "guests-0-method": "cash",
            "guests-0-notes_1": "Missing amount and method",
        }
        response = self.client.post(reverse("group_add", args=[self.event.pk]), data)
        self.assertIn("amount_1", response.context["entries"].forms[0].errors)
        self.assertIn("method_1", response.context["entries"].forms[0].errors)
        self.assertContains(response, "Missing amount and method")
        self.assertFalse(self.event.groups.filter(name="Incomplete").exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            Payment.objects.create(gift=self.gift, payer=self.guest, amount=1, method="cash", status="unexpected")

    def test_export_includes_status_and_safe_notes_with_separate_totals(self):
        Payment.objects.create(gift=self.gift, payer=self.guest, amount=100, method="bit")
        Payment.objects.create(gift=self.gift, payer=self.guest, amount=25, method="app", app_name="=1+1", notes="=2+2", status="pending")
        response = self.client.get(reverse("event_export", args=[self.event.pk]))
        workbook = load_workbook(BytesIO(b"".join(response.streaming_content)))
        sheet = workbook["Payment details"]
        self.assertEqual(sheet["J9"].value, "Received")
        self.assertEqual(sheet["J10"].value, "Pending receipt")
        self.assertEqual(sheet["I10"].value, "Other payment app: =1+1")
        self.assertEqual(sheet["K10"].value, "=2+2")
        self.assertEqual(sheet["I10"].data_type, "s")
        self.assertEqual(sheet["K10"].data_type, "s")
        stats = workbook["Event summary"]
        self.assertEqual(stats["B15"].value, "ILS")
        self.assertTrue(stats["C15"].value.startswith("=SUMIFS("))
        self.assertTrue(stats["D15"].value.startswith("=SUMIFS("))

    def test_pending_only_export_does_not_report_received_money(self):
        Payment.objects.create(gift=self.gift, payer=self.guest, amount=40, method="check", status="pending")
        response = self.client.get(reverse("event_export", args=[self.event.pk]))
        stats = load_workbook(BytesIO(b"".join(response.streaming_content)))["Event summary"]
        self.assertEqual(stats["D14"].value, "Pending receipt")
        self.assertTrue(stats["D15"].value.startswith("=SUMIFS("))
        self.assertEqual(event_gifts(self.event).get().currency_totals, [])

    def test_payment_form_and_notes_render_in_each_language(self):
        payment = Payment.objects.create(gift=self.gift, payer=self.guest, amount=10, method="app", app_name="<script>app</script>", notes="<script>note</script>", status="pending")
        for lang, status_label, method_label in [
            ("en", "Pending receipt", "Other payment app"),
            ("he", "ממתין לקבלה", "אפליקציית תשלום אחרת"),
            ("ru", "Ожидается", "Другое платёжное приложение"),
        ]:
            with self.subTest(language=lang):
                self.client.cookies["django_language"] = lang
                form = self.client.get(reverse("gift_add", args=[self.event.pk, self.group.pk]))
                self.assertContains(form, status_label)
                self.assertContains(form, method_label)
                self.assertContains(form, 'name="notes"')
                detail = self.client.get(reverse("gift_detail", args=[self.event.pk, self.gift.pk]))
                self.assertContains(detail, status_label)
                self.assertContains(detail, "&lt;script&gt;note&lt;/script&gt;")
                self.assertNotContains(detail, "<script>note</script>")
