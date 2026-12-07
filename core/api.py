from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from core.models import Shortlist


@login_required
@require_POST
def toggleShortlistRequest(request, pk):
    profile = get_object_or_404(get_user_model().objects.exclude(id=request.user.pk), id=pk)
    shortlist = Shortlist.objects.filter(user=request.user, profile=profile).first()

    if shortlist:
        shortlist.delete()
        shortlisted = False
        message = 'Profile removed from your shortlist.'
    else:
        Shortlist.objects.create(user=request.user, profile=profile)
        shortlisted = True
        message = 'Profile has been shortlisted.'

    return JsonResponse({
        'shortlisted': shortlisted,
        'message': message,
    })
