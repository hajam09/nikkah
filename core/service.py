from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import (
    F, Q, OuterRef, Exists
)
from django.db.models.functions import Mod
from django.utils import timezone

from core import utils
from core.choices import CreatedBy, Height, MaritalStatus, SmokingHabit
from core.constants import (
    ANY_PREFERENCE,
    CHOICE_COMPARISON_FIELDS,
    FIVE_OR_MORE_CHILDREN,
    MATRIMONIAL_PROFILE_RELATIONS,
    MATRIMONIAL_PROFILE_FIELD_FILTERS,
    MATRIMONIAL_PROFILE_BOOLEAN_FIELD_FILTERS,
    USER_PROFILE_RELATIONS,
    RANGE_PREFERENCE_FIELDS,
)
from core.models import (
    BlockedProfile,
    MatrimonialProfile,
    PartnerPreference,
    ProfileView,
    ReligiousProfile,
    Shortlist,
)


def getBaseMatches(user):
    ROTATION_PRIME = 1000003
    day = timezone.localdate().toordinal()
    multiplier = (user.pk * 7919 + day * 104729) % (ROTATION_PRIME - 1) + 1
    offset = (user.pk * 15485863 + day * 32452843) % ROTATION_PRIME

    blockedPair = BlockedProfile.objects.filter(
        (Q(blocker=user, blocked=OuterRef('user')) | Q(blocked=user, blocker=OuterRef('user'))),
    )

    return (
        MatrimonialProfile.objects.select_related(*MATRIMONIAL_PROFILE_RELATIONS)
        .filter(user__is_active=True, user__isProfileActive=True)
        .filter(~Exists(blockedPair))
        .exclude(user=user)
        .exclude(gender=user.matrimonialProfile.gender)
        .annotate(isShortlisted=Exists(Shortlist.objects.filter(user=user, profile=OuterRef('user'))))
        .annotate(rotation=Mod(F('pk') * multiplier + offset, ROTATION_PRIME))
        .order_by('rotation', 'pk')
    )


def blockProfile(blocker, blocked, reason):
    if blocker == blocked:
        raise ValueError('A user cannot block themselves.')

    with transaction.atomic():
        Shortlist.objects.filter(Q(user=blocker, profile=blocked) | Q(user=blocked, profile=blocker)).delete()
        blockedProfile = BlockedProfile.objects.filter(blocker=blocker, blocked=blocked).update(reason=reason)
        if not blockedProfile:
            blockedProfile = BlockedProfile.objects.create(blocker=blocker, blocked=blocked, reason=reason)

    return blockedProfile


def getMatchesShortlistedByUser(user):
    return getBaseMatches(user).filter(user__shortlistedBy__user=user).order_by('-user__shortlistedBy__createdAt', 'pk')


def getMatchesShortlistedUser(user):
    return getBaseMatches(user).filter(user__shortlistedProfiles__profile=user).order_by(
        '-user__shortlistedProfiles__createdAt', 'pk'
    )


def getMatchesViewedUser(user):
    return getBaseMatches(user).filter(user__profilesViewed__viewed=user).order_by(
        '-user__profilesViewed__viewedAt', 'pk'
    )


def getMatchesViewedByUser(user):
    return getBaseMatches(user).filter(user__profileViews__viewer=user).order_by('-user__profileViews__viewedAt', 'pk')


def getMatchesJoinedRecently(user):
    last30Days = timezone.now() - timedelta(days=30)
    return getBaseMatches(user).filter(user__date_joined__gte=last30Days).order_by('-user__date_joined', 'pk')


def getMatchesVerified(user):
    return getBaseMatches(user).filter(user__isVerified=True)


def getMatchesRecentlyActive(user):
    last30Days = timezone.now() - timedelta(days=30)
    return getBaseMatches(user).filter(user__last_login__gte=last30Days)


def getMatchesCreatedByParentOrRelative(user):
    return getBaseMatches(user).filter(
        createdBy__in=[
            CreatedBy.PARENTS,
            CreatedBy.SIBLING,
            CreatedBy.RELATIVE,
        ]
    )


def getMatchesSingle(user):
    return getBaseMatches(user).filter(maritalStatus=MaritalStatus.SINGLE)


def getMatchesDivorced(user):
    return getBaseMatches(user).filter(maritalStatus=MaritalStatus.DIVORCED)


def getMatchesWidowed(user):
    return getBaseMatches(user).filter(maritalStatus=MaritalStatus.WIDOWED)


