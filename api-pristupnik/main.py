# API-pristupnik – jedina ulazna točka za web-sučelje.
# Interne rute Usluge arhive (npr. PATCH /fotografije/{id} koji koristi proces obrade) ovdje se NE izlažu.
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

import klijent
from auth import arhivist_ili_operater
from routers import fotografije, operater, poslovi, ucitavanje


@asynccontextmanager
async def lifespan(app: FastAPI):
    klijent.http = httpx.AsyncClient(timeout=httpx.Timeout(10, read=60))
    yield
    await klijent.http.aclose()


app = FastAPI(title="API-pristupnik – Digitalna fotografska arhiva", lifespan=lifespan)
# sučelje (Vue.js) radi na drugom portu (8080), pa mu preglednik mora dopustiti pozive prema 8000
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8080", "http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(ucitavanje.router)
app.include_router(poslovi.router)
app.include_router(fotografije.router)
app.include_router(operater.router)


@app.get("/zdravlje")
async def zdravlje():
    return {"status": "ok", "usluga": "api-pristupnik"}


@app.get("/ja")
async def tko_sam_ja(uloga: str = Depends(arhivist_ili_operater)):
    """Sučelje nakon prijave pita koju ulogu ima token (arhivist ili operater)."""
    return {"uloga": uloga}
