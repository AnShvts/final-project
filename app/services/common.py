from app.schemas import Pagination


def page(rows, total, limit, offset):
    return {
        "data": rows,
        "pagination": Pagination(
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(rows) < total,
        ),
    }


def sqlstate(exc):
    return (
        getattr(exc.orig, "sqlstate", None)
        or getattr(exc.orig, "pgcode", None)
    )