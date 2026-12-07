from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm

from core.models import (
    CareerProfile,
    BlockedProfile,
    EducationProfile,
    FamilyProfile,
    MatrimonialProfile,
    PartnerPreference,
    LocationProfile,
    ProfileView,
    ReligiousProfile,
    Shortlist,
    User,
    WaliProfile,
)


@admin.register(User)
class NikkahUserAdmin(UserAdmin):
    class UserAdminCreationForm(UserCreationForm):
        class Meta(UserCreationForm.Meta):
            model = User
            fields = ('username', 'email', 'first_name', 'last_name', 'phone', 'isVerified')

    add_form = UserAdminCreationForm
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'email', 'phone', 'isVerified')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined', 'updatedAt')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'first_name', 'last_name', 'phone', 'isVerified', 'password1', 'password2'),
        }),
    )

    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'phone',
        'isVerified',
        'is_active',
        'date_joined',
    )
    list_filter = (
        'isVerified',
        'is_active',
        'is_staff',
        'is_superuser',
        'date_joined',
    )
    search_fields = (
        'username',
        'email',
        'first_name',
        'last_name',
        'phone',
    )
    ordering = ('-date_joined',)
    list_per_page = 25
    readonly_fields = ('last_login', 'date_joined', 'updatedAt')


@admin.register(MatrimonialProfile)
class MatrimonialProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'gender',
        'dateOfBirth',
        'maritalStatus',
        'height',
        'nationality',
    )
    list_filter = (
        'gender',
        'maritalStatus',
        'physicalStatus',
        'eatingHabit',
        'smokingHabit',
        'nationality',
        'createdBy',
    )
    search_fields = (
        'user__username',
        'user__email',
        'user__first_name',
        'user__last_name',
        'user__phone',
        'nationality',
        'aboutMe',
    )
    ordering = ('-id',)
    list_select_related = ('user',)
    list_per_page = 25


@admin.register(PartnerPreference)
class PartnerPreferenceAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'minAge',
        'maxAge',
    )
    search_fields = (
        'user__username',
        'user__email',
        'user__phone',
    )
    ordering = ('user__username',)
    list_select_related = ('user',)


@admin.register(FamilyProfile)
class FamilyProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'fatherOccupation',
        'motherOccupation',
        'numberOfSiblings',
        'familyType',
        'familyStatus',
        'familyValue',
    )
    list_filter = (
        'familyType',
        'familyStatus',
        'familyValue',
    )
    search_fields = (
        'user__username',
        'user__email',
        'user__phone',
        'fatherOccupation',
        'motherOccupation',
        'aboutMyFamily',
    )
    list_select_related = ('user',)


@admin.register(WaliProfile)
class WaliAdmin(admin.ModelAdmin):
    list_display = (
        'fullName',
        'user',
        'relationship',
        'email',
        'phone',
        'consentToContact',
        'isVerified',
    )
    list_filter = (
        'relationship',
        'consentToContact',
        'isVerified',
    )
    search_fields = (
        'fullName',
        'email',
        'phone',
        'user__username',
        'user__email',
        'user__phone',
    )
    list_select_related = ('user',)


@admin.register(ReligiousProfile)
class ReligiousProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'madhab',
        'prayerFrequency',
        'quranReading',
        'observesFasting',
        'hijabStatus',
        'halalLifestyle',
    )
    list_filter = (
        'madhab',
        'prayerFrequency',
        'quranReading',
        'observesFasting',
        'hijabStatus',
        'halalLifestyle',
    )
    search_fields = (
        'user__username',
        'user__email',
        'user__phone',
        'description',
    )
    list_select_related = ('user',)


@admin.register(EducationProfile)
class EducationAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'educationLevel',
        'institution',
        'fieldOfStudy',
        'graduationYear',
    )
    list_filter = (
        'educationLevel',
        'graduationYear',
    )
    search_fields = (
        'user__username',
        'user__email',
        'user__phone',
        'institution',
        'fieldOfStudy',
    )
    ordering = ('-graduationYear',)
    list_select_related = ('user',)


@admin.register(CareerProfile)
class CareerProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'employmentStatus',
        'occupation',
        'industry',
    )
    list_filter = (
        'employmentStatus',
        'industry',
    )
    search_fields = (
        'user__username',
        'user__email',
        'user__phone',
        'occupation',
    )
    list_select_related = ('user',)


@admin.register(LocationProfile)
class LocationProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'town',
        'city',
        'nativePlace',
        'residency',
        'willingToRelocate',
    )
    list_filter = (
        'residency',
        'willingToRelocate',
    )
    search_fields = (
        'user__username',
        'user__email',
        'user__phone',
        'town',
        'city',
        'nativePlace',
        'residency',
    )
    list_select_related = ('user',)


@admin.register(Shortlist)
class ShortlistAdmin(admin.ModelAdmin):
    list_display = ('user', 'profile', 'createdAt')
    search_fields = (
        'user__username',
        'user__email',
        'profile__username',
        'profile__email',
    )
    list_select_related = ('user', 'profile')
    date_hierarchy = 'createdAt'


@admin.register(ProfileView)
class ProfileViewAdmin(admin.ModelAdmin):
    list_display = ('viewer', 'viewed', 'viewedAt')
    search_fields = (
        'viewer__username',
        'viewer__email',
        'viewed__username',
        'viewed__email',
    )
    list_select_related = ('viewer', 'viewed')
    date_hierarchy = 'viewedAt'


@admin.register(BlockedProfile)
class BlockedProfileAdmin(admin.ModelAdmin):
    list_display = ('blocker', 'blocked', 'reason_label', 'createdAt')
    search_fields = (
        'blocker__username',
        'blocker__email',
        'blocked__username',
        'blocked__email',
        'reason',
    )
    list_filter = ('reason',)
    list_select_related = ('blocker', 'blocked')
    date_hierarchy = 'createdAt'

    @admin.display(description='Reason')
    def reason_label(self, obj):
        return obj.get_reason_display()
