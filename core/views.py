from django.contrib import messages
from django.contrib.auth import get_user_model, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.core.paginator import Paginator
from django.db.models import F
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from core import service
from core.choices import Gender
from core.constants import (
    USER_PROFILE_RELATIONS,
    PROFILE_SECTIONS,
    MATCHES_PANEL_SECTIONS, SORT_BY_OPTIONS,
)
from core.decorators import profile_required
from core.forms import (
    AccountDeactivationForm,
    BlockedProfileForm,
    CareerProfileForm,
    EducationProfileForm,
    FamilyProfileForm,
    LoginForm,
    MatrimonialProfileForm,
    PasswordChangeForm,
    PartnerPreferenceForm,
    PersonalProfileForm,
    ProfileVisibilityForm,
    LocationProfileForm,
    ProfileSearchForm,
    ReligiousProfileForm,
    WaliProfileForm,
)
from core.models import (
    CareerProfile,
    BlockedProfile,
    EducationProfile,
    FamilyProfile,
    MatrimonialProfile,
    PartnerPreference,
    LocationProfile,
    ReligiousProfile,
    WaliProfile,
)
from core.service import MATCHES_FILTER_FUNCTIONS


class UserLoginView(LoginView):
    template_name = 'core/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True


def indexView(request):
    if not request.user.is_authenticated:
        return render(request, 'core/home.html')

    user = get_user_model().objects.select_related(*USER_PROFILE_RELATIONS).get(pk=request.user.pk)
    setupSections = [
        {
            'label': label,
            'url': url,
            'complete': hasattr(user, relation),
        }
        for label, url, relation in PROFILE_SECTIONS
    ]

    completed = sum(section['complete'] for section in setupSections)
    context = {
        'setupSections': setupSections,
        'completedSections': completed,
        'setupPercentage': round(completed / len(setupSections) * 100),
    }
    return render(request, 'core/home.html', context)


@login_required
@profile_required
def searchView(request):
    gender = request.user.matrimonialProfile.gender
    form = ProfileSearchForm(request.GET or None, includeHijabStatus=gender == Gender.MALE)

    profiles = service.filterProfilesBySearchForm(form, service.getBaseMatches(request.user))
    page = Paginator(profiles, 10).get_page(request.GET.get('page'))

    queryParameters = request.GET.copy()
    queryParameters.pop('page', None)

    return render(request, 'core/search.html', {
        'form': form,
        'profiles': page,
        'queryParameters': queryParameters.urlencode(),
    })


@login_required
@profile_required
def matchesView(request):
    query = request.GET.get('match')
    filterFunction = MATCHES_FILTER_FUNCTIONS.get(query, service.getBaseMatches)
    profiles = filterFunction(request.user)

    gender = request.user.matrimonialProfile.gender
    profileSearchForm = ProfileSearchForm(request.GET or None, includeHijabStatus=gender == Gender.MALE)
    profiles = service.filterProfilesBySearchForm(profileSearchForm, profiles)

    selectedSort = request.GET.get('sort', 'recommended')
    if not any(option['value'] == selectedSort for option in SORT_BY_OPTIONS):
        selectedSort = 'recommended'

    profiles = service.sortProfilesBySortOption(selectedSort, profiles)
    page = Paginator(profiles, 10).get_page(request.GET.get('page'))

    advancedFilterParameters = request.GET.copy()
    for parameter in ('page', 'match', 'sort'):
        advancedFilterParameters.pop(parameter, None)

    matchesHeading = next(
        (
            panel.heading
            for section in MATCHES_PANEL_SECTIONS
            for panel in section['panels']
            if panel.match == query
        ),
        'Your matches'
    )

    return render(request, 'core/matches.html', {
        'profiles': page,
        'matchesHeading': matchesHeading,
        'panelSections': MATCHES_PANEL_SECTIONS,
        'sortOptions': SORT_BY_OPTIONS,
        'selectedSort': selectedSort,
        'profileSearchForm': profileSearchForm,
        'advancedFilterParameters': [
            (name, value)
            for name, values in advancedFilterParameters.lists()
            for value in values
        ],
        'advancedFilterQuery': advancedFilterParameters.urlencode(),
    })


