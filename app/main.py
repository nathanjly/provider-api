"""
The web layer. This file only WIRES the other modules together; the real
logic lives in validators / npi_client / normalizer / cache / favorites_repo.

Run locally with:
    uvicorn app.main:app --reload
then open http://localhost:8000/docs for a clickable test page.

How FastAPI works in one paragraph:
    @app.get("/path") registers the function below it as the handler for GET
    requests to that path. Function arguments are filled in automatically:
    names that appear in the path like {npi} come from the URL, other simple
    arguments come from the query string (?city=Reno), and arguments with
    Depends(...) are created by calling the given function ("dependency
    injection"). Whatever the function returns is converted to JSON.
"""
from fastapi import Depends, FastAPI, HTTPException

from app import config
from app.cache import TTLCache, make_key
from app.favorites_repo import DuplicateFavoriteError, FavoritesRepo
from app.models import Provider
from app.normalizer import normalize
from app.npi_client import NPIClient, NPIRegistryError
from app.validators import is_valid_npi, validate_search_params

app = FastAPI(
    title="Provider Lookup API",
    description="Search the public NPI Registry and save favorite providers.",
    version=config.APP_VERSION,
)

# ---------------------------------------------------------------------------
# Dependencies
#
# Each get_* function hands a route the object it needs. Routes never create
# these objects themselves. That is what lets integration tests swap in a fake
# client or a temporary database with app.dependency_overrides[get_client] = ...
#
# The objects are created lazily (on first use) and then reused, so the whole
# app shares one client, one cache, and one database connection.
# ---------------------------------------------------------------------------
_client = None
_cache = None
_repo = None


def get_client():
    global _client  # "global" lets us assign to the module-level variable
    if _client is None:
        _client = NPIClient()
    return _client


def get_cache():
    global _cache
    if _cache is None:
        _cache = TTLCache(ttl_seconds=config.CACHE_TTL_SECONDS)
    return _cache


def get_repo():
    global _repo
    if _repo is None:
        _repo = FavoritesRepo(config.DB_PATH)
    return _repo


def lookup_raw_provider(npi, client, cache):
    """Get a raw provider record by NPI, using the cache when possible.
    Shared by the lookup route and the add-favorite route."""
    key = make_key("npi", npi)
    raw = cache.get(key)
    if raw is None:                      # cache miss -> ask the registry
        try:
            raw = client.get_by_npi(npi)
        except NPIRegistryError as exc:
            # 502 Bad Gateway = "a server I depend on failed"
            raise HTTPException(status_code=502, detail=str(exc))
        if raw is not None:
            cache.set(key, raw)          # remember it for next time
    return raw


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    """Simple 'is it alive?' check. Also shows which version is deployed."""
    return {"status": "ok", "version": config.APP_VERSION}


# response_model tells FastAPI what shape the JSON will be (used for /docs
# and to double-check our output).
@app.get("/providers/search", response_model=list[Provider])
def search_providers(
    state: str = None,
    city: str = None,
    postal_code: str = None,
    limit: int = 10,
    client: NPIClient = Depends(get_client),
    cache: TTLCache = Depends(get_cache),
):
    # 1. Validate the input. 422 = "Unprocessable Entity", i.e. bad input.
    try:
        validate_search_params(state=state, city=city, postal_code=postal_code)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # 2. Check the cache.
    key = make_key("search", state, city, postal_code, limit)
    raw_results = cache.get(key)

    # 3. Cache miss: call the registry and store the answer.
    if raw_results is None:
        try:
            raw_results = client.search(state=state, city=city, postal_code=postal_code, limit=limit)
        except NPIRegistryError as exc:
            raise HTTPException(status_code=502, detail=str(exc))
        cache.set(key, raw_results)

    # 4. Normalize every raw record into a clean Provider.
    return [normalize(raw) for raw in raw_results]


@app.get("/providers/{npi}", response_model=Provider)
def get_provider(
    npi: str,
    client: NPIClient = Depends(get_client),
    cache: TTLCache = Depends(get_cache),
):
    if not is_valid_npi(npi):
        raise HTTPException(status_code=422, detail="Invalid NPI (must be 10 digits with a valid check digit)")

    raw = lookup_raw_provider(npi, client, cache)
    if raw is None:
        raise HTTPException(status_code=404, detail=f"No provider found with NPI {npi}")
    return normalize(raw)


@app.get("/users/{user_id}/favorites", response_model=list[Provider])
def list_favorites(user_id: str, repo: FavoritesRepo = Depends(get_repo)):
    return repo.list(user_id)


# status_code=201 means "Created", the standard answer when something new is saved.
@app.post("/users/{user_id}/favorites/{npi}", response_model=Provider, status_code=201)
def add_favorite(
    user_id: str,
    npi: str,
    client: NPIClient = Depends(get_client),
    cache: TTLCache = Depends(get_cache),
    repo: FavoritesRepo = Depends(get_repo),
):
    if not is_valid_npi(npi):
        raise HTTPException(status_code=422, detail="Invalid NPI (must be 10 digits with a valid check digit)")

    raw = lookup_raw_provider(npi, client, cache)
    if raw is None:
        raise HTTPException(status_code=404, detail=f"No provider found with NPI {npi}")

    provider = normalize(raw)
    try:
        repo.add(user_id, provider)
    except DuplicateFavoriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc))  # 409 = Conflict
    return provider


# 204 = "No Content": success, with nothing to send back.
@app.delete("/users/{user_id}/favorites/{npi}", status_code=204)
def remove_favorite(user_id: str, npi: str, repo: FavoritesRepo = Depends(get_repo)):
    removed = repo.remove(user_id, npi)
    if not removed:
        raise HTTPException(status_code=404, detail=f"{npi} is not in {user_id}'s favorites")
