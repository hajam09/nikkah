from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from core.models import Shortlist


@login_required
@require_POST
def toggleShortlistRequest(request, pk):
    user = get_object_or_404(get_user_model(), id=pk)
    shortlist = Shortlist.objects.filter(user=request.user, profile=user).first()

    if shortlist:
        shortlist.delete()
        shortlisted = False
        message = 'Profile removed from your shortlist.'
    else:
        Shortlist.objects.create(user=request.user, profile=user)
        shortlisted = True
        message = 'Profile has been shortlisted.'

    return JsonResponse({
        'shortlisted': shortlisted,
        'message': message,
    })
