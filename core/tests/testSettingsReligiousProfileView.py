from datetime import date

from django.test import TestCase
from django.urls import reverse

from core.choices import Gender, Height, MaritalStatus, PhysicalStatus
from core.models import MatrimonialProfile, User


class TestSettingsReligiousProfileView(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='religious-profile-user')
        self.client.force_login(self.user)

    def create_matrimonial_profile(self, gender):
        return MatrimonialProfile.objects.create(
            user=self.user,
            gender=gender,
            dateOfBirth=date(1990, 1, 1),
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )

    def test_redirects_to_matrimonial_settings_without_profile(self):
        response = self.client.get(reverse('core:settings-religious'))

        self.assertRedirects(
            response,
            reverse('core:settings-matrimonial'),
            fetch_redirect_response=False,
        )

    def test_hides_hijab_field_for_male_user(self):
        self.create_matrimonial_profile(Gender.MALE)

        response = self.client.get(reverse('core:settings-religious'))

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('hijabStatus', response.context['form'].fields)

    def test_shows_hijab_field_for_female_user(self):
        self.create_matrimonial_profile(Gender.FEMALE)

        response = self.client.get(reverse('core:settings-religious'))

        self.assertEqual(response.status_code, 200)
        self.assertIn('hijabStatus', response.context['form'].fields)
