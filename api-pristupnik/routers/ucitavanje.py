# Učitavanje paketa fotografija: spremi datoteke u Docker volumen, pa stvori posao u Usluzi arhive.
import asyncio
import os
import shutil
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

import klijent
from auth import samo_arhivist

router = APIRouter(tags=["učitavanje"])

MAPA_SLIKA = os.getenv("MAPA_SLIKA", "/podaci")
DOZVOLJENE = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}


def spremi_datoteku(datoteka: UploadFile, putanja: str):
    with open(putanja, "wb") as izlaz:
        shutil.copyfileobj(datoteka.file, izlaz)   # kopira u dijelovima – i velike skenove


@router.post("/poslovi", status_code=201)
async def ucitaj_paket(
    naziv: str = Form(..., min_length=1, max_length=200),
    datoteke: list[UploadFile] = File(..., description="skenirane fotografije"),
    uloga: str = Depends(samo_arhivist),
):
    """Arhivist učitava paket. Svaki paket dobiva svoju podmapu, pa se datoteke istog imena
    iz različitih paketa ne prepisuju."""
    for d in datoteke:
        if os.path.splitext(d.filename or "")[1].lower() not in DOZVOLJENE:
            raise HTTPException(status_code=400, detail=f"Nedozvoljena vrsta datoteke: {d.filename}")

    paket = uuid.uuid4().hex[:8]
    mapa = os.path.join(MAPA_SLIKA, "originali", paket)
    os.makedirs(mapa, exist_ok=True)
    nazivi = []
    for d in datoteke:
        ime = os.path.basename(d.filename)               # bez putanja poput ../../
        await asyncio.to_thread(spremi_datoteku, d, os.path.join(mapa, ime))
        nazivi.append(f"{paket}/{ime}")

    try:
        odgovor = await klijent.proslijedi("POST", "/poslovi", json={"naziv": naziv, "datoteke": nazivi})
    except HTTPException:                                # Usluga arhive ne radi (503/504)
        shutil.rmtree(mapa, ignore_errors=True)          # posao nije stvoren – ne ostavljamo smeće
        raise
    if odgovor.status_code != 201:
        shutil.rmtree(mapa, ignore_errors=True)
    return odgovor