def getMatchesWithoutChildren(user):
    return getBaseMatches(user).filter(children=0)


def getMatchesWithChildren(user):
    return getBaseMatches(user).filter(children__gt=0)


def getMatchesBetween18And25(user):
    return getBaseMatches(user).filter(
        dateOfBirth__lte=utils.getDateOfBirthFromAge(18),
        dateOfBirth__gt=utils.getDateOfBirthFromAge(26)
    )


def getMatchesBetween26And35(user):
    return getBaseMatches(user).filter(
        dateOfBirth__lte=utils.getDateOfBirthFromAge(26),
        dateOfBirth__gt=utils.getDateOfBirthFromAge(36)
    )


def getMatches36AndAbove(user):
    return getBaseMatches(user).filter(dateOfBirth__lte=utils.getDateOfBirthFromAge(36))


def getMatchesByMadhab(user):
    matches = getBaseMatches(user)
    preference = PartnerPreference.objects.filter(user=user).first()

    if preference:
        madhabList = preference.madhab
    else:
        profile = ReligiousProfile.objects.filter(user=user).first()
        madhabList = [profile.madhab] if profile and profile.madhab else []

    if not madhabList or ANY_PREFERENCE in madhabList:
        return matches
    return matches.filter(user__religiousProfile__madhab__in=madhabList)


def getMatchesByPrayerFrequency(user):
    matches = getBaseMatches(user)
    preference = PartnerPreference.objects.filter(user=user).first()

    if preference:
        prayerFrequencyList = preference.prayerFrequency
    else:
        profile = ReligiousProfile.objects.filter(user=user).first()
        prayerFrequencyList = [profile.prayerFrequency] if profile and profile.prayerFrequency else []

    if not prayerFrequencyList or ANY_PREFERENCE in prayerFrequencyList:
        return matches
    return matches.filter(user__religiousProfile__prayerFrequency__in=prayerFrequencyList)


def getMatchesByEatingHabit(user):
    matches = getBaseMatches(user)
    preference = PartnerPreference.objects.filter(user=user).first()

    if preference:
        eatingHabitList = preference.eatingHabit
    else:
        profile = MatrimonialProfile.objects.filter(user=user).first()
        eatingHabitList = [profile.eatingHabit] if profile and profile.eatingHabit else []

    if not eatingHabitList or ANY_PREFERENCE in eatingHabitList:
        return matches
    return matches.filter(eatingHabit__in=eatingHabitList)


def getMatchesByEducation(user):
    matches = getBaseMatches(user)
    preference = PartnerPreference.objects.filter(user=user).first()
    educationLevelList = preference.educationLevel if preference else []
    if not educationLevelList or ANY_PREFERENCE in educationLevelList:
        return matches
    return matches.filter(user__educationProfile__educationLevel__in=educationLevelList)


def getMatchesMatchingMyPreference(user):
    matches = getBaseMatches(user)
    preference = PartnerPreference.objects.filter(user=user).first()
    if not preference:
        return matches

    if preference.minAge:
        matches = matches.filter(dateOfBirth__lte=utils.getDateOfBirthFromAge(int(preference.minAge)))
    if preference.maxAge:
        matches = matches.filter(dateOfBirth__gt=utils.getDateOfBirthFromAge(int(preference.maxAge) + 1))

    childFilters = Q()
    if ANY_PREFERENCE not in preference.children:
        for childCount in preference.children:
            if childCount == FIVE_OR_MORE_CHILDREN:
                childFilters |= Q(children__gte=5)
            else:
                childFilters |= Q(children=int(childCount))
        if childFilters:
            matches = matches.filter(childFilters)

    filters = {}
    for field, lookup in MATRIMONIAL_PROFILE_FIELD_FILTERS.items():
        value = getattr(preference, field, None)
        if field in RANGE_PREFERENCE_FIELDS:
            if value is not None:
                filters[lookup] = value
        elif value and ANY_PREFERENCE not in value:
            filters[lookup] = value

    for field, lookup in MATRIMONIAL_PROFILE_BOOLEAN_FIELD_FILTERS.items():
        value = getattr(preference, field, None)
        if value and ANY_PREFERENCE not in value:
            filters[lookup] = value[0] == 'YES'

    if filters:
        matches = matches.filter(**filters)
    return matches


