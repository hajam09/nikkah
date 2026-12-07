from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.choices import BlockReason, Gender, Height, MaritalStatus, PhysicalStatus
from core.models import BlockedProfile, MatrimonialProfile, User


class TestProfileView(TestCase):
    def profileUrl(self, action=None):
        url = reverse('core:profile-view', args=[self.candidateProfile.pk])
        return f'{url}?action={action}' if action else url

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

        response = self.client.get(reverse('core:profile-view', args=[inactiveProfile.pk]))

        self.assertEqual(response.status_code, 404)

    def testGetReturnsBlockReasonForm(self):
        response = self.client.get(self.profileUrl())

        self.assertEqual(response.status_code, 200)
        self.assertIn('blockForm', response.context)
        self.assertContains(response, 'blockProfileModal')
        self.assertContains(response, '<select')
        self.assertContains(response, 'Inappropriate behaviour')

    def testPostBlocksProfileWithReason(self):
        response = self.client.post(
            self.profileUrl('BLOCK'),
            {'reason': BlockReason.HARASSMENT},
            follow=True,
        )

        self.assertRedirects(response, self.profileUrl())
        self.assertContains(response, 'This profile will be blocked in')
        self.assertEqual(response.context['blockForm'].instance.reason, BlockReason.HARASSMENT)
        self.assertTrue(BlockedProfile.objects.filter(
            blocker=self.viewer,
            blocked=self.candidate,
            reason=BlockReason.HARASSMENT,
        ).exists())

    def testRecentlyBlockedProfileCanBeUnblocked(self):
        blockedProfile = BlockedProfile.objects.create(
            blocker=self.viewer,
            blocked=self.candidate,
            reason=BlockReason.NOT_INTERESTED,
        )

        response = self.client.get(self.profileUrl())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['blockForm'].instance, blockedProfile)
        self.assertContains(response, 'This profile will be blocked in')

        response = self.client.post(
            self.profileUrl('UNBLOCK'),
            follow=True,
        )

        self.assertRedirects(response, self.profileUrl())
        self.assertContains(response, 'This profile has been unblocked.')
        self.assertFalse(BlockedProfile.objects.filter(pk=blockedProfile.pk).exists())
        self.assertIsNone(response.context['blockForm'].instance.pk)

    def testPostWithInvalidReasonDoesNotBlockProfile(self):
        response = self.client.post(
            self.profileUrl('BLOCK'),
            {'reason': 'UNRECOGNIZED_REASON'},
        )

        self.assertRedirects(response, self.profileUrl())
        self.assertFalse(BlockedProfile.objects.exists())

    def testPostWithoutActionRedirectsWithoutChangingBlockState(self):
        response = self.client.post(
            self.profileUrl(),
            {'reason': BlockReason.HARASSMENT},
        )

        self.assertRedirects(response, self.profileUrl())
        self.assertFalse(BlockedProfile.objects.exists())

    def testBlockedProfilesAreExcludedFromMatches(self):
        blockedProfile = BlockedProfile.objects.create(
            blocker=self.viewer,
            blocked=self.candidate,
            reason=BlockReason.NOT_INTERESTED,
        )
        BlockedProfile.objects.filter(pk=blockedProfile.pk).update(
            createdAt=timezone.now() - timedelta(hours=24),
        )

        response = self.client.get(reverse('core:matches-view'))

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            self.candidateProfile.pk,
            {profile.pk for profile in response.context['profiles'].object_list},
        )

    def testRecentlyBlockedProfileRemainsInMatches(self):
        BlockedProfile.objects.create(
            blocker=self.viewer,
            blocked=self.candidate,
            reason=BlockReason.NOT_INTERESTED,
        )

        response = self.client.get(reverse('core:matches-view'))

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.candidateProfile.pk,
            {profile.pk for profile in response.context['profiles'].object_list},
        )

    def testExpiredBlockedProfileCannotBeViewedAgain(self):
        blockedProfile = BlockedProfile.objects.create(
            blocker=self.viewer,
            blocked=self.candidate,
            reason=BlockReason.NOT_INTERESTED,
        )
        BlockedProfile.objects.filter(pk=blockedProfile.pk).update(
            createdAt=timezone.now() - timedelta(hours=24),
        )

        response = self.client.get(reverse('core:profile-view', args=[self.candidateProfile.pk]))

        self.assertEqual(response.status_code, 404)

    def testRecentlyBlockedViewerCanStillViewProfile(self):
        BlockedProfile.objects.create(
            blocker=self.candidate,
            blocked=self.viewer,
            reason=BlockReason.UNWANTED_CONTACT,
        )

        response = self.client.get(reverse('core:profile-view', args=[self.candidateProfile.pk]))

        self.assertEqual(response.status_code, 200)

    def testExpiredBlockByProfileHidesItFromViewer(self):
        blockedProfile = BlockedProfile.objects.create(
            blocker=self.candidate,
            blocked=self.viewer,
            reason=BlockReason.UNWANTED_CONTACT,
        )
        BlockedProfile.objects.filter(pk=blockedProfile.pk).update(
            createdAt=timezone.now() - timedelta(hours=24),
        )

        response = self.client.get(reverse('core:profile-view', args=[self.candidateProfile.pk]))

        self.assertEqual(response.status_code, 404)
