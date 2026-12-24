from rest_framework.pagination import PageNumberPagination


class LimitPageNumberPagination(PageNumberPagination):
    """Постраничная пагинация с размером страницы из параметра limit."""

    page_size = 6
    page_size_query_param = 'limit'
    max_page_size = 100
