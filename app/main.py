import logging
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from starlette.applications import Starlette
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates
from starlette.requests import Request
from starlette.responses import RedirectResponse
from starlette.middleware import Middleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.cors import CORSMiddleware

from app.config import get_config
from app.database import init_database, close_database
from app.services import slskd as slskd_module
from app.routers import search, downloads, admin, setup as setup_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


async def homepage(request: Request):
    config = get_config()
    if not config["app"].get("setup_complete"):
        return RedirectResponse("/setup")
    return templates.TemplateResponse("index.html", {"request": request, "config": config})


async def downloads_page(request: Request):
    config = get_config()
    if not config["app"].get("setup_complete"):
        return RedirectResponse("/setup")
    return templates.TemplateResponse("downloads.html", {"request": request, "config": config})


async def admin_page(request: Request):
    config = get_config()
    if not config["app"].get("setup_complete"):
        return RedirectResponse("/setup")
    return templates.TemplateResponse("admin.html", {"request": request, "config": config})


async def setup_page(request: Request):
    config = get_config()
    return templates.TemplateResponse("setup.html", {"request": request, "config": config})


async def periodic_sync():
    while True:
        await asyncio.sleep(30)
        try:
            config = get_config()
            if config["app"].get("setup_complete"):
                client = slskd_module.get_client()
                if client:
                    from app.services import download_tracker
                    await download_tracker.sync_with_slskd(client)
        except Exception as e:
            logger.error(f"Periodic sync error: {e}")


@asynccontextmanager
async def lifespan(app):
    # Startup
    config = get_config()
    slskd_module.reinit_client(config)
    if config["app"].get("setup_complete"):
        try:
            await init_database(config)
        except Exception as e:
            logger.warning(f"Database initialization failed (will retry): {e}")
    sync_task = asyncio.create_task(periodic_sync())
    yield
    # Shutdown
    sync_task.cancel()
    try:
        await sync_task
    except asyncio.CancelledError:
        pass
    await close_database()
    client = slskd_module.get_client()
    if client:
        await client.close()


all_routes = [
    Route("/", homepage),
    Route("/downloads", downloads_page),
    Route("/admin", admin_page),
    Route("/setup", setup_page),
    *search.routes,
    *downloads.routes,
    *admin.routes,
    *setup_router.routes,
]

config = get_config()

app = Starlette(
    debug=config["app"].get("debug", False),
    routes=all_routes + [
        Mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static"),
    ],
    middleware=[
        Middleware(SessionMiddleware, secret_key=config["app"]["secret_key"]),
        Middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]),
    ],
    lifespan=lifespan,
)
