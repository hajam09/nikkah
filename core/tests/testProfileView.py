from django.test import TestCase
from django.urls import reverse

from core.choices import BlockReason, Gender, Height, MaritalStatus, PhysicalStatus
from core.models import BlockedProfile, MatrimonialProfile, User


class TestProfileView(TestCase):
    def profileUrl(self):
        return reverse('core:profile-view', kwargs={'pk': self.candidate.pk})

    def setUp(self):
        self.viewer = User.objects.create_user(username='profile-viewer')
        MatrimonialProfile.objects.create(
            user=self.viewer,
            gender=Gender.MALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        User.objects.create_user(username='profile-without-matrimonial-profile')
        self.candidate = User.objects.create_user(username='profile-candidate')
        self.candidateProfile = MatrimonialProfile.objects.create(
            user=self.candidate,
            gender=Gender.FEMALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        self.client.force_login(self.viewer)

    def testInactiveProfileReturnsNotFound(self):
        inactiveCandidate = User.objects.create_user(
            username='inactive-profile',
            is_active=False,
        )
        inactiveProfile = MatrimonialProfile.objects.create(
            user=inactiveCandidate,
            gender=Gender.FEMALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )

        response = self.client.get(
            reverse('core:profile-view', kwargs={'pk': inactiveCandidate.pk})
        )

        self.assertEqual(response.status_code, 404)

    def testGetReturnsBlockReasonForm(self):
        response = self.client.get(self.profileUrl())

        self.assertEqual(response.status_code, 200)
        self.assertIn('blockForm', response.context)
        self.assertContains(response, 'blockProfileModal')
        self.assertContains(response, '<select')
        self.assertContains(response, 'Inappropriate behaviour')

    def testProfileRouteUsesUserIdRatherThanMatrimonialProfileId(self):
        self.assertNotEqual(self.candidate.pk, self.candidateProfile.pk)

        response = self.client.get(self.profileUrl())
        responseUsingProfileId = self.client.get(
            reverse('core:profile-view', kwargs={'pk': self.candidateProfile.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(responseUsingProfileId.status_code, 404)

    def testPostBlocksProfileWithReason(self):
        response = self.client.post(
            self.profileUrl(),
            {'reason': BlockReason.HARASSMENT},
            follow=True,
        )

        self.assertRedirects(response, reverse('core:matches-view'))
        self.assertContains(response, 'This profile has been blocked.')
        self.assertTrue(BlockedProfile.objects.filter(
            blocker=self.viewer,
            blocked=self.candidate,
            reason=BlockReason.HARASSMENT,
        ).exists())

    def testPostWithInvalidReasonDoesNotBlockProfile(self):
        response = self.client.post(
            self.profileUrl(),
            {'reason': 'UNRECOGNIZED_REASON'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['blockForm'].errors)
        self.assertFalse(BlockedProfile.objects.exists())

    def testBlockedProfilesAreExcludedFromMatchesImmediately(self):
        BlockedProfile.objects.create(
            blocker=self.viewer,
            blocked=self.candidate,
            reason=BlockReason.NOT_INTERESTED,
        )

        response = self.client.get(reverse('core:matches-view'))

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            self.candidateProfile.pk,
            {profile.pk for profile in response.context['profiles'].object_list},
        )

    def testEitherUserBlockingHidesBothProfilesImmediately(self):
        BlockedProfile.objects.create(
            blocker=self.candidate,
            blocked=self.viewer,
            reason=BlockReason.UNWANTED_CONTACT,
        )

        response = self.client.get(reverse('core:matches-view'))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            self.candidateProfile.pk,
            {profile.pk for profile in response.context['profiles'].object_list},
        )

        self.client.force_login(self.candidate)
        response = self.client.get(
            reverse('core:profile-view', kwargs={'pk': self.viewer.pk})
        )
        self.assertEqual(response.status_code, 404)
