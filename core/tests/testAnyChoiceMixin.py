from django.test import SimpleTestCase

from core.constants import ANY_PREFERENCE
from core.forms import PartnerPreferenceForm, ProfileSearchForm


class TestAnyChoiceMixin(SimpleTestCase):
    forms = (PartnerPreferenceForm, ProfileSearchForm)

    def assertMaritalStatusSelection(self, selection, expected):
        for formClass in self.forms:
            with self.subTest(form=formClass.__name__):
                form = formClass(data={'maritalStatus': selection})
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.cleaned_data['maritalStatus'], expected)

    def testAnySentinelMeansNoMaritalStatusFilter(self):
        self.assertMaritalStatusSelection([ANY_PREFERENCE], [])

    def testSelectingEveryMaritalStatusMeansNoFilter(self):
        choices = PartnerPreferenceForm.base_fields['maritalStatus'].choices
        allChoices = [
            value for value, _ in choices
            if value != ANY_PREFERENCE
        ]

        self.assertMaritalStatusSelection(allChoices, [])

    def testSpecificMaritalStatusSelectionIsPreserved(self):
        choice = next(
            value for value, _ in PartnerPreferenceForm.base_fields['maritalStatus'].choices
            if value != ANY_PREFERENCE
        )

        self.assertMaritalStatusSelection([choice], [choice])
