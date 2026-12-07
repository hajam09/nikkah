from django.test import TestCase
from django.urls import reverse

from core.choices import Gender, Height, MaritalStatus, PhysicalStatus
from core.models import MatrimonialProfile, Shortlist, User


class TestShortlistApi(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='shortlist-user')
        MatrimonialProfile.objects.create(
            user=self.user,
            gender=Gender.MALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        User.objects.create_user(username='user-without-profile')
        self.profileUser = User.objects.create_user(username='profile-shortlist')
        self.profile = MatrimonialProfile.objects.create(
            user=self.profileUser,
            gender=Gender.FEMALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        self.url = reverse('core:profile-shortlist', kwargs={'pk': self.profileUser.pk})
        self.client.force_login(self.user)

    def testPostAddsProfileToShortlist(self):
        self.assertNotEqual(self.profileUser.pk, self.profile.pk)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'shortlisted': True,
            'message': 'Profile has been shortlisted.',
        })
        self.assertTrue(Shortlist.objects.filter(user=self.user, profile=self.profileUser).exists())

    def testPostRemovesProfileFromShortlist(self):
        Shortlist.objects.create(user=self.user, profile=self.profileUser)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'shortlisted': False,
            'message': 'Profile removed from your shortlist.',
        })
        self.assertFalse(Shortlist.objects.filter(user=self.user, profile=self.profileUser).exists())

    def testGetDoesNotChangeShortlist(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertFalse(Shortlist.objects.exists())

    def testRequiresAuthentication(self):
        self.client.logout()

        response = self.client.post(self.url)

        self.assertRedirects(
            response,
            f'{reverse("core:login-view")}?next={self.url}',
            fetch_redirect_response=False,
        )

    def testCanShortlistExistingUserOutsideMatches(self):
        sameGenderUser = User.objects.create_user(username='same-gender-profile')
        MatrimonialProfile.objects.create(
            user=sameGenderUser,
            gender=Gender.MALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )

        response = self.client.post(
            reverse('core:profile-shortlist', kwargs={'pk': sameGenderUser.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'shortlisted': True,
            'message': 'Profile has been shortlisted.',
        })
        self.assertTrue(Shortlist.objects.filter(user=self.user, profile=sameGenderUser).exists())

    def testCannotShortlistNonexistentUser(self):
        response = self.client.post(
            reverse('core:profile-shortlist', kwargs={'pk': 999999})
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Shortlist.objects.exists())

    def testCannotShortlistOwnProfile(self):
        response = self.client.post(
            reverse('core:profile-shortlist', kwargs={'pk': self.user.pk})
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Shortlist.objects.exists())

    def testProfileAndMatchViewsRenderShortlistedState(self):
        Shortlist.objects.create(user=self.user, profile=self.profileUser)

        profileResponse = self.client.get(
            reverse('core:profile-view', kwargs={'pk': self.profileUser.pk})
        )
        matchesResponse = self.client.get(reverse('core:matches-view'))

        self.assertEqual(profileResponse.status_code, 200)
        self.assertContains(profileResponse, 'data-shortlisted="true"')
        self.assertContains(profileResponse, 'bi bi-bookmark-fill')
        self.assertEqual(matchesResponse.status_code, 200)
        self.assertContains(matchesResponse, 'data-shortlisted="true"')
        self.assertContains(matchesResponse, 'bi bi-bookmark-fill')
