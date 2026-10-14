from .models import Project


def project_queryset():
    return Project.objects.select_related("owner").prefetch_related(
        "participants"
    )


def mark_favorites(request, projects):
    favorite_ids = set()
    if request.user.is_authenticated:
        favorite_ids = set(request.user.favorites.values_list("pk", flat=True))
    for project in projects:
        project.is_favorite = project.pk in favorite_ids
