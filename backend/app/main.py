"""Point d'entrée FastAPI. Lancer : uvicorn app.main:app --reload"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import analysis, dashboards, filters, kpis, meta, upload, versions
from app.core.config import ALLOWED_ORIGINS, BASE_DIR
from app.core.errors import UserFacingError
from app.database.db import init_db
from app.services.dashboard_service import NotFound


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Tableaux de bord KPI", version="0.3.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["*"], allow_headers=["*"])

for r in (meta, upload, dashboards, analysis, kpis, filters, versions):
    app.include_router(r.router)


@app.exception_handler(NotFound)
async def _not_found(_: Request, exc: NotFound):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(UserFacingError)
async def _user_error(_: Request, exc: UserFacingError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(RequestValidationError)
async def _validation(_: Request, exc: RequestValidationError):
    details = []
    for e in exc.errors():
        loc = ".".join(str(p) for p in e["loc"] if p not in ("body", "query"))
        details.append(f"{loc} : {e['msg']}" if loc else e["msg"])
    return JSONResponse(status_code=422, content={"detail": "Requête invalide.", "erreurs": details})


@app.get("/api/sante")
def sante():
    return {"statut": "ok"}


# --- Interface web : si le frontend a été compilé (npm run build), FastAPI le sert aussi,
# ce qui permet de tout lancer avec une seule commande (http://127.0.0.1:8000).
FRONTEND_DIST = Path(os.getenv("KPI_FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist"))
if (FRONTEND_DIST / "index.html").exists():
    if (FRONTEND_DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def interface(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Ressource introuvable.")
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")     # routes React (/tableaux/3, /nouveau...)