@login_required
@profile_required
def profileView(request, pk):
    profile = get_object_or_404(service.getBaseMatches(request.user), user__pk=pk)
    form = BlockedProfileForm(request.POST or None, blocker=request.user, blocked=profile.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(
            request,
            'This profile has been blocked.'
        )
        return redirect('core:matches-view')

    service.registerProfileView(request.user, profile.user)
    return render(request, 'core/profile.html', {
        'profile': profile,
        'partnerPreferenceCompatibility': service.getPartnerPreferenceCompatibility(profile, request.user),
        'previousProfile': None,
        'nextProfile': None,
        'blockForm': form
    })


@login_required
def settingsPersonalProfileView(request):
    form = PersonalProfileForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(
            request,
            'Your personal profile has been updated.'
        )
        return redirect('core:settings-personal')
    return render(request, 'core/settings/settings-personal-profile.html', {'form': form})


@login_required
def settingsProfileStatusView(request):
    form = ProfileVisibilityForm(
        request.POST or None,
        initial={'action': 'pause' if request.user.isProfileActive else 'resume'},
    )
    if request.method == 'POST' and form.is_valid():
        request.user.isProfileActive = form.cleaned_data['action'] == 'resume'
        request.user.save(update_fields=['isProfileActive', 'updatedAt'])
        message = (
            'Your profile is now visible to other members.'
            if request.user.isProfileActive
            else 'Your profile has been paused and is hidden from discovery.'
        )
        messages.success(
            request,
            message
        )
        return redirect('core:settings-visibility')
    return render(request, 'core/settings/settings-visibility.html', {'form': form})


@login_required
def settingsDeleteAccountView(request):
    form = AccountDeactivationForm(request.POST or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        request.user.is_active = False
        request.user.save(update_fields=['is_active'])
        logout(request)
        messages.success(
            request,
            'Your account has been deactivated. Your profile data has been retained.'
        )
        return redirect('core:login-view')
    return render(request, 'core/settings/settings-delete.html', {'form': form})


class UserPasswordChangeView(PasswordChangeView):
    form_class = PasswordChangeForm
    template_name = 'core/settings/password.html'
    success_url = reverse_lazy('core:settings-password')

    def form_valid(self, form):
        messages.success(
            self.request,
            'Your password has been changed.'
        )
        return super().form_valid(form)


@login_required
def settingsMatrimonialProfileView(request):
    profile = MatrimonialProfile.objects.filter(user=request.user).first()
    form = MatrimonialProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.save()
        messages.success(
            request,
            'Your matrimonial profile has been updated.'
        )
        return redirect('core:settings-matrimonial')
    return render(request, 'core/settings/settings-matrimonial-profile.html', {'form': form})


@login_required
@profile_required
def settingsReligiousProfileView(request):
    profile = ReligiousProfile.objects.filter(user=request.user).first()
    form = ReligiousProfileForm(request.POST or None, instance=profile, gender=request.user.matrimonialProfile.gender)
    if request.method == 'POST' and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.save()
        messages.success(
            request,
            'Your religious profile has been updated.'
        )
        return redirect('core:settings-religious')
    return render(request, 'core/settings/settings-religious-profile.html', {'form': form})


@login_required
def settingsEducationProfileView(request):
    profile = EducationProfile.objects.filter(user=request.user).first()
    form = EducationProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.save()
        messages.success(
            request,
            'Your education profile has been updated.'
        )
        return redirect('core:settings-education')
    return render(request, 'core/settings/settings-education-profile.html', {'form': form})


@login_required
def settingsCareerProfileView(request):
    profile = CareerProfile.objects.filter(user=request.user).first()
    form = CareerProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.save()
        messages.success(
            request,
            'Your career profile has been updated.'
        )
        return redirect('core:settings-career')
    return render(request, 'core/settings/settings-career-profile.html', {'form': form})


@login_required
def settingsLocationProfileView(request):
    profile = LocationProfile.objects.filter(user=request.user).first()
    form = LocationProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.save()
        messages.success(
            request,
            'Your location profile has been updated.'
        )
        return redirect('core:settings-location')
    return render(request, 'core/settings/settings-location-profile.html', {'form': form})


@login_required
def settingsFamilyProfileView(request):
    profile = FamilyProfile.objects.filter(user=request.user).first()
    form = FamilyProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.save()
        messages.success(
            request,
            'Your family profile has been updated.'
        )
        return redirect('core:settings-family')
    return render(request, 'core/settings/settings-family-profile.html', {'form': form})


@login_required
def settingsWaliProfileView(request):
    profile = WaliProfile.objects.filter(user=request.user).first()
    form = WaliProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.save()
        messages.success(
            request,
            'Your wali profile has been updated.'
        )
        return redirect('core:settings-wali')
    return render(request, 'core/settings/settings-wali-profile.html', {'form': form})


@login_required
def partnerPreferenceSettingsView(request):
    preference = PartnerPreference.objects.filter(user=request.user).first()
    form = PartnerPreferenceForm(request.POST or None, instance=preference)
    if request.method == 'POST' and form.is_valid():
        preference = form.save(commit=False)
        preference.user = request.user
        preference.save()
        messages.success(
            request,
            'Your partner preference has been updated.'
        )
        return redirect('core:settings-preferences')
    return render(request, 'core/settings/settings-partner-preference.html', {'form': form})


@login_required
def settingsBlockedProfilesView(request):
    blockedProfiles = BlockedProfile.objects.filter(blocker=request.user).select_related('blocked').order_by(
        '-createdAt')
    return render(request, 'core/settings/settings-blocked-profiles.html', {
        'blockedProfiles': blockedProfiles
    })


@login_required
@require_POST
def unblockProfileRequest(request, pk):
    blockedProfile = get_object_or_404(BlockedProfile, pk=pk, blocker=request.user)
    blockedProfile.delete()
    messages.success(
        request,
        'This profile has been unblocked.'
    )
    return redirect('core:settings-blocked')
