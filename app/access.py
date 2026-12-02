"""The access rule of CounselBot, written twice.

can_see() is the rule in plain Python. The app never calls it on search
results; the tests use it as the reference that checks Qdrant.

build_qdrant_filter() is the same rule as a Qdrant filter. It is the one that
protects the app, because Qdrant applies it inside the search.
"""

from qdrant_client import models

from app.config import ALL_MATTERS, NO_MATTER, ROLE_COLLECTIONS
from app.users import User


def can_see(user: User, doc: dict) -> bool:
    """Return True when the user may see the document.

    `doc` is one entry of manifest.json: it has "collection", "access_roles"
    and "matter_id".
    """
    collection_allowed = doc["collection"] in ROLE_COLLECTIONS.get(user.role, [])
    role_listed = user.role in doc["access_roles"]
    matter_allowed = (
        doc["matter_id"] == NO_MATTER
        or doc["matter_id"] in user.matters
        or ALL_MATTERS in user.matters
    )
    return collection_allowed and role_listed and matter_allowed


def build_qdrant_filter(user: User) -> models.Filter:
    """The three gates of can_see(), as conditions that Qdrant checks itself."""
    conditions = [
        models.FieldCondition(
            key="metadata.collection",
            match=models.MatchAny(any=ROLE_COLLECTIONS[user.role]),
        ),
        # On a list field, MatchValue means "the list contains this value".
        models.FieldCondition(
            key="metadata.access_roles",
            match=models.MatchValue(value=user.role),
        ),
    ]
    if ALL_MATTERS not in user.matters:
        conditions.append(
            models.FieldCondition(
                key="metadata.matter_id",
                match=models.MatchAny(any=[NO_MATTER, *user.matters]),
            )
        )
    return models.Filter(must=conditions)
