from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect

from core.models import MatrimonialProfile


def profile_required(view_func):
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        profile = MatrimonialProfile.objects.filter(user=request.user).first()
        if profile is None:
            messages.info(
                request,
                'Please complete your matrimonial profile first.'
            )
            return redirect('core:settings-matrimonial')

        request.user.matrimonialProfile = profile
        return view_func(request, *args, **kwargs)

    return wrapped_view
