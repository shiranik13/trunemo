from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from events.forms import GroupForm


class InterfaceTests(TestCase):
    def test_legal_and_accessibility_pages_in_each_language(self):
        for language, title, label in (("he", "תנאי שימוש", "התאמות תצוגה"), ("en", "Terms of use", "Display preferences"), ("ru", "Условия использования", "Настройки отображения")):
            with self.subTest(language=language):
                self.client.cookies["django_language"] = language
                terms = self.client.get(reverse("terms"))
                self.assertContains(terms, title)
                self.assertNotContains(terms, "Draft terms for the Trunemo prototype")
                accessibility = self.client.get(reverse("accessibility"))
                self.assertContains(accessibility, reverse("profile") + "#display-preferences-title")
                self.assertNotContains(accessibility, 'data-accessibility-motion')
                self.assertNotContains(accessibility, 'data-accessibility-contrast')

    def test_picker_has_ten_portraits_and_every_asset_resolves(self):
        choices = [(key, label) for key, label in GroupForm().fields["icon"].choices if key]
        self.assertEqual(len(choices), 10)
        for key, label in choices:
            self.assertTrue(finders.find(f"events/group-portraits/{key}.webp"), key)
            self.assertNotIn("elephant", str(label).lower())

    def test_hebrew_profile_uses_hebrew_username_label(self):
        user = get_user_model().objects.create_user(username="profile-label-test")
        self.client.force_login(user)
        self.client.cookies["django_language"] = "he"
        response = self.client.get(reverse("profile"))
        self.assertContains(response, "שם משתמש")
        self.assertNotContains(response, ">Username<")

    def test_display_preferences_are_in_the_authenticated_profile(self):
        url = reverse("profile")
        self.assertEqual(self.client.get(url).status_code, 302)
        user = get_user_model().objects.create_user(username="display-preferences-test")
        self.client.force_login(user)
        for language, heading in (("he", "התאמות תצוגה"), ("en", "Display preferences"), ("ru", "Настройки отображения")):
            self.client.cookies["django_language"] = language
            response = self.client.get(url)
            self.assertContains(response, heading)
            self.assertContains(response, 'data-accessibility-motion', count=1)
            self.assertContains(response, 'data-accessibility-contrast', count=1)
            self.assertContains(response, 'data-accessibility-text', count=1)
