# Prosljeđivanje zahtjeva Usluzi arhive (httpx) uz jasne pogreške kad ona ne odgovara.
import os

import httpx
from fastapi import HTTPException
from fastapi.responses import JSONResponse

USLUGA_ARHIVE_URL = os.getenv("USLUGA_ARHIVE_URL", "http://usluga-arhive:8000")
http = None   # httpx.AsyncClient – stvara se pri pokretanju (lifespan u main.py)


async def proslijedi(metoda, putanja, **kwargs):
    """Pošalje zahtjev Usluzi arhive i vrati njezin odgovor (isti status i isti JSON)."""
    try:
        odgovor = await http.request(metoda, f"{USLUGA_ARHIVE_URL}{putanja}", **kwargs)
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Usluga arhive nije odgovorila na vrijeme")
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Usluga arhive trenutno nije dostupna")
    try:
        sadrzaj = odgovor.json()
    except ValueError:                       # npr. "Internal Server Error" kao običan tekst
        sadrzaj = {"detail": odgovor.text}
    return JSONResponse(status_code=odgovor.status_code, content=sadrzaj)
