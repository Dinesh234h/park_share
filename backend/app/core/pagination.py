"""Optional bounded pages for array endpoints, preserving existing API clients."""
from typing import Annotated

from fastapi import HTTPException, Query, Response
from sqlalchemy import func, select

PageLimit = Annotated[int | None, Query(ge=1, le=100, description="Optional page size")]
PageOffset = Annotated[int, Query(ge=0, le=2147483647, description="Zero-based offset (requires limit)")]


def validate_page(limit, offset):
    if offset and limit is None:
        raise HTTPException(422, "Specify limit when using offset.")


def page_headers(response: Response, total: int, limit: int, offset: int):
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Limit"] = str(limit)
    response.headers["X-Offset"] = str(offset)


def page_query(db, query, response, limit, offset):
    """Limit rows in SQL after filtering; count only eligible rows."""
    validate_page(limit, offset)
    if limit is None:
        return query
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    page_headers(response, total, limit, offset)
    return query.limit(limit).offset(offset)


def page_results(rows, response, limit, offset):
    """Ranked search is globally sorted before slicing to preserve scores."""
    validate_page(limit, offset)
    if limit is None:
        return rows
    page_headers(response, len(rows), limit, offset)
    return rows[offset:offset + limit]
