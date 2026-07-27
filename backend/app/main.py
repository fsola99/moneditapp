"""HTTP surface for moneditapp."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .models import Asset, AssetInput, Currency, EntryInput, Rates, validate_month
from .money import plain
from .portfolio import history, value_month
from .prices import PriceCache
from .storage import Store

VERSION = "1.0.0"
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

settings = Settings()
store = Store(settings.database_path)
prices = PriceCache(settings.price_cache_seconds, settings.dolar_kind)


@asynccontextmanager
async def lifespan(_app):
    """Close the store when the application shuts down."""
    yield
    store.close()


app = FastAPI(title="moneditapp", version=VERSION, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_store():
    """Return the store backing this process."""
    return store


def get_prices():
    """Return the price cache backing this process."""
    return prices


def month_argument(month):
    """Return `month` if it is a YYYY-MM month.

    Raises HTTPException(422) otherwise.
    """
    try:
        return validate_month(month)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))


async def rates_for(month, db, cache):
    """Return the rates `month` is valued at.

    A month that was saved keeps the rates it was saved with; a month that was not yet
    saved is valued at the current ones.
    """
    return db.rates(month) or await cache.rates()


def previous_month(month, months):
    """Return the last month before `month` that has entries, or None if there is none."""
    earlier = [candidate for candidate in months if candidate < month]
    return earlier[-1] if earlier else None


@app.get("/api/health")
async def health(cache: PriceCache = Depends(get_prices)):
    """Report the service version and whether each price source is answering."""
    current = await cache.rates()
    return {
        "version": VERSION,
        "sources": {
            "ars": current.ars is not None,
            "btc": current.btc is not None,
            "spx": current.spx is not None,
        },
        "errors": current.source_errors,
    }


@app.get("/api/rates", response_model=Rates)
async def current_rates(
    refresh: bool = False, cache: PriceCache = Depends(get_prices)
):
    """Return the current price of one unit of each kind, in dollars."""
    return await cache.rates(force=refresh)


@app.get("/api/assets", response_model=list[Asset])
def list_assets(db: Store = Depends(get_store)):
    """Return every asset."""
    return db.assets()


@app.post("/api/assets", response_model=Asset, status_code=201)
def create_asset(data: AssetInput, db: Store = Depends(get_store)):
    """Add an asset."""
    return db.add_asset(data)


@app.put("/api/assets/{asset_id}", response_model=Asset)
def edit_asset(asset_id: int, data: AssetInput, db: Store = Depends(get_store)):
    """Replace an asset's details."""
    asset = db.update_asset(asset_id, data)
    if asset is None:
        raise HTTPException(status_code=404, detail="No such asset")
    return asset


@app.delete("/api/assets/{asset_id}", status_code=204)
def remove_asset(asset_id: int, db: Store = Depends(get_store)):
    """Remove an asset and everything recorded against it."""
    if not db.delete_asset(asset_id):
        raise HTTPException(status_code=404, detail="No such asset")


@app.get("/api/months", response_model=list[str])
def list_months(db: Store = Depends(get_store)):
    """Return every month that has entries, oldest first."""
    return db.months()


@app.get("/api/entries/{month}")
def read_entries(month: str, db: Store = Depends(get_store)):
    """Return what was held in `month`, as a list of entries."""
    month = month_argument(month)
    return [
        {"asset_id": asset_id, "quantity": plain(quantity), "contribution_usd": plain(contribution)}
        for asset_id, (quantity, contribution) in db.entries(month).items()
    ]


@app.put("/api/entries/{month}")
async def write_entries(
    month: str,
    entries: list[EntryInput],
    db: Store = Depends(get_store),
    cache: PriceCache = Depends(get_prices),
):
    """Replace what was held in `month`, recording the prices it is valued at."""
    month = month_argument(month)
    saved = db.save_entries(month, entries)
    db.save_rates(month, await cache.rates())
    return {"month": month, "saved": saved}


@app.delete("/api/entries/{month}", status_code=204)
def remove_month(month: str, db: Store = Depends(get_store)):
    """Discard a month."""
    month = month_argument(month)
    if not db.delete_month(month):
        raise HTTPException(status_code=404, detail="No such month")


@app.get("/api/portfolio/{month}")
async def read_portfolio(
    month: str,
    currency: Currency = Query(default=Currency.USD),
    db: Store = Depends(get_store),
    cache: PriceCache = Depends(get_prices),
):
    """Return `month` valued in `currency`, measured against the month before it."""
    month = month_argument(month)
    months = db.months()
    earlier = previous_month(month, months)

    return value_month(
        month=month,
        assets=db.assets(),
        entries=db.entries(month),
        previous_entries=db.entries(earlier) if earlier else {},
        rates=await rates_for(month, db, cache),
        previous_rates=(
            await rates_for(earlier, db, cache) if earlier else await cache.rates()
        ),
        currency=currency,
    )


@app.get("/api/history")
async def read_history(
    currency: Currency = Query(default=Currency.USD),
    db: Store = Depends(get_store),
    cache: PriceCache = Depends(get_prices),
):
    """Return net worth month by month, oldest first."""
    months = db.months()
    assets = db.assets()

    portfolios = []
    for position, month in enumerate(months):
        earlier = months[position - 1] if position else None
        portfolios.append(
            value_month(
                month=month,
                assets=assets,
                entries=db.entries(month),
                previous_entries=db.entries(earlier) if earlier else {},
                rates=await rates_for(month, db, cache),
                previous_rates=(
                    await rates_for(earlier, db, cache) if earlier else await cache.rates()
                ),
                currency=currency,
            )
        )

    return history(portfolios)


if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def serve_frontend(path: str):
        """Serve the built frontend, letting it handle its own routing."""
        candidate = FRONTEND_DIST / path
        if path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
