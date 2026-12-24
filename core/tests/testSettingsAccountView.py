from django.test import TestCase
from django.urls import reverse

from core.choices import Gender, Height, MaritalStatus, PhysicalStatus
from core.models import MatrimonialProfile, User
from core.service import getBaseMatches


class TestSettingsVisibilityView(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='visibility-user')
        self.candidate = User.objects.create_user(username='visibility-candidate')
        self.userProfile = MatrimonialProfile.objects.create(
            user=self.user,
            gender=Gender.MALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        self.candidateProfile = MatrimonialProfile.objects.create(
            user=self.candidate,
            gender=Gender.FEMALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        self.client.force_login(self.user)

    def testGetShowsCurrentVisibilityAndSettingsNavigation(self):
        response = self.client.get(reverse('core:settings-visibility'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/settings/settings-visibility.html')
        self.assertContains(response, 'Your profile is visible')
        self.assertContains(response, 'Discovery & privacy', html=False)
        self.assertContains(response, 'Delete account')
        self.assertContains(response, 'data-bs-toggle="collapse"')
        self.assertContains(response, 'aria-expanded="true"')
        self.assertContains(response, 'class="accordion-collapse collapse show"')
        self.assertContains(response, 'class="accordion-collapse collapse"')
        self.assertContains(response, 'bi bi-person-gear')
        self.assertContains(response, 'bi bi-person-vcard')
        self.assertContains(response, 'bi bi-trash3')

    def testPauseHidesProfileFromDiscoveryButKeepsAccountAccessible(self):
        self.assertIn(self.userProfile, getBaseMatches(self.candidate))

        response = self.client.post(
            reverse('core:settings-visibility'),
            {'action': 'pause'},
        )

        self.assertRedirects(response, reverse('core:settings-visibility'))
        self.user.refresh_from_db()
        self.assertFalse(self.user.isProfileActive)
        self.assertNotIn(self.userProfile, getBaseMatches(self.candidate))
        self.assertEqual(self.client.get(reverse('core:settings-visibility')).status_code, 200)

    def testResumeMakesProfileDiscoverableAgain(self):
        self.user.isProfileActive = False
        self.user.save(update_fields=['isProfileActive'])

        response = self.client.post(
            reverse('core:settings-visibility'),
            {'action': 'resume'},
        )

        self.assertRedirects(response, reverse('core:settings-visibility'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.isProfileActive)
        self.assertIn(self.userProfile, getBaseMatches(self.candidate))


class TestSettingsDeleteView(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='account-delete-user',
            password='valid-current-password',
        )
        self.client.force_login(self.user)

    def testGetExplainsAccountDeactivationAndRequiresConfirmation(self):
        response = self.client.get(reverse('core:settings-delete'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/settings/settings-delete.html')
        self.assertContains(response, 'Your account and profile data will be retained.')
        self.assertContains(response, 'name="currentPassword"')
        self.assertContains(response, 'name="confirmation"')

    def testWrongPasswordDoesNotDeleteAccount(self):
        response = self.client.post(
            reverse('core:settings-delete'),
            {'currentPassword': 'wrong-password', 'confirmation': 'DEACTIVATE'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        self.assertContains(response, 'Your current password is incorrect.')

    def testDeactivationRequiresExactConfirmationPhrase(self):
        response = self.client.post(
            reverse('core:settings-delete'),
            {'currentPassword': 'valid-current-password', 'confirmation': 'deactivate'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        self.assertContains(response, 'Enter DEACTIVATE exactly')

    def testValidSubmissionDeactivatesAccountAndLogsOut(self):
        response = self.client.post(
            reverse('core:settings-delete'),
            {'currentPassword': 'valid-current-password', 'confirmation': 'DEACTIVATE'},
            follow=True,
        )

        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertRedirects(response, reverse('core:login-view'))
        self.assertContains(response, 'Your account has been deactivated. Your profile data has been retained.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def testAccountSettingRoutesUseShortPaths(self):
        self.assertEqual(reverse('core:settings-visibility'), '/settings/visibility/')
        self.assertEqual(reverse('core:settings-delete'), '/settings/delete/')
