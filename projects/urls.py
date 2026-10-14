from django.urls import path

from . import views

app_name = "projects"

routes = [
    ("list/", views.project_list, "list"),
    ("favorites/", views.favorites, "favorites"),
    ("create-project/", views.create_project, "create"),
    ("<int:pk>/", views.project_detail, "detail"),
    ("<int:pk>/edit/", views.edit_project, "edit"),
    ("<int:pk>/toggle-favorite/", views.toggle_favorite, "toggle_favorite"),
    (
        "<int:pk>/toggle-participate/",
        views.toggle_participate,
        "toggle_participate",
    ),
    ("<int:pk>/complete/", views.complete_project, "complete"),
]
urlpatterns = [path(route, view, name=name) for route, view, name in routes]
urlpatterns += [path(route.rstrip("/"), view) for route, view, _ in routes]
