from http import HTTPStatus

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from common.views import json_login_required, page_context

from .forms import ProjectForm
from .models import Project
from .service import mark_favorites, project_queryset

User = get_user_model()


@ensure_csrf_cookie
@require_safe
def project_list(request):
    context = page_context(request, project_queryset(), "projects")
    mark_favorites(request, context["projects"])
    return render(request, "projects/project_list.html", context)


@ensure_csrf_cookie
@require_safe
def project_detail(request, pk):
    project = get_object_or_404(project_queryset(), pk=pk)
    mark_favorites(request, [project])
    return render(
        request, "projects/project-details.html", {"project": project}
    )


@login_required
@require_safe
def favorites(request):
    projects = project_queryset().filter(interested_users=request.user)
    for project in projects:
        project.is_favorite = True
    return render(
        request, "projects/favorite_projects.html", {"projects": projects}
    )


@login_required
@require_http_methods(["GET", "POST"])
def create_project(request):
    form = ProjectForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        with transaction.atomic():
            project = form.save(commit=False)
            project.owner = request.user
            project.save()
            project.participants.add(request.user)
        messages.success(request, "Проект опубликован.")
        return redirect("projects:detail", pk=project.pk)
    return render(
        request,
        "projects/create-project.html",
        {"form": form, "is_edit": False},
    )


@login_required
@require_http_methods(["GET", "POST"])
def edit_project(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if project.owner_id != request.user.pk:
        raise PermissionDenied
    form = ProjectForm(
        request.POST if request.method == "POST" else None, instance=project
    )
    if form.is_valid():
        form.save()
        messages.success(request, "Изменения сохранены.")
        return redirect("projects:detail", pk=project.pk)
    return render(
        request,
        "projects/create-project.html",
        {"form": form, "is_edit": True},
    )


@require_POST
@json_login_required
def toggle_favorite(request, pk):
    project = get_object_or_404(Project, pk=pk)
    # Блокировка пользователя сериализует изменения избранного.
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=request.user.pk)
        favorited = not user.favorites.filter(pk=project.pk).exists()
        if favorited:
            user.favorites.add(project)
        else:
            user.favorites.remove(project)
    return JsonResponse({"status": "ok", "favorited": favorited})


@require_POST
@json_login_required
def toggle_participate(request, pk):
    with transaction.atomic():
        project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
        if project.owner_id == request.user.pk:
            return JsonResponse(
                {
                    "status": "error",
                    "message": "Автор уже участвует в проекте.",
                },
                status=HTTPStatus.FORBIDDEN,
            )
        participant = not project.participants.filter(
            pk=request.user.pk
        ).exists()
        if participant and project.status == Project.Status.CLOSED:
            return JsonResponse(
                {"status": "error", "message": "Проект уже завершён."},
                status=HTTPStatus.CONFLICT,
            )
        if participant:
            project.participants.add(request.user)
        else:
            project.participants.remove(request.user)
    return JsonResponse({"status": "ok", "participant": participant})


@require_POST
@json_login_required
def complete_project(request, pk):
    with transaction.atomic():
        project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
        if project.owner_id != request.user.pk:
            return JsonResponse(
                {
                    "status": "error",
                    "message": "Завершить проект может автор.",
                },
                status=HTTPStatus.FORBIDDEN,
            )
        if project.status != Project.Status.OPEN:
            return JsonResponse(
                {"status": "error", "message": "Проект уже завершён."},
                status=HTTPStatus.CONFLICT,
            )
        project.status = Project.Status.CLOSED
        project.save(update_fields=["status"])
    return JsonResponse({"status": "ok", "project_status": "closed"})
