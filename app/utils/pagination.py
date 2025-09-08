"""
Pagination utilities for consistent pagination across the application
"""
from flask import request, url_for
from urllib.parse import urlencode, urlparse, parse_qs


def get_pagination_info(pagination, endpoint, **kwargs):
    """
    Generate pagination information for templates
    
    Args:
        pagination: Flask-SQLAlchemy pagination object
        endpoint: Flask endpoint name for URL generation
        **kwargs: Additional parameters to include in URLs
    
    Returns:
        dict: Pagination information for templates
    """
    # Get current request args and merge with kwargs
    args = request.args.to_dict()
    args.update(kwargs)
    
    def make_url(page):
        """Generate URL for a specific page"""
        url_args = args.copy()
        url_args['page'] = page
        return url_for(endpoint, **url_args)
    
    pagination_info = {
        'pagination': pagination,
        'has_prev': pagination.has_prev,
        'has_next': pagination.has_next,
        'prev_num': pagination.prev_num,
        'next_num': pagination.next_num,
        'page': pagination.page,
        'pages': pagination.pages,
        'per_page': pagination.per_page,
        'total': pagination.total,
        'prev_url': make_url(pagination.prev_num) if pagination.has_prev else None,
        'next_url': make_url(pagination.next_num) if pagination.has_next else None,
        'make_url': make_url,
        'iter_pages': lambda: pagination.iter_pages(left_edge=1, right_edge=1, left_current=1, right_current=2)
    }
    
    return pagination_info


def paginate_query(query, page=None, per_page=20, error_out=False):
    """
    Helper function to paginate a SQLAlchemy query
    
    Args:
        query: SQLAlchemy query object
        page: Page number (gets from request if not provided)
        per_page: Items per page
        error_out: Whether to raise error for invalid page numbers
    
    Returns:
        Paginated query result
    """
    if page is None:
        page = request.args.get('page', 1, type=int)
    
    return query.paginate(
        page=page,
        per_page=per_page,
        error_out=error_out
    )


class PaginationConfig:
    """Configuration constants for pagination"""
    DEFAULT_PER_PAGE = 20
    SMALL_PER_PAGE = 10
    LARGE_PER_PAGE = 50
    
    # Page sizes for different sections
    DASHBOARD_RECENT_ITEMS = 10
    ADMIN_EXAMS = 10
    ADMIN_USERS = 20
    ADMIN_RESULTS = 20
    ADMIN_QUESTIONS = 20
    EXAM_ATTEMPTS = 15
    ACTIVITIES = 20
    USER_ATTEMPTS = 15


def get_per_page_options():
    """Get available per-page options for user selection"""
    return [10, 20, 50, 100]


def get_pagination_summary(pagination):
    """
    Get a human-readable summary of pagination
    
    Args:
        pagination: Flask-SQLAlchemy pagination object
    
    Returns:
        str: Summary like "Showing 1-20 of 150 results"
    """
    if pagination.total == 0:
        return "No results found"
    
    start = (pagination.page - 1) * pagination.per_page + 1
    end = min(pagination.page * pagination.per_page, pagination.total)
    
    return f"Showing {start}-{end} of {pagination.total} results"
