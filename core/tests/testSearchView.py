from django.test import TestCase
from django.urls import reverse

from core.choices import BlockReason, Gender, Height, MaritalStatus, PhysicalStatus
from core.models import BlockedProfile, MatrimonialProfile, Shortlist, User
from core.service import MATCHES_FILTER_FUNCTIONS


class TestSearchView(TestCase):
    def testBlockedShortlistedProfileIsExcludedFromEverySearchType(self):
        viewer = User.objects.create_user(username='search-blocking-viewer')
        MatrimonialProfile.objects.create(
            user=viewer,
            gender=Gender.MALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        candidate = User.objects.create_user(username='blocked-search-candidate')
        candidateProfile = MatrimonialProfile.objects.create(
            user=candidate,
            gender=Gender.FEMALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        self.client.force_login(viewer)

        shortlistResponse = self.client.post(
            reverse('core:profile-shortlist', kwargs={'pk': candidate.pk})
        )
        self.assertEqual(shortlistResponse.status_code, 200)
        self.assertTrue(Shortlist.objects.filter(user=viewer, profile=candidate).exists())

        blockResponse = self.client.post(
            reverse('core:profile-view', kwargs={'pk': candidate.pk}),
            {'reason': BlockReason.NOT_INTERESTED},
        )
        self.assertEqual(blockResponse.status_code, 302)
        self.assertTrue(BlockedProfile.objects.filter(blocker=viewer, blocked=candidate).exists())

        searchTypes = [None, *MATCHES_FILTER_FUNCTIONS]
        for searchType in searchTypes:
            with self.subTest(searchType=searchType or 'search'):
                if searchType is None:
                    url = reverse('core:search-view')
                    query = None
                else:
                    url = reverse('core:matches-view')
                    query = {'match': searchType}
                response = self.client.get(url, query)

                self.assertEqual(response.status_code, 200)
                returnedProfileIds = {
                    profile.pk for profile in response.context['profiles'].object_list
                }
                self.assertNotIn(candidateProfile.pk, returnedProfileIds)

    def testSearchExcludesBlockedProfiles(self):
        viewer = User.objects.create_user(username='search-blocking-viewer')
        MatrimonialProfile.objects.create(
            user=viewer,
            gender=Gender.MALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        blockedCandidate = User.objects.create_user(username='blocked-search-candidate')
        blockedProfile = MatrimonialProfile.objects.create(
            user=blockedCandidate,
            gender=Gender.FEMALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        BlockedProfile.objects.create(
            blocker=viewer,
            blocked=blockedCandidate,
            reason=BlockReason.NOT_INTERESTED,
        )
        self.client.force_login(viewer)

        response = self.client.get(reverse('core:search-view'))

        self.assertEqual(response.status_code, 200)
        returnedProfileIds = {
            profile.pk for profile in response.context['profiles'].object_list
        }
        self.assertNotIn(blockedProfile.pk, returnedProfileIds)

    def testSearchExcludesInactiveProfiles(self):
        viewer = User.objects.create_user(username='search-viewer')
        MatrimonialProfile.objects.create(
            user=viewer,
            gender=Gender.MALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        activeCandidate = User.objects.create_user(username='active-candidate')
        MatrimonialProfile.objects.create(
            user=activeCandidate,
            gender=Gender.FEMALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
        inactiveCandidate = User.objects.create_user(
            username='inactive-candidate',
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
        self.client.force_login(viewer)

        response = self.client.get(reverse('core:search-view'))

        self.assertEqual(response.status_code, 200)
        returnedProfileIds = {
            profile.pk for profile in response.context['profiles'].object_list
        }
        self.assertIn(
            MatrimonialProfile.objects.get(user=activeCandidate).pk,
            returnedProfileIds,
        )
        self.assertNotIn(inactiveProfile.pk, returnedProfileIds)
