from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class TestUserLoginView(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='login-user',
            password='test-password',
        )

    def testSuccessfulLoginRedirectsToIndex(self):
        response = self.client.post(
            reverse('core:login-view'),
            {'username': 'login-user', 'password': 'test-password'},
        )

        self.assertRedirects(response, reverse('core:index-view'))

    def testAuthenticatedUserVisitingLoginRedirectsToIndex(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('core:login-view'))

        self.assertRedirects(response, reverse('core:index-view'))
