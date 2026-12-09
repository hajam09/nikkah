from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.choices import (
    CreatedBy,
    EatingHabit,
    EducationLevel,
    Gender,
    Height,
    Madhab,
    MaritalStatus,
    PhysicalStatus,
    PrayerFrequency,
    SmokingHabit,
)
from core.models import (
    EducationProfile,
    LocationProfile,
    MatrimonialProfile,
    PartnerPreference,
    ProfileView,
    ReligiousProfile,
    Shortlist,
    User,
)
from core.service import getDateOfBirthFromAge


class TestMatchesView(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='matches-view-user')
        self.createMatrimonialProfile(self.user, Gender.MALE, MaritalStatus.SINGLE)

        self.singleUser = User.objects.create_user(username='single-match')
        self.singleProfile = self.createMatrimonialProfile(
            self.singleUser,
            Gender.FEMALE,
            MaritalStatus.SINGLE,
        )
        self.divorcedUser = User.objects.create_user(username='divorced-match')
        self.divorcedProfile = self.createMatrimonialProfile(
            self.divorcedUser,
            Gender.FEMALE,
            MaritalStatus.DIVORCED,
        )
        self.sameGenderUser = User.objects.create_user(username='same-gender-profile')
        self.createMatrimonialProfile(
            self.sameGenderUser,
            Gender.MALE,
            MaritalStatus.SINGLE,
        )
        self.inactiveUser = User.objects.create_user(username='inactive-match', is_active=False)
        self.inactiveProfile = self.createMatrimonialProfile(
            self.inactiveUser,
            Gender.FEMALE,
            MaritalStatus.SINGLE,
        )

    def createMatrimonialProfile(self, user, gender, profileMaritalStatus, **kwargs):
        profileData = {
            'dateOfBirth': date(1990, 1, 1),
            'height': Height.H_170,
            'maritalStatus': profileMaritalStatus,
            'physicalStatus': PhysicalStatus.NORMAL,
        }
        profileData.update(kwargs)
        return MatrimonialProfile.objects.create(
            user=user,
            gender=gender,
            **profileData,
        )

    def createCandidate(self, username, profileMaritalStatus=MaritalStatus.SINGLE, **profileData):
        candidate = User.objects.create_user(username=username)
        profile = self.createMatrimonialProfile(
            candidate,
            Gender.FEMALE,
            profileMaritalStatus,
            **profileData,
        )
        return candidate, profile

    def assertMatchResults(self, match, expectedProfiles):
        self.client.force_login(self.user)
        response = self.client.get(reverse('core:matches-view'), {'match': match})

        self.assertEqual(response.status_code, 200)
        profiles = list(response.context['profiles'].object_list)
        self.assertEqual(
            {profile.pk for profile in profiles},
            {profile.pk for profile in expectedProfiles},
            f'Unexpected profiles for match filter: {match}',
        )
        self.assertTrue(all(
            profile.gender != self.user.matrimonialProfile.gender
            for profile in profiles
        ))

    def testRequiresAuthentication(self):
        response = self.client.get(reverse('core:matches-view'))

        self.assertRedirects(
            response,
            f'{reverse("core:login-view")}?next={reverse("core:matches-view")}',
            fetch_redirect_response=False,
        )

    def testRedirectsToMatrimonialSettingsWithoutProfile(self):
        userWithoutProfile = User.objects.create_user(username='matches-no-profile')
        self.client.force_login(userWithoutProfile)

        response = self.client.get(reverse('core:matches-view'))

        self.assertRedirects(
            response,
            reverse('core:settings-matrimonial'),
            fetch_redirect_response=False,
        )

    def testGetReturnsMatchesTemplateAndContext(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('core:matches-view'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/matches.html')
        self.assertEqual(response.context['matchesHeading'], 'Your matches')
        self.assertTrue(response.context['panelSections'])
        self.assertEqual(
            {profile.pk for profile in response.context['profiles'].object_list},
            {self.singleProfile.pk, self.divorcedProfile.pk},
        )

    def testInactiveProfilesAreExcludedFromMatches(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('core:matches-view'))

        returnedProfileIds = {
            profile.pk for profile in response.context['profiles'].object_list
        }
        self.assertNotIn(self.inactiveProfile.pk, returnedProfileIds)

    def testUnknownCategoryFallsBackToBaseMatches(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('core:matches-view'), {'match': 'not-a-category'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['matchesHeading'], 'Your matches')
        self.assertEqual(
            {profile.pk for profile in response.context['profiles'].object_list},
            {self.singleProfile.pk, self.divorcedProfile.pk},
        )

    def testViewedYouFilterReturnsProfilesThatViewedTheUser(self):
        ProfileView.objects.create(viewer=self.singleUser, viewed=self.user)
        self.assertMatchResults('viewed-you', [self.singleProfile])

    def testViewedYouOrdersByMostRecentView(self):
        _, olderProfile = self.createCandidate('older-viewer')
        _, newerProfile = self.createCandidate('newer-viewer')
        olderView = ProfileView.objects.create(viewer=olderProfile.user, viewed=self.user)
        singleView = ProfileView.objects.create(viewer=self.singleUser, viewed=self.user)
        newerView = ProfileView.objects.create(viewer=newerProfile.user, viewed=self.user)
        now = timezone.now()
        ProfileView.objects.filter(pk=olderView.pk).update(viewedAt=now - timedelta(days=1))
        ProfileView.objects.filter(pk=singleView.pk).update(viewedAt=now - timedelta(hours=1))
        ProfileView.objects.filter(pk=newerView.pk).update(viewedAt=now)
        self.client.force_login(self.user)

        response = self.client.get(reverse('core:matches-view'), {'match': 'viewed-you'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [profile.pk for profile in response.context['profiles'].object_list],
            [newerProfile.pk, self.singleProfile.pk, olderProfile.pk],
        )

    def testViewedByYouFilterReturnsProfilesTheUserViewed(self):
        ProfileView.objects.create(viewer=self.user, viewed=self.singleUser)
        self.assertMatchResults('viewed-by-you', [self.singleProfile])

    def testShortlistedByYouFilterReturnsProfilesTheUserShortlisted(self):
        Shortlist.objects.create(user=self.user, profile=self.singleUser)
        Shortlist.objects.create(user=self.user, profile=self.divorcedUser)
        self.assertMatchResults('shortlisted-by-you', [self.singleProfile, self.divorcedProfile])

    def testShortlistedYouFilterReturnsProfilesWhoShortlistedTheUser(self):
        Shortlist.objects.create(user=self.singleUser, profile=self.user)
        Shortlist.objects.create(user=self.divorcedUser, profile=self.user)
        self.assertMatchResults('shortlisted-you', [self.singleProfile, self.divorcedProfile])

    def testViewedByYouOrdersByMostRecentView(self):
        olderUser, olderProfile = self.createCandidate('older-viewed')
        newerUser, newerProfile = self.createCandidate('newer-viewed')
        olderView = ProfileView.objects.create(viewer=self.user, viewed=olderUser)
        singleView = ProfileView.objects.create(viewer=self.user, viewed=self.singleUser)
        newerView = ProfileView.objects.create(viewer=self.user, viewed=newerUser)
        now = timezone.now()
        ProfileView.objects.filter(pk=olderView.pk).update(viewedAt=now - timedelta(days=1))
        ProfileView.objects.filter(pk=singleView.pk).update(viewedAt=now - timedelta(hours=1))
        ProfileView.objects.filter(pk=newerView.pk).update(viewedAt=now)
        self.client.force_login(self.user)

        response = self.client.get(reverse('core:matches-view'), {'match': 'viewed-by-you'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [profile.pk for profile in response.context['profiles'].object_list],
            [newerProfile.pk, self.singleProfile.pk, olderProfile.pk],
        )

    def testNewlyJoinedFilterExcludesOlderProfiles(self):
        User.objects.filter(pk=self.divorcedUser.pk).update(
            date_joined=timezone.now() - timedelta(days=31),
        )
        self.assertMatchResults('newly-joined', [self.singleProfile])

    def testNewlyJoinedOrdersByNewestAccountFirst(self):
        olderUser, olderProfile = self.createCandidate('older-join')
        newerUser, newerProfile = self.createCandidate('newer-join')
        now = timezone.now()
        User.objects.filter(pk=self.singleUser.pk).update(date_joined=now - timedelta(hours=2))
        User.objects.filter(pk=self.divorcedUser.pk).update(date_joined=now - timedelta(hours=3))
        User.objects.filter(pk=olderUser.pk).update(date_joined=now - timedelta(days=1))
        User.objects.filter(pk=newerUser.pk).update(date_joined=now)
        self.client.force_login(self.user)

        response = self.client.get(reverse('core:matches-view'), {'match': 'newly-joined'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [profile.pk for profile in response.context['profiles'].object_list],
            [newerProfile.pk, self.singleProfile.pk, self.divorcedProfile.pk, olderProfile.pk],
        )

    def testMatchesCanBeSortedByRecentlyActive(self):
        now = timezone.now()
        User.objects.filter(pk=self.singleUser.pk).update(last_login=now - timedelta(hours=1))
        User.objects.filter(pk=self.divorcedUser.pk).update(last_login=now)
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('core:matches-view'),
            {'sort': 'recently-active'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['selectedSort'], 'recently-active')
        self.assertEqual(
            [profile.pk for profile in response.context['profiles'].object_list],
            [self.divorcedProfile.pk, self.singleProfile.pk],
        )

    def testMatchesCanBeSortedByNewlyJoined(self):
        now = timezone.now()
        User.objects.filter(pk=self.singleUser.pk).update(date_joined=now - timedelta(hours=1))
        User.objects.filter(pk=self.divorcedUser.pk).update(date_joined=now)
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('core:matches-view'),
            {'sort': 'newly-joined'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['selectedSort'], 'newly-joined')
        self.assertEqual(
            [profile.pk for profile in response.context['profiles'].object_list],
            [self.divorcedProfile.pk, self.singleProfile.pk],
        )

    def testInvalidMatchSortFallsBackToRecommended(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('core:matches-view'),
            {'sort': 'not-a-sort'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['selectedSort'], 'recommended')

    def testMatchCategoryLinksDoNotPreserveSortOrAdvancedFilters(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('core:matches-view'),
            {'sort': 'newly-joined', 'city': 'Toronto'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="?match=single"')
        self.assertNotContains(response, 'href="?match=single&amp;sort=newly-joined"')
        self.assertNotContains(response, 'href="?match=single&amp;city=Toronto"')

    def testResidencyFilterSupportsMultipleCountries(self):
        LocationProfile.objects.create(user=self.singleUser, residency='United States of America')
        LocationProfile.objects.create(user=self.divorcedUser, residency='Canada')
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('core:matches-view'),
            {'residency': ['United States of America', 'Canada']},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {profile.pk for profile in response.context['profiles'].object_list},
            {self.singleProfile.pk, self.divorcedProfile.pk},
        )
    def testResidencyFilterExcludesUnselectedCountriesAndMissingLocation(self):
        LocationProfile.objects.create(user=self.singleUser, residency='United States of America')
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('core:matches-view'),
            {'residency': ['United States of America']},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {profile.pk for profile in response.context['profiles'].object_list},
            {self.singleProfile.pk},
        )

    def testMatchesFilterFormNarrowsCurrentMatchCategory(self):
        LocationProfile.objects.create(
            user=self.singleUser,
            residency='Canada',
            city='Toronto',
        )
        LocationProfile.objects.create(
            user=self.divorcedUser,
            residency='Canada',
            city='Montreal',
        )
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('core:matches-view'),
            {'match': 'single', 'city': 'Toronto'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {profile.pk for profile in response.context['profiles'].object_list},
            {self.singleProfile.pk},
        )
        self.assertTrue(response.context['profileSearchForm'].is_bound)
        self.assertContains(response, 'id="profileSearchModal"')

    def testVerifiedFilterReturnsVerifiedProfiles(self):
        self.singleUser.isVerified = True
        self.singleUser.save(update_fields=['isVerified'])
        self.assertMatchResults('verified', [self.singleProfile])

    def testRecentlyActiveFilterReturnsRecentlyActiveProfiles(self):
        User.objects.filter(pk=self.singleUser.pk).update(last_login=timezone.now())
        self.assertMatchResults('recently-active', [self.singleProfile])

    def testCreatedByFamilyFilterReturnsProfilesCreatedByFamily(self):
        self.singleProfile.createdBy = CreatedBy.PARENTS
        self.singleProfile.save(update_fields=['createdBy'])
        self.assertMatchResults('created-by-family', [self.singleProfile])

    def testSingleFilterReturnsSingleProfiles(self):
        self.assertMatchResults('single', [self.singleProfile])

    def testDivorcedFilterReturnsDivorcedProfiles(self):
        self.assertMatchResults('divorced', [self.divorcedProfile])

    def testWidowedFilterReturnsWidowedProfiles(self):
        _, profile = self.createCandidate('widowed-match', profileMaritalStatus=MaritalStatus.WIDOWED)
        self.assertMatchResults('widowed', [profile])

    def testWithoutChildrenFilterExcludesProfilesWithChildren(self):
        self.divorcedProfile.children = 2
        self.divorcedProfile.save(update_fields=['children'])
        self.assertMatchResults('no-children', [self.singleProfile])

    def testWithChildrenFilterReturnsProfilesWithChildren(self):
        self.singleProfile.children = 1
        self.singleProfile.save(update_fields=['children'])
        self.assertMatchResults('with-children', [self.singleProfile])

    def testAge18To25FilterReturnsProfilesInRange(self):
        _, profile = self.createCandidate('age-22-match', dateOfBirth=getDateOfBirthFromAge(22))
        self.assertMatchResults('age-18-25', [profile])

    def testAge26To35FilterReturnsProfilesInRange(self):
        _, profile = self.createCandidate('age-30-match', dateOfBirth=getDateOfBirthFromAge(30))
        self.assertMatchResults('age-26-35', [profile])

    def testAge36PlusFilterReturnsProfilesInRange(self):
        _, profile = self.createCandidate('age-40-match', dateOfBirth=getDateOfBirthFromAge(40))
        self.assertMatchResults('age-36-plus', [self.singleProfile, self.divorcedProfile, profile])

    def testMutualFilterAppliesViewerPreferences(self):
        self.divorcedProfile.physicalStatus = PhysicalStatus.DISABLED
        self.divorcedProfile.save(update_fields=['physicalStatus'])
        PartnerPreference.objects.create(user=self.user, physicalStatus=[PhysicalStatus.DISABLED])
        self.assertMatchResults('mutual', [self.divorcedProfile])

    def testLookingForYouReturnsProfilesWhosePreferencesMatchUser(self):
        PartnerPreference.objects.create(user=self.singleUser, maritalStatus=[MaritalStatus.SINGLE])
        PartnerPreference.objects.create(user=self.divorcedUser, maritalStatus=[MaritalStatus.DIVORCED])
        self.assertMatchResults('looking-for-you', [self.singleProfile])

    def testMadhabFilterReturnsProfilesWithPreferredMadhab(self):
        ReligiousProfile.objects.create(user=self.user, madhab=Madhab.HANAFI)
        ReligiousProfile.objects.create(
            user=self.singleUser,
            madhab=Madhab.HANAFI,
        )
        ReligiousProfile.objects.create(user=self.divorcedUser, madhab=Madhab.SHAFI)
        PartnerPreference.objects.create(user=self.user, madhab=[Madhab.HANAFI])
        self.assertMatchResults('madhab', [self.singleProfile])

    def testPrayerFilterReturnsProfilesWithPreferredPrayerFrequency(self):
        ReligiousProfile.objects.create(user=self.user, prayerFrequency=PrayerFrequency.FIVE_TIMES)
        ReligiousProfile.objects.create(
            user=self.singleUser,
            prayerFrequency=PrayerFrequency.FIVE_TIMES,
        )
        ReligiousProfile.objects.create(user=self.divorcedUser, prayerFrequency=PrayerFrequency.RARELY)
        PartnerPreference.objects.create(user=self.user, prayerFrequency=[PrayerFrequency.FIVE_TIMES])
        self.assertMatchResults('prayer', [self.singleProfile])

    def testEatingFilterReturnsProfilesWithPreferredEatingHabit(self):
        self.user.matrimonialProfile.eatingHabit = EatingHabit.VEGETARIAN
        self.user.matrimonialProfile.save(update_fields=['eatingHabit'])
        self.singleProfile.eatingHabit = EatingHabit.VEGETARIAN
        self.singleProfile.save(update_fields=['eatingHabit'])
        self.divorcedProfile.eatingHabit = EatingHabit.NON_VEGETARIAN
        self.divorcedProfile.save(update_fields=['eatingHabit'])
        self.assertMatchResults('eating', [self.singleProfile])

    def testEducationFilterReturnsProfilesWithPreferredEducation(self):
        PartnerPreference.objects.create(user=self.user, educationLevel=[EducationLevel.BACHELORS])
        EducationProfile.objects.create(user=self.singleUser, educationLevel=EducationLevel.BACHELORS)
        EducationProfile.objects.create(user=self.divorcedUser, educationLevel=EducationLevel.MASTERS)
        self.assertMatchResults('education', [self.singleProfile])

    def testNonSmokerFilterReturnsNonSmokers(self):
        self.singleProfile.smokingHabit = SmokingHabit.NON_SMOKER
        self.singleProfile.save(update_fields=['smokingHabit'])
        self.divorcedProfile.smokingHabit = SmokingHabit.REGULAR
        self.divorcedProfile.save(update_fields=['smokingHabit'])
        self.assertMatchResults('non-smoker', [self.singleProfile])

    def testRelocateFilterReturnsProfilesWillingToRelocate(self):
        LocationProfile.objects.create(
            user=self.singleUser,
            residency='US',
            willingToRelocate=True,
        )
        LocationProfile.objects.create(
            user=self.divorcedUser,
            residency='US',
            willingToRelocate=False,
        )
        self.assertMatchResults('relocate', [self.singleProfile])
