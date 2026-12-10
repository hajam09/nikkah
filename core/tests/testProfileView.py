from unittest.mock import patch

from django.db.models import Q
from django.db.models.query import QuerySet
from django.test import TestCase
from django.urls import reverse

from core.choices import BlockReason, Gender, Height, MaritalStatus, PhysicalStatus
from core.models import (
    BlockedProfile,
    MatrimonialProfile,
    PartnerPreference,
    ReligiousProfile,
    Shortlist,
    User,
)
from core.service import blockProfile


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

    def testPartnerPreferencesShowCompatibilityForSpecifiedPreferences(self):
        self.candidateProfile.refresh_from_db()
        PartnerPreference.objects.create(
            user=self.candidate,
            minAge=self.candidateProfile.age - 1,
            maxAge=self.candidateProfile.age + 1,
            minHeight=Height.H_165,
            maxHeight=Height.H_175,
            maritalStatus=[MaritalStatus.SINGLE],
        )

        response = self.client.get(self.profileUrl())

        self.assertEqual(response.status_code, 200)
        compatibility = response.context['partnerPreferenceCompatibility']
        self.assertEqual(compatibility['matchedCount'], 3)
        self.assertEqual(compatibility['comparedCount'], 3)
        rows = {row['field']: row for row in compatibility['comparisons']}
        self.assertEqual(rows['age']['status'], 'match')
        self.assertEqual(rows['height']['status'], 'match')
        self.assertEqual(rows['maritalStatus']['status'], 'match')
        self.assertEqual(rows['children']['status'], 'neutral')
        self.assertContains(response, 'You match 3 of 3 comparable preferences')
        self.assertContains(response, '170 cm')

    def testPartnerPreferenceMismatchAndUnavailableDetailsAreNotOvercounted(self):
        PartnerPreference.objects.create(
            user=self.candidate,
            maritalStatus=[MaritalStatus.DIVORCED],
            madhab=['HANAFI'],
            languages=['URDU'],
        )

        response = self.client.get(self.profileUrl())

        compatibility = response.context['partnerPreferenceCompatibility']
        self.assertEqual(compatibility['matchedCount'], 0)
        self.assertEqual(compatibility['comparedCount'], 1)
        rows = {row['field']: row for row in compatibility['comparisons']}
        self.assertEqual(rows['maritalStatus']['status'], 'mismatch')
        self.assertEqual(rows['madhab']['status'], 'unavailable')
        self.assertEqual(rows['languages']['status'], 'unavailable')

    def testObservesFastingPreferenceMatchesBooleanReligiousProfile(self):
        ReligiousProfile.objects.create(user=self.viewer, observesFasting=True)
        PartnerPreference.objects.create(
            user=self.candidate,
            observesFasting=['YES'],
        )

        response = self.client.get(self.profileUrl())

        comparisons = response.context['partnerPreferenceCompatibility']['comparisons']
        fasting = next(row for row in comparisons if row['field'] == 'observesFasting')
        self.assertEqual(fasting['status'], 'match')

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

    def testBlockingDeletesShortlistsInBothDirections(self):
        Shortlist.objects.create(user=self.viewer, profile=self.candidate)
        Shortlist.objects.create(user=self.candidate, profile=self.viewer)

        response = self.client.post(
            self.profileUrl(),
            {'reason': BlockReason.HARASSMENT},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Shortlist.objects.filter(
            Q(user=self.viewer, profile=self.candidate)
            | Q(user=self.candidate, profile=self.viewer)
        ).exists())
        self.assertEqual(BlockedProfile.objects.filter(
            blocker=self.viewer,
            blocked=self.candidate,
        ).count(), 1)

    def testBlockingDeletesShortlistsInEitherSingleDirection(self):
        for shortlistOwner, shortlistedUser in (
            (self.viewer, self.candidate),
            (self.candidate, self.viewer),
        ):
            with self.subTest(shortlistOwner=shortlistOwner):
                Shortlist.objects.all().delete()
                BlockedProfile.objects.all().delete()
                Shortlist.objects.create(user=shortlistOwner, profile=shortlistedUser)

                self.client.post(
                    self.profileUrl(),
                    {'reason': BlockReason.HARASSMENT},
                )

                self.assertFalse(Shortlist.objects.exists())

    def testBlockingOnlyDeletesShortlistsBetweenTheTwoUsers(self):
        otherUser = User.objects.create_user(username='profile-block-other')
        Shortlist.objects.create(user=self.viewer, profile=self.candidate)
        viewerToOther = Shortlist.objects.create(user=self.viewer, profile=otherUser)
        otherToCandidate = Shortlist.objects.create(user=otherUser, profile=self.candidate)

        self.client.post(
            self.profileUrl(),
            {'reason': BlockReason.HARASSMENT},
        )

        self.assertEqual(
            set(Shortlist.objects.values_list('pk', flat=True)),
            {viewerToOther.pk, otherToCandidate.pk},
        )

    def testShortlistDeletionFailureRollsBackBlockAndShortlists(self):
        Shortlist.objects.create(user=self.viewer, profile=self.candidate)
        Shortlist.objects.create(user=self.candidate, profile=self.viewer)
        originalDelete = QuerySet.delete

        def deleteThenFail(queryset):
            originalDelete(queryset)
            raise RuntimeError('Shortlist deletion failed')

        with patch.object(QuerySet, 'delete', deleteThenFail):
            with self.assertRaisesMessage(RuntimeError, 'Shortlist deletion failed'):
                self.client.post(
                    self.profileUrl(),
                    {'reason': BlockReason.HARASSMENT},
                )

        self.assertFalse(BlockedProfile.objects.exists())
        self.assertEqual(Shortlist.objects.count(), 2)

    def testBlockingAgainUpdatesReasonWithoutCreatingAnotherBlock(self):
        self.client.post(
            self.profileUrl(),
            {'reason': BlockReason.HARASSMENT},
        )

        blockProfile(self.viewer, self.candidate, BlockReason.FAKE_PROFILE)

        self.assertEqual(BlockedProfile.objects.count(), 1)
        self.assertEqual(BlockedProfile.objects.get().reason, BlockReason.FAKE_PROFILE)

    def testServiceRejectsBlockingYourself(self):
        with self.assertRaisesMessage(ValueError, 'A user cannot block themselves.'):
            blockProfile(self.viewer, self.viewer, BlockReason.HARASSMENT)

        self.assertFalse(BlockedProfile.objects.exists())

    def testPostWithoutReasonDoesNotDeleteShortlistsOrCreateBlock(self):
        shortlist = Shortlist.objects.create(user=self.viewer, profile=self.candidate)

        response = self.client.post(self.profileUrl(), {'reason': ''})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['blockForm'].errors)
        self.assertTrue(Shortlist.objects.filter(pk=shortlist.pk).exists())
        self.assertFalse(BlockedProfile.objects.exists())

    def testUnblockingDoesNotRestoreShortlistsAndMakesProfileVisibleAgain(self):
        Shortlist.objects.create(user=self.viewer, profile=self.candidate)
        Shortlist.objects.create(user=self.candidate, profile=self.viewer)
        self.client.post(
            self.profileUrl(),
            {'reason': BlockReason.HARASSMENT},
        )
        blockedProfile = BlockedProfile.objects.get(blocker=self.viewer, blocked=self.candidate)

        self.client.post(
            reverse('core:profile-unblock', kwargs={'pk': blockedProfile.pk}),
        )

        self.assertFalse(Shortlist.objects.exists())
        self.assertEqual(self.client.get(self.profileUrl()).status_code, 200)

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
