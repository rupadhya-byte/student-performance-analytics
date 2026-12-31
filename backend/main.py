from contextlib import asynccontextmanager
from pathlib import Path
import sqlite3

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .database import connection, initialize
from . import faculty, security
from .routes import dataset_router
from .uploads import upload_router
from .analytics_routes import analytics_router
from .screening import screening_router
from .interventions import intervention_router
from .heatmaps import heatmap_router
from .insights import insight_router

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "tracker.sqlite3"


def auth_path():
    return DATABASE.with_name("faculty.sqlite3")


@asynccontextmanager
async def lifespan(app):
    faculty.initialize(auth_path())
    initialize(DATABASE)
    yield


app = FastAPI(title="Student Tracker", lifespan=lifespan, docs_url=None, redoc_url=None)
security.install(app, ROOT, auth_path)
app.include_router(dataset_router(lambda: DATABASE))
app.include_router(upload_router(lambda: DATABASE))
app.include_router(analytics_router(lambda: DATABASE))
app.include_router(screening_router(lambda: DATABASE))
app.include_router(intervention_router(lambda: DATABASE))
app.include_router(heatmap_router(lambda: DATABASE))
app.include_router(insight_router(lambda: DATABASE))


@app.exception_handler(sqlite3.IntegrityError)
async def data_conflict(request, error):
    return JSONResponse(status_code=409, content={"detail": "Database constraint failed. No changes saved."})


@app.exception_handler(sqlite3.OperationalError)
async def database_unavailable(request, error):
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


app.mount("/static", StaticFiles(directory=ROOT / "frontend"), name="static")


@app.get("/")
def home():
    return FileResponse(ROOT / "frontend/index.html")


@app.get("/chart.js")
def chart_library():
    return FileResponse(ROOT / "node_modules/chart.js/dist/chart.umd.js")


@app.get("/api/health")
def health():
    try:
        with connection(DATABASE, readonly=True) as db:
            row = db.execute("SELECT value FROM app_metadata WHERE key='application'").fetchone()
    except sqlite3.Error:
        row = None
    if row != ("Student Tracker",):
        raise HTTPException(503, "Database unavailable")
    return {"status": "ok", "database": "connected"}
