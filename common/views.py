from functools import wraps
from http import HTTPStatus

from django.core.paginator import Paginator
from django.http import JsonResponse
from django.urls import reverse

from .constants import PAGE_SIZE


def page_context(request, queryset, context_name, page_size=PAGE_SIZE):
    page = Paginator(queryset, page_size).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    prefix = query.urlencode()
    return {
        context_name: page.object_list,
        "page_obj": page,
        "query_prefix": prefix + "&" if prefix else "",
    }


def json_login_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse(
                {
                    "status": "error",
                    "message": "Войдите в аккаунт или зарегистрируйтесь.",
                    "login_url": reverse("users:login"),
                },
                status=HTTPStatus.UNAUTHORIZED,
            )
        return view(request, *args, **kwargs)

    return wrapped
