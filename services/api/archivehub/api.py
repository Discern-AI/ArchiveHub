from django.http import HttpRequest
from django.middleware.csrf import get_token
from ninja import NinjaAPI
from ninja.security import django_auth

from aiconnect.api import router as aiconnect_router
from archive.api import router as archive_router
from billing.api import router as billing_router
from community.api import router as community_router
from community.communities import router as communities_router
from culture.api import router as culture_router
from directory.api import router as directory_router
from explorer.api import router as explorer_router
from genealogy.api import router as genealogy_router
from genealogy.research import router as research_router
from history.api import router as old_dates_router
from interviews.api import router as interviews_router
from interviews.stories import router as stories_router
from lineages.api import router as lineages_router
from projects.api import router as projects_router
from publishing.api import router as publishing_router
from search.api import router as search_router
from sharing.api import router as sharing_router
from timemap.api import router as timemap_router

# django_auth is session-cookie auth; Ninja enforces CSRF on unsafe methods with it.
api = NinjaAPI(title="ArchiveHub API", version="1", auth=django_auth)
api.add_router("", projects_router)
api.add_router("", explorer_router)
api.add_router("", archive_router)
api.add_router("", genealogy_router)
api.add_router("", research_router)
api.add_router("", old_dates_router)
api.add_router("", interviews_router)
api.add_router("", stories_router)
api.add_router("", timemap_router)
api.add_router("", lineages_router)
api.add_router("", culture_router)
api.add_router("", publishing_router)
api.add_router("", search_router)
api.add_router("", community_router)
api.add_router("", communities_router)
api.add_router("", directory_router)
api.add_router("", billing_router)
api.add_router("", sharing_router)
api.add_router("", aiconnect_router)


@api.get("/health", auth=None)
def health(request: HttpRequest) -> dict:
    return {"status": "ok"}


@api.get("/csrf", auth=None)
def csrf(request: HttpRequest) -> dict:
    """Sets the csrftoken cookie so the browser app can send it on unsafe requests."""
    get_token(request)
    return {"ok": True}
