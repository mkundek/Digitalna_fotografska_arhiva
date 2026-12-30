# Usluga arhive – FastAPI aplikacija
import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

import baza
import outbox
from routers import fotografije, operater, poslovi


@asynccontextmanager
async def lifespan(app: FastAPI):
    await baza.spoji()                                       # 1. spoji se na bazu
    zadatak = asyncio.create_task(outbox.outbox_petlja())    # 2. pokreni outbox u pozadini
    yield                                                    # usluga radi i prima zahtjeve
    zadatak.cancel()                                         # pri gašenju: zaustavi outbox
    with suppress(asyncio.CancelledError):
        await zadatak
    await baza.zatvori()


app = FastAPI(title="Usluga arhive", lifespan=lifespan)
app.include_router(poslovi.router)
app.include_router(operater.router)
app.include_router(fotografije.router)


@app.get("/zdravlje")
async def zdravlje():
    return {"status": "ok", "usluga": "usluga-arhive"}
