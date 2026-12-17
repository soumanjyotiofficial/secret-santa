from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.shortcuts import redirect, render


@login_required
def view_profile(request):
    user = request.user
    password_form = PasswordChangeForm(user)
    if request.method == "POST":
        if request.POST.get("action") == "password":
            password_form = PasswordChangeForm(user, request.POST)
            if password_form.is_valid():
                password_form.save()
                update_session_auth_hash(request, password_form.user)
                messages.success(request, "Password updated.")
                return redirect("my_profile")
        else:
            user.first_name = request.POST.get("first_name", "").strip()[:50]
            user.last_name = request.POST.get("last_name", "").strip()[:50]
            user.phone_number = request.POST.get("phone_number", "").strip()[:15]
            user.save(update_fields=["first_name", "last_name", "phone_number"])
            messages.success(request, "Your details have been updated.")
            return redirect("my_profile")
    return render(request, "account/profile.html", {"password_form": password_form})
