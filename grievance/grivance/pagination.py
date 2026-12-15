from django.core.paginator import Paginator


def paginate_queryset(request, queryset, per_page=10):
    """Paginate queryset and return (page_obj, query_string_without_page)."""
    paginator = Paginator(queryset, per_page)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
    params = request.GET.copy()
    params.pop("page", None)
    return page_obj, params.urlencode()
