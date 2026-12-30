from django import forms
from django.contrib.auth.forms import UserCreationForm
from decimal import Decimal
from copy import deepcopy
from random import choice
from django.utils.translation import get_language, gettext_lazy as _
from django.utils import timezone

from .models import Event, Gift, Guest, GuestGroup, Payment


class SignupForm(UserCreationForm):
    email = forms.EmailField(label=_("Email address"), max_length=254)

    class Meta(UserCreationForm.Meta):
        fields = ("username", "email")


def currency_choices():
    language = (get_language() or "en").split("-")[0]
    preferred = {
        "he": (Payment.Currency.ILS,),
        "ru": (Payment.Currency.RUB, Payment.Currency.EUR),
    }.get(language, (Payment.Currency.USD,))
    priority = {code: index for index, code in enumerate(preferred)}
    ordered = sorted(Payment.Currency.choices, key=lambda choice: priority.get(choice[0], len(priority)))
    return [(code, f"\u2066{symbol} ({code})\u2069") for code, symbol in ordered]


class GroupIconSelect(forms.RadioSelect):
    template_name = "events/group_icon_select.html"
    option_template_name = "events/group_icon_option.html"


class EventForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["icon"].choices = [("", _("Automatic")), *Event.Icon.choices]
        language = (get_language() or "en").split("-")[0]
        python_format, calendar_format = {
            "he": ("%d/%m/%Y", "d/m/Y"),
            "ru": ("%d.%m.%Y", "d.m.Y"),
        }.get(language, ("%m/%d/%Y", "m/d/Y"))
        date_field = self.fields["event_date"]
        date_field.input_formats = [python_format, "%Y-%m-%d"]
        date_field.widget.format = python_format
        date_field.widget.attrs["data-event-calendar"] = calendar_format

    def clean_icon(self):
        return self.cleaned_data["icon"] or choice(Event.Icon.values)

    def save(self, commit=True):
        if self.instance.pk and self.has_changed():
            self.instance.last_edited_at = timezone.now()
        return super().save(commit=commit)

    class Meta:
        model = Event
        fields = ["name", "icon", "event_date", "venue", "notes"]
        labels = {"name": _("Name"), "icon": _("Event icon"), "event_date": _("Event date"), "venue": _("Venue"), "notes": _("Event notes")}
        widgets = {
            "icon": GroupIconSelect(attrs={"data-event-icons": ""}),
            "event_date": forms.DateInput(format="%Y-%m-%d", attrs={"data-event-calendar": ""}),
            "notes": forms.Textarea(attrs={"rows": 4}),
        }


class GroupForm(forms.ModelForm):
    class Meta:
        model = GuestGroup
        fields = ["name", "icon", "notes"]
        labels = {"name": _("Name"), "icon": _("Group icon"), "notes": _("Group notes")}
        widgets = {"icon": GroupIconSelect(attrs={"class": "icon-picker"}), "notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        order = (
            "family", "hijab-woman", "men-couple", "man-kippah", "black-couple",
            "twins", "asian-woman", "older-man", "friends", "women-couple",
            "mom-son", "mixed-couple", "older-woman", "two-dads", "redhead-man",
            "older-couple", "dad-daughter", "black-man", "hijab-couple", "lady",
            "fair-couple", "black-woman", "generations", "two-moms", "tattoo",
        )
        labels = dict(GuestGroup.Icon.choices)
        icons = [(value, labels[value]) for value in order]
        self.fields["icon"].choices = [("", _("Automatic")), *icons]
        if self.instance.icon not in {value for value, label in icons}:
            self.initial["icon"] = ""

    def clean_icon(self):
        icon = self.cleaned_data["icon"]
        if icon:
            return icon
        groups = GuestGroup.objects.filter(event_id=self.instance.event_id)
        used = set(groups.values_list("icon", flat=True))
        available = [value for value, label in self.fields["icon"].choices if value]
        return choice([value for value in available if value not in used] or available)


class GuestForm(forms.ModelForm):
    class Meta:
        model = Guest
        fields = ["name"]
        labels = {"name": _("Name")}


