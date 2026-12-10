from calendar import monthrange

from django.utils import timezone

from core.constants import (
    ANY_PREFERENCE,
    FIVE_OR_MORE_CHILDREN,
    PARTNER_PREFERENCES_DETAIL_PANEL,
)


def getDateOfBirthFromAge(age):
    today = timezone.localdate()
    year = today.year - age
    month = today.month
    return today.replace(year=year, month=month, day=min(today.day, monthrange(year, month)[1]))


def isBlank(value):
    return value is None or value == '' or (isinstance(value, (list, tuple)) and not value)


def choiceLabel(field, value):
    choices = PARTNER_PREFERENCES_DETAIL_PANEL.get(field, ())
    return dict((str(key), label) for key, label in choices).get(str(value), str(value))


def rangeLabel(minimum, maximum, labels=None):
    if labels:
        minimum = labels.get(str(minimum), minimum) if minimum is not None else None
        maximum = labels.get(str(maximum), maximum) if maximum is not None else None
    if minimum is not None and maximum is not None:
        return '{} to {}'.format(minimum, maximum)
    if minimum is not None:
        return '{} and above'.format(minimum)
    if maximum is not None:
        return 'Up to {}'.format(maximum)
    return 'Any'


def status(specified, available, isMatch):
    if not specified:
        return 'neutral'
    if not available:
        return 'unavailable'
    return 'match' if isMatch else 'mismatch'


def compareRange(label, field, minimum, maximum, viewerValue, labels=None):
    specified = minimum is not None or maximum is not None
    available = viewerValue is not None
    inRange = (
            available
            and (minimum is None or viewerValue >= minimum)
            and (maximum is None or viewerValue <= maximum)
    )
    return {
        'label': label,
        'field': field,
        'value': rangeLabel(minimum, maximum, labels),
        'status': status(specified, available, inRange),
    }


def viewerValues(field, viewerValue):
    """Normalise the viewer's value into a list of strings for set comparison."""
    if viewerValue is None:
        return []
    if isinstance(viewerValue, bool):
        return ['YES' if viewerValue else 'NO']
    if field == 'children':
        return [FIVE_OR_MORE_CHILDREN if viewerValue >= 5 else str(viewerValue)]
    if isinstance(viewerValue, (list, tuple)):
        return [str(value) for value in viewerValue]
    return [str(viewerValue)]


def compareChoice(label, field, preferenceValue, viewerValue):
    if isinstance(preferenceValue, (list, tuple)):
        specified = bool(preferenceValue) and ANY_PREFERENCE not in preferenceValue
        displayValue = (
            ', '.join(choiceLabel(field, value) for value in preferenceValue)
            if specified else 'Any'
        )
        isMatch = bool(
            {str(value) for value in preferenceValue}
            & set(viewerValues(field, viewerValue))
        )
    else:
        specified = preferenceValue is not None and preferenceValue != ''
        displayValue = choiceLabel(field, preferenceValue) if specified else 'Any'
        actualValues = viewerValues(field, viewerValue)
        actualValue = actualValues[0] if actualValues else None
        isMatch = str(preferenceValue) == str(actualValue)

    return {
        'label': label,
        'field': field,
        'value': displayValue,
        'status': status(specified, not isBlank(viewerValue), isMatch),
    }
