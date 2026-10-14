from django.urls import path

from . import views

app_name = "users"

routes = [
    ("register/", views.register, "register"),
    ("login/", views.login_view, "login"),
    ("logout/", views.logout_view, "logout"),
    ("edit-profile/", views.edit_profile, "edit_profile"),
    ("change-password/", views.change_password, "change_password"),
    ("list/", views.participants, "list"),
    ("<int:pk>/", views.user_detail, "detail"),
]
urlpatterns = [path(route, view, name=name) for route, view, name in routes]
urlpatterns += [path(route.rstrip("/"), view) for route, view, _ in routes]
