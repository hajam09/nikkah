from django.test import TestCase
from django.urls import reverse

from core.choices import BlockReason
from core.models import BlockedProfile, User


class TestSettingsBlockedProfilesView(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='blocked-profiles-user')
        self.blockedUser = User.objects.create_user(
            username='blocked-profile',
            first_name='Layla',
            email='layla@example.test',
            phone='123456789',
        )
        self.incomingBlocker = User.objects.create_user(
            username='incoming-blocker',
            first_name='Incoming',
        )
        self.blockedProfile = BlockedProfile.objects.create(
            blocker=self.user,
            blocked=self.blockedUser,
            reason=BlockReason.HARASSMENT,
        )
        BlockedProfile.objects.create(
            blocker=self.incomingBlocker,
            blocked=self.user,
            reason=BlockReason.UNWANTED_CONTACT,
        )
        self.client.force_login(self.user)

    def testGetReturnsBlockedProfilesOwnedByCurrentUser(self):
        response = self.client.get(reverse('core:settings-blocked'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/settings/settings-blocked-profiles.html')
        self.assertEqual(list(response.context['blockedProfiles']), [self.blockedProfile])
        self.assertContains(response, 'Layla')
        self.assertContains(response, 'Harassment')
        self.assertNotContains(response, 'Incoming')
        self.assertNotContains(response, self.incomingBlocker.username)

    def testBlockedProfilePageDoesNotExposeContactOrProfileLinks(self):
        response = self.client.get(reverse('core:settings-blocked'))

        self.assertNotContains(response, self.blockedUser.email)
        self.assertNotContains(response, self.blockedUser.phone)
        self.assertNotContains(response, 'mailto:')
        self.assertNotContains(response, 'tel:')
        self.assertNotContains(
            response,
            reverse('core:profile-view', kwargs={'pk': self.blockedUser.pk}),
        )

    def testGetWithoutBlockedProfilesShowsEmptyState(self):
        self.blockedProfile.delete()

        response = self.client.get(reverse('core:settings-blocked'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "You haven't blocked any profiles.")

    def testViewRequiresLogin(self):
        self.client.logout()

        response = self.client.get(reverse('core:settings-blocked'))

        self.assertRedirects(
            response,
            f"{reverse('core:login-view')}?next={reverse('core:settings-blocked')}",
            fetch_redirect_response=False,
        )

    def testUserWithoutMatrimonialProfileCanViewBlockedProfiles(self):
        userWithoutProfile = User.objects.create_user(username='no-matrimonial-profile')
        self.client.force_login(userWithoutProfile)

        response = self.client.get(reverse('core:settings-blocked'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "You haven't blocked any profiles.")


class TestUnblockProfileRequest(TestCase):
    def setUp(self):
        self.blocker = User.objects.create_user(username='profile-unblock-owner')
        self.blocked = User.objects.create_user(username='profile-unblock-target')
        self.blockedProfile = BlockedProfile.objects.create(
            blocker=self.blocker,
            blocked=self.blocked,
            reason=BlockReason.NOT_INTERESTED,
        )
        self.client.force_login(self.blocker)

    def testPostDeletesBlockedProfileAndRedirectsToSettings(self):
        response = self.client.post(
            reverse('core:profile-unblock', kwargs={'pk': self.blockedProfile.pk}),
            follow=True,
        )

        self.assertRedirects(response, reverse('core:settings-blocked'))
        self.assertFalse(BlockedProfile.objects.filter(pk=self.blockedProfile.pk).exists())
        self.assertContains(response, 'This profile has been unblocked.')

    def testGetDoesNotUnblockProfile(self):
        response = self.client.get(
            reverse('core:profile-unblock', kwargs={'pk': self.blockedProfile.pk}),
        )

        self.assertEqual(response.status_code, 405)
        self.assertTrue(BlockedProfile.objects.filter(pk=self.blockedProfile.pk).exists())

    def testUserCannotUnblockAnotherUsersBlockedProfile(self):
        anotherUser = User.objects.create_user(username='other-unblock-user')
        self.client.force_login(anotherUser)

        response = self.client.post(
            reverse('core:profile-unblock', kwargs={'pk': self.blockedProfile.pk}),
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(BlockedProfile.objects.filter(pk=self.blockedProfile.pk).exists())

    def testUnblockViewRequiresLogin(self):
        self.client.logout()

        response = self.client.post(
            reverse('core:profile-unblock', args=[self.blockedProfile.pk]),
        )

        self.assertRedirects(
            response,
            f"{reverse('core:login-view')}?next={reverse('core:profile-unblock', kwargs={'pk': self.blockedProfile.pk})}",
            fetch_redirect_response=False,
        )
