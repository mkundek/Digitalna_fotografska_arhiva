# Usluga arhive – FastAPI aplikacija
from contextlib import asynccontextmanager

from fastapi import FastAPI

import baza
from routers import poslovi


@asynccontextmanager
async def lifespan(app: FastAPI):
    await baza.spoji()   # prije prvog zahtjeva: spoji se na bazu
    yield                # ovdje usluga radi i prima zahtjeve
    await baza.zatvori() # pri gašenju: zatvori veze


app = FastAPI(title="Usluga arhive", lifespan=lifespan)
app.include_router(poslovi.router)


@app.get("/zdravlje")
async def zdravlje():
    return {"status": "ok", "usluga": "usluga-arhive"}
