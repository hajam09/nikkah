from django.test import TestCase
from django.urls import reverse

from core.choices import Gender, Height, MaritalStatus, PhysicalStatus
from core.models import MatrimonialProfile, User

class TestProfileView(TestCase):
    def testInactiveProfileReturnsNotFound(self):
        viewer = User.objects.create_user(username='profile-viewer')
        MatrimonialProfile.objects.create(
            user=viewer,
            gender=Gender.MALE,
            dateOfBirth='1990-01-01',
            height=Height.H_170,
            maritalStatus=MaritalStatus.SINGLE,
            physicalStatus=PhysicalStatus.NORMAL,
        )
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
        self.client.force_login(viewer)

        response = self.client.get(reverse('core:profile-view', args=[inactiveProfile.pk]))

        self.assertEqual(response.status_code, 404)
