from functools import reduce
from itertools import combinations
from operator import or_

from django.db import models


def at_most_one_role(admin_field, manager_field, name, staff_field=None):
    """
    CheckConstraint for an admin / manager (/ staff) FK group: an action is
    done by one role, never several. All empty is allowed (unknown, or the
    account was deleted).
    """
    fields = [admin_field, manager_field] + ([staff_field] if staff_field else [])
    # At most one is set <=> all but one of them are null, whichever that is.
    all_but_one_null = reduce(
        or_,
        (
            models.Q(**{f"{field}__isnull": True for field in others})
            for others in combinations(fields, len(fields) - 1)
        ),
    )
    return models.CheckConstraint(  # pyright: ignore[reportCallIssue]  Django 4.2 uses check=
        check=all_but_one_null,  # pyright: ignore[reportCallIssue]
        name=name,
    )