def getMatchesLookingForYou(user):
    matches = getBaseMatches(user).filter(user__partnerPreference__isnull=False)
    user = get_user_model().objects.select_related(*USER_PROFILE_RELATIONS).get(pk=user.pk)

    matrimonial = getattr(user, 'matrimonialProfile', None)
    religious = getattr(user, 'religiousProfile', None)
    education = getattr(user, 'educationProfile', None)
    career = getattr(user, 'careerProfile', None)
    location = getattr(user, 'locationProfile', None)
    family = getattr(user, 'familyProfile', None)

    myAge = matrimonial.age if matrimonial else None
    myHeight = matrimonial.height if matrimonial else None

    if myAge is not None:
        matches = matches.filter(
            Q(user__partnerPreference__minAge__isnull=True) |
            Q(user__partnerPreference__minAge__lte=myAge),
            Q(user__partnerPreference__maxAge__isnull=True) |
            Q(user__partnerPreference__maxAge__gte=myAge),
        )

    if myHeight is not None:
        matches = matches.filter(
            Q(user__partnerPreference__minHeight__isnull=True) |
            Q(user__partnerPreference__minHeight__lte=myHeight),

            Q(user__partnerPreference__maxHeight__isnull=True) |
            Q(user__partnerPreference__maxHeight__gte=myHeight),
        )

    myStatus = {
        'maritalStatus': matrimonial.maritalStatus if matrimonial else None,
        'children': matrimonial.children if matrimonial else None,
        'nationality': matrimonial.nationality if matrimonial else None,
        'physicalStatus': matrimonial.physicalStatus if matrimonial else None,
        'eatingHabit': matrimonial.eatingHabit if matrimonial else None,
        'smokingHabit': matrimonial.smokingHabit if matrimonial else None,
        'languages': matrimonial.languages if matrimonial else None,
        'residency': location.residency if location else None,
        'citizenship': location.citizenShip if location else None,
        'educationLevel': education.educationLevel if education else None,
        'employmentStatus': career.employmentStatus if career else None,
        'industry': career.industry if career else None,
        'madhab': religious.madhab if religious else None,
        'prayerFrequency': religious.prayerFrequency if religious else None,
        'quranReading': religious.quranReading if religious else None,
        'observesFasting': (
            'YES' if religious.observesFasting is True
            else 'NO' if religious.observesFasting is False
            else None
        ) if religious else None,
        'familyStatus': family.familyStatus if family else None,
        'familyType': family.familyType if family else None,
        'familyValue': family.familyValue if family else None,
    }

    preferenceTable = PartnerPreference._meta.db_table

    def matchesJSONPreference(queryset, field, myValue):
        if myValue is None or myValue == '' or myValue == []:
            return queryset

        values = list(myValue) if isinstance(myValue, (list, tuple)) else [myValue]
        values = [
            str(value)
            for value in values
            if value not in (None, '')
        ]

        if not values:
            return queryset

        if field == 'children':
            childCount = int(myValue)
            values = [str(childCount)]

            if childCount >= 5:
                values.append(FIVE_OR_MORE_CHILDREN)

        column = f'"{preferenceTable}"."{field}"'
        placeholders = ', '.join(['%s'] * len(values))
        sql = f"""
            (
                {column} IS NULL
                OR json_array_length({column}) = 0
                OR EXISTS (
                    SELECT 1
                    FROM json_each({column}) AS preference
                    WHERE preference.value = %s
                    OR preference.value IN ({placeholders})
                )
            )
        """
        return queryset.extra(where=[sql], params=[ANY_PREFERENCE, *values])

    for field, myValue in myStatus.items():
        matches = matchesJSONPreference(matches, field, myValue)

    return matches.distinct()


def getMatchesNonSmokers(user):
    return getBaseMatches(user).filter(smokingHabit=SmokingHabit.NON_SMOKER)


def getMatchesWillingToRelocate(user):
    return getBaseMatches(user).filter(user__locationProfile__willingToRelocate=True)


def registerProfileView(viewer, viewed):
    view = ProfileView.objects.filter(viewer=viewer, viewed=viewed).update(viewedAt=timezone.now())
    if not view:
        ProfileView.objects.create(viewer=viewer, viewed=viewed)


def filterProfilesBySearchForm(form, profiles):
    if not form.is_bound or not form.is_valid():
        return profiles

    filters = form.cleaned_data

    if filters['minAge']:
        profiles = profiles.filter(dateOfBirth__lte=utils.getDateOfBirthFromAge(int(filters['minAge'])))
    if filters['maxAge']:
        profiles = profiles.filter(dateOfBirth__gt=utils.getDateOfBirthFromAge(int(filters['maxAge']) + 1))

    for field, lookup in MATRIMONIAL_PROFILE_FIELD_FILTERS.items():
        value = filters.get(field)
        if value:
            profiles = profiles.filter(**{lookup: value})

    if filters['children']:
        childFilters = Q()
        for choice in filters['children']:
            if choice == FIVE_OR_MORE_CHILDREN:
                childFilters |= Q(children__gte=5)
            else:
                childFilters |= Q(children=int(choice))
        profiles = profiles.filter(childFilters)

    if filters['language']:
        languageFilters = Q()
        for language in filters['language']:
            languageFilters |= Q(languages__icontains=f'"{language}"')
        profiles = profiles.filter(languageFilters)

    for field, lookup in MATRIMONIAL_PROFILE_BOOLEAN_FIELD_FILTERS.items():
        if filters.get(field):
            profiles = profiles.filter(**{lookup: filters[field][0] == 'YES'})

    if filters['citizenship']:
        citizenshipFilters = Q()
        for citizenship in filters['citizenship']:
            citizenshipFilters |= Q(user__locationProfile__citizenShip__icontains=f'"{citizenship}"')
        profiles = profiles.filter(citizenshipFilters)

    if filters['profileCreated']:
        days = int(filters['profileCreated'])
        profiles = profiles.filter(user__date_joined__date__gte=timezone.localdate() - timedelta(days=days - 1))

    if filters['verified']:
        profiles = profiles.filter(user__isVerified=True)

    return profiles


def sortProfilesBySortOption(sort, profiles):
    if sort == 'recently-active':
        profiles = profiles.order_by('-user__last_login', 'pk')
    elif sort == 'newly-joined':
        profiles = profiles.order_by('-user__date_joined', 'pk')
    return profiles


def getPartnerPreferenceCompatibility(profile, viewer):
    preference = getattr(profile.user, 'partnerPreference', None)
    if not preference:
        return {'comparisons': [], 'matchedCount': 0, 'comparedCount': 0}

    viewer = get_user_model().objects.select_related(*USER_PROFILE_RELATIONS).get(pk=viewer.pk)

    def viewerValue(relation, field):
        related = getattr(viewer, relation, None)
        return getattr(related, field, None) if related else None

    heightLabels = dict((str(key), label) for key, label in Height.choices)

    comparisons = [
        utils.compareRange(
            'Age', 'age',
            preference.minAge, preference.maxAge,
            viewerValue('matrimonialProfile', 'age'),
        ),
        utils.compareRange(
            'Height', 'height',
            preference.minHeight, preference.maxHeight,
            viewerValue('matrimonialProfile', 'height'),
            labels=heightLabels,
        ),
    ]
    comparisons.extend(
        utils.compareChoice(
            label,
            field,
            getattr(preference, field),
            viewerValue(relation, viewerField),
        )
        for label, field, relation, viewerField in CHOICE_COMPARISON_FIELDS
    )

    expectation = preference.additionalExpectations.strip()
    comparisons.append({
        'label': 'Additional expectations',
        'field': 'additionalExpectations',
        'value': expectation or 'Not specified',
        'status': None,
    })

    statuses = [item['status'] for item in comparisons]
    return {
        'comparisons': comparisons,
        'matchedCount': statuses.count('match'),
        'comparedCount': statuses.count('match') + statuses.count('mismatch'),
    }


MATCHES_FILTER_FUNCTIONS = {
    'shortlisted-by-you': getMatchesShortlistedByUser,
    'shortlisted-you': getMatchesShortlistedUser,
    'viewed-you': getMatchesViewedUser,
    'viewed-by-you': getMatchesViewedByUser,
    'newly-joined': getMatchesJoinedRecently,
    'verified': getMatchesVerified,
    'recently-active': getMatchesRecentlyActive,
    'created-by-family': getMatchesCreatedByParentOrRelative,
    'single': getMatchesSingle,
    'divorced': getMatchesDivorced,
    'widowed': getMatchesWidowed,
    'no-children': getMatchesWithoutChildren,
    'with-children': getMatchesWithChildren,
    'age-18-25': getMatchesBetween18And25,
    'age-26-35': getMatchesBetween26And35,
    'age-36-plus': getMatches36AndAbove,
    'mutual': getMatchesMatchingMyPreference,
    'looking-for-you': getMatchesLookingForYou,
    'madhab': getMatchesByMadhab,
    'prayer': getMatchesByPrayerFrequency,
    'eating': getMatchesByEatingHabit,
    'education': getMatchesByEducation,
    'non-smoker': getMatchesNonSmokers,
    'relocate': getMatchesWillingToRelocate,
}
