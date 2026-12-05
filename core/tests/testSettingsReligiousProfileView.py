from datetime import date

from django.test import TestCase
from django.urls import reverse

from core.choices import Gender, Height, MaritalStatus, PhysicalStatus, Madhab
from core.models import MatrimonialProfile, ReligiousProfile, User


class TestSettingsReligiousProfileView(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='religious-profile-user')
        self.client.force_login(self.user)

    def createMatrimonialProfile(self, gender):
        return MatrimonialProfile.objects.create(
            user=self.user,
            gender=gender,
            dateOfBirth=date(1990, 1, 1),
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )

    def testRedirectsToMatrimonialSettingsWithoutProfile(self):
        response = self.client.get(reverse('core:settings-religious'))

        self.assertRedirects(
            response,
            reverse('core:settings-matrimonial'),
            fetch_redirect_response=False,
        )

    def testHidesHijabFieldForMaleUser(self):
        self.createMatrimonialProfile(Gender.MALE)

        response = self.client.get(reverse('core:settings-religious'))

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('hijabStatus', response.context['form'].fields)

    def testShowsHijabFieldForFemaleUser(self):
        self.createMatrimonialProfile(Gender.FEMALE)

        response = self.client.get(reverse('core:settings-religious'))

        self.assertEqual(response.status_code, 200)
        self.assertIn('hijabStatus', response.context['form'].fields)

    def testRequiresAuthentication(self):
        self.client.logout()

        response = self.client.get(reverse('core:settings-religious'))

        self.assertRedirects(
            response,
            f'{reverse("core:login-view")}?next={reverse("core:settings-religious")}',
            fetch_redirect_response=False,
        )

    def testRendersReligiousSettingsTemplateAndFormContext(self):
        self.createMatrimonialProfile(Gender.FEMALE)

        response = self.client.get(reverse('core:settings-religious'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/settings/settings-religious-profile.html')
        self.assertIn('form', response.context)
        self.assertIsInstance(response.context['form'].instance, ReligiousProfile)

    def testValidPostCreatesReligiousProfileAndRedirects(self):
        self.createMatrimonialProfile(Gender.FEMALE)

        response = self.client.post(
            reverse('core:settings-religious'),
            {'madhab': Madhab.HANAFI, 'hijabStatus': 'HIJAB'},
        )

        self.assertRedirects(response, reverse('core:settings-religious'))
        religiousProfile = ReligiousProfile.objects.get(user=self.user)
        self.assertEqual(religiousProfile.madhab, Madhab.HANAFI)
        self.assertEqual(religiousProfile.hijabStatus, 'HIJAB')

    def testInvalidPostDoesNotCreateReligiousProfile(self):
        self.createMatrimonialProfile(Gender.FEMALE)

        response = self.client.post(
            reverse('core:settings-religious'),
            {'madhab': 'INVALID'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(ReligiousProfile.objects.filter(user=self.user).exists())
        self.assertIn('madhab', response.context['form'].errors)
