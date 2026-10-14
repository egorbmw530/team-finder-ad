from django.contrib import messages
from django.contrib.auth import (
    get_user_model,
    login,
    logout,
    update_session_auth_hash,
)
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_safe

from common.views import page_context

from .forms import LoginForm, ProfileForm, RegistrationForm

User = get_user_model()


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("projects:list")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error("email", "Этот email уже зарегистрирован.")
        else:
            messages.success(
                request, "Регистрация завершена. Войдите в аккаунт."
            )
            return redirect("users:login")
    return render(request, "users/register.html", {"form": form})


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("projects:list")
    form = LoginForm(
        request, request.POST if request.method == "POST" else None
    )
    if form.is_valid():
        login(request, form.user)
        target = (
            request.POST.get("next")
            or request.GET.get("next")
            or reverse("projects:list")
        )
        if not url_has_allowed_host_and_scheme(
            target,
            {request.get_host()},
            require_https=request.is_secure(),
        ):
            target = reverse("projects:list")
        return redirect(target)
    return render(request, "users/login.html", {"form": form})


@require_http_methods(["GET", "POST"])
def logout_view(request):
    logout(request)
    return redirect("projects:list")


@login_required
@require_http_methods(["GET", "POST"])
def edit_profile(request):
    form = ProfileForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=request.user,
    )
    if form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error(
                None, "Email или телефон уже занят. Проверьте данные."
            )
        else:
            messages.success(request, "Профиль сохранён.")
            return redirect("users:detail", pk=request.user.pk)
    return render(request, "users/edit_profile.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def change_password(request):
    form = PasswordChangeForm(
        request.user, request.POST if request.method == "POST" else None
    )
    if form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Пароль изменён.")
        return redirect("users:detail", pk=user.pk)
    return render(request, "users/change_password.html", {"form": form})


@require_safe
def user_detail(request, pk):
    user = get_object_or_404(
        User.objects.prefetch_related("owned_projects__participants"), pk=pk
    )
    return render(request, "users/user-details.html", {"user": user})


@require_safe
def participants(request):
    users = User.objects.all()
    active_filter = ""
    if request.user.is_authenticated:
        filters = {
            "owners-of-favorite-projects": {
                "owned_projects__interested_users": request.user
            },
            "owners-of-participating-projects": {
                "owned_projects__participants": request.user
            },
            "interested-in-my-projects": {"favorites__owner": request.user},
            "participants-of-my-projects": {
                "participated_projects__owner": request.user
            },
        }
        selected = request.GET.get("filter", "")
        if selected in filters:
            users = users.filter(**filters[selected]).distinct()
            active_filter = selected
    context = page_context(request, users, "participants")
    context["active_filter"] = active_filter
    return render(request, "users/participants.html", context)
