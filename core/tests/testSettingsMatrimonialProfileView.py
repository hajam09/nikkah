from datetime import date

from django.test import TestCase
from django.urls import reverse

from core.choices import Gender, Height, MaritalStatus, PhysicalStatus
from core.forms import MatrimonialProfileForm
from core.models import MatrimonialProfile, User


class TestSettingsMatrimonialProfileView(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='matrimonial-profile-user')
        self.client.force_login(self.user)

    def validProfileData(self):
        nationality = next(
            value for value, _ in MatrimonialProfileForm().fields['nationality'].choices
            if value
        )
        return {
            'gender': Gender.FEMALE,
            'dateOfBirth': '1990-01-01',
            'height': Height.H_122,
            'maritalStatus': MaritalStatus.DIVORCED,
            'physicalStatus': PhysicalStatus.DISABLED,
            'nationality': nationality,
            'children': '0',
        }

    def testRequiresAuthentication(self):
        self.client.logout()

        response = self.client.get(reverse('core:settings-matrimonial'))

        self.assertRedirects(
            response,
            f'{reverse("core:login-view")}?next={reverse("core:settings-matrimonial")}',
            fetch_redirect_response=False,
        )

    def testGetReturnsTemplateAndFormContext(self):
        response = self.client.get(reverse('core:settings-matrimonial'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/settings/settings-matrimonial-profile.html')
        self.assertIn('form', response.context)
        self.assertIsInstance(response.context['form'].instance, MatrimonialProfile)

    def testPostRequiresDateOfBirth(self):
        data = self.validProfileData()
        data.pop('dateOfBirth')

        response = self.client.post(reverse('core:settings-matrimonial'), data)

        self.assertEqual(response.status_code, 200)
        self.assertIn('dateOfBirth', response.context['form'].errors)
        self.assertFalse(MatrimonialProfile.objects.filter(user=self.user).exists())

    def testPostRejectsValuesOutsideChoices(self):
        data = self.validProfileData()
        data.update({
            'gender': 'UNKNOWN',
            'height': '999',
            'physicalStatus': 'UNKNOWN',
        })

        response = self.client.post(reverse('core:settings-matrimonial'), data)

        self.assertEqual(response.status_code, 200)
        for field in ('gender', 'height', 'physicalStatus'):
            with self.subTest(field=field):
                self.assertIn(field, response.context['form'].errors)
        self.assertFalse(MatrimonialProfile.objects.filter(user=self.user).exists())

    def testPostCreatesProfileWithLessCommonValidChoices(self):
        response = self.client.post(
            reverse('core:settings-matrimonial'),
            self.validProfileData(),
        )

        self.assertRedirects(response, reverse('core:settings-matrimonial'))
        profile = MatrimonialProfile.objects.get(user=self.user)
        self.assertEqual(profile.gender, Gender.FEMALE)
        self.assertEqual(profile.dateOfBirth, date(1990, 1, 1))
        self.assertEqual(profile.height, Height.H_122)
        self.assertEqual(profile.maritalStatus, MaritalStatus.DIVORCED)
        self.assertEqual(profile.physicalStatus, PhysicalStatus.DISABLED)

    def testPostUpdatesExistingProfile(self):
        profile = MatrimonialProfile.objects.create(
            user=self.user,
            gender=Gender.MALE,
            dateOfBirth=date(1990, 1, 1),
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
            nationality=self.validProfileData()['nationality'],
        )
        data = self.validProfileData()
        data['dateOfBirth'] = '1991-02-03'

        response = self.client.post(reverse('core:settings-matrimonial'), data)

        self.assertRedirects(response, reverse('core:settings-matrimonial'))
        profile.refresh_from_db()
        self.assertEqual(profile.dateOfBirth, date(1991, 2, 3))
        self.assertEqual(MatrimonialProfile.objects.filter(user=self.user).count(), 1)
