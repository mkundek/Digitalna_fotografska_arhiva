# Fotografije: pretraga, jedna fotografija, sličica i ručni unos metapodataka.
import os

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import FileResponse

import klijent
from auth import arhivist_ili_operater, samo_arhivist

router = APIRouter(tags=["fotografije"])

MAPA_SLIKA = os.getenv("MAPA_SLIKA", "/podaci")


@router.get("/fotografije")
async def pretraga(request: Request, uloga: str = Depends(arhivist_ili_operater)):
    """Query parametri (godina, mjesto, tekst, posao_id, nedostaju_metapodaci, status, limit, offset)
    prosljeđuju se Usluzi arhive takvi kakvi jesu."""
    return await klijent.proslijedi("GET", "/fotografije", params=request.query_params)


@router.get("/fotografije/{foto_id}")
async def jedna_fotografija(foto_id: int, uloga: str = Depends(arhivist_ili_operater)):
    return await klijent.proslijedi("GET", f"/fotografije/{foto_id}")


@router.patch("/fotografije/{foto_id}/metapodaci")
async def rucni_unos(foto_id: int,
                     unos: dict = Body(..., examples=[{"desetljece": 1960, "mjesto": "Pula, Arena", "osobe": "baka Ana"}]),
                     uloga: str = Depends(samo_arhivist)):
    return await klijent.proslijedi("PATCH", f"/fotografije/{foto_id}/metapodaci", json=unos)


@router.get("/slicice/{foto_id}", response_class=FileResponse)
async def slicica(foto_id: int):
    """Sličica za prikaz u sučelju (<img src="...">). Javna je, jer preglednik uz sliku ne šalje token."""
    putanja = os.path.join(MAPA_SLIKA, "slicice", f"{foto_id}.jpg")
    if not os.path.isfile(putanja):
        raise HTTPException(status_code=404, detail="Sličica još ne postoji")
    return FileResponse(putanja, media_type="image/jpeg")
