from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.choices import BlockReason, Gender, Height, MaritalStatus, PhysicalStatus
from core.models import BlockedProfile, MatrimonialProfile, User

class TestSearchView(TestCase):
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
        blockedProfile = BlockedProfile.objects.create(
            blocker=viewer,
            blocked=blockedCandidate,
            reason=BlockReason.NOT_INTERESTED,
        )
        BlockedProfile.objects.filter(pk=blockedProfile.pk).update(
            createdAt=timezone.now() - timedelta(hours=24),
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