class GroupGuestEntry(forms.Form):
    extra_payment_limit = 7
    name = forms.CharField(label=_("Name"), max_length=150, required=False)
    payer = forms.BooleanField(label=_("Contributed money"), required=False)
    amount = forms.DecimalField(
        label=_("Amount"), required=False, min_value=Decimal("0.01"), max_digits=12, decimal_places=2,
    )
    method = forms.ChoiceField(label=_("Payment method"), choices=[("", "---------"), *Payment.Method.choices], required=False)
    currency = forms.ChoiceField(label=_("Currency"), choices=Payment.Currency.choices, required=False, widget=forms.Select(attrs={"dir": "ltr"}))
    app_name = forms.CharField(label=_("App name (optional)"), max_length=80, required=False)
    notes = forms.CharField(label=_("Payment note (optional)"), max_length=1000, required=False, widget=forms.Textarea(attrs={"rows": 2}))
    status = forms.ChoiceField(label=_("Payment status"), choices=Payment.Status.choices, initial=Payment.Status.RECEIVED, required=False)
    covered = forms.MultipleChoiceField(label=_("Paid for"), widget=forms.CheckboxSelectMultiple, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["currency"].choices = currency_choices()
        for index in range(1, self.extra_payment_limit + 1):
            for field in ("amount", "method", "currency", "app_name", "notes", "status"):
                self.fields[f"{field}_{index}"] = deepcopy(self.fields[field])

    def extra_payments(self):
        payments = []
        for index in range(1, self.extra_payment_limit + 1):
            fields = {name: self[f"{name}_{index}"] for name in ("amount", "method", "currency", "app_name", "notes", "status")}
            fields["active"] = any(fields[name].value() or fields[name].errors for name in ("amount", "method", "app_name", "notes")) or bool(fields["status"].errors) or fields["status"].value() == Payment.Status.PENDING
            payments.append(fields)
        return payments

    def clean(self):
        data = super().clean()
        if not data.get("payer"):
            return data
        if "name" in data and not data["name"]:
            self.add_error("name", _("This field is required."))
        payments = []
        for index in range(self.extra_payment_limit + 1):
            suffix = f"_{index}" if index else ""
            values = {name: data.get(f"{name}{suffix}") for name in ("amount", "method", "currency", "app_name", "notes", "status")}
            active = index == 0 or any(values[name] for name in ("amount", "method", "app_name", "notes")) or values["status"] == Payment.Status.PENDING
            if not active:
                continue
            for name in ("amount", "method"):
                field = f"{name}{suffix}"
                if field in data and not data[field]:
                    self.add_error(field, _("This field is required."))
            values["currency"] = values["currency"] or Payment.Currency.ILS
            values["status"] = values["status"] or Payment.Status.RECEIVED
            values["app_name"] = (values["app_name"] or "") if values["method"] == Payment.Method.APP else ""
            values["notes"] = values["notes"] or ""
            payments.append(values)
        data["payments"] = payments
        return data


class GroupGuestFormSet(forms.BaseFormSet):
    def add_fields(self, form, index):
        super().add_fields(form, index)
        if self.is_bound:
            form.fields["covered"].choices = [
                (str(row), name)
                for row in range(self.total_form_count())
                if not form.fields["DELETE"].clean(self.data.get(f"{self.prefix}-{row}-DELETE"))
                and (name := self.data.get(f"{self.prefix}-{row}-name", "").strip())
            ]


    def clean(self):
        super().clean()
        if any(self.errors):
            return
        if not any(entry.get("name") and not entry.get("DELETE") for entry in self.cleaned_data):
            raise forms.ValidationError(_("Add at least one guest before saving the group."))


GroupGuestEntries = forms.formset_factory(
    GroupGuestEntry, formset=GroupGuestFormSet, extra=0, min_num=1, validate_min=True,
    max_num=100, validate_max=True, can_delete=True,
)


class GiftForm(forms.ModelForm):
    class Meta:
        model = Gift
        fields = ["description"]
        labels = {"description": _("Note (optional)")}


class PayerChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, guest):
        return f"{guest.name} ({guest.group.name})"


class PaymentForm(forms.ModelForm):
    payer = PayerChoiceField(queryset=Guest.objects.none(), label=_("Payer"))
    currency = forms.ChoiceField(label=_("Currency"), choices=Payment.Currency.choices, required=False, widget=forms.Select(attrs={"dir": "ltr"}))

    def clean_currency(self):
        return self.cleaned_data["currency"] or self.instance.currency

    status = forms.ChoiceField(label=_("Payment status"), choices=Payment.Status.choices, required=False, initial=Payment.Status.RECEIVED)

    def clean_status(self):
        return self.cleaned_data["status"] or self.instance.status

    def clean(self):
        data = super().clean()
        if data.get("method") != Payment.Method.APP:
            data["app_name"] = ""
        return data

    class Meta:
        model = Payment
        fields = ["payer", "amount", "currency", "method", "app_name", "status", "notes", "covered_guests"]
        labels = {"amount": _("Amount"), "method": _("Payment method"), "app_name": _("App name (optional)"), "notes": _("Payment note (optional)"), "covered_guests": _("Paid for")}
        widgets = {"covered_guests": forms.CheckboxSelectMultiple, "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = currency_choices()
        self.fields["currency"].choices = choices
        if not self.instance.pk and "currency" not in (kwargs.get("initial") or {}):
            self.initial["currency"] = choices[0][0]
        if self.instance.pk:
            self.initial["status"] = self.instance.status
        event_id = self.instance.gift.group.event_id
        self.fields["payer"].queryset = Guest.objects.filter(
            group__event_id=event_id,
        ).select_related("group")
        self.fields["covered_guests"].queryset = self.instance.gift.group.guests.all()
