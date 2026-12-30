# Rute za jednu fotografiju: dohvat i upis rezultata obrade
from fastapi import APIRouter, HTTPException

import baza
from models import Fotografija, FotografijaObrada

router = APIRouter(prefix="/fotografije", tags=["fotografije"])

STUPCI = """id, posao_id, naziv_datoteke, putanja_originala, putanja_slicice, status, pogreska,
            datum_od, datum_do, tocnost_datuma, mjesto, fotoaparat, nedostaju_metapodaci"""


@router.get("/{foto_id}", response_model=Fotografija)
async def dohvati_fotografiju(foto_id: int):
    """Proces obrade ovime provjerava je li fotografija već obrađena."""
    red = await baza.pool.fetchrow(f"SELECT {STUPCI} FROM fotografije WHERE id = $1", foto_id)
    if red is None:
        raise HTTPException(status_code=404, detail=f"Fotografija s id-em {foto_id} ne postoji")
    return Fotografija(**dict(red))


@router.patch("/{foto_id}", response_model=Fotografija)
async def upisi_rezultat_obrade(foto_id: int, podaci: FotografijaObrada):
    """Upisuje status i metapodatke. IDEMPOTENTNO: isti zahtjev poslan dvaput daje isti rezultat,
    jer se vrijednosti POSTAVLJAJU (status = 'obradeno'), a ne zbrajaju (+1)."""
    promjene = podaci.model_dump(exclude_unset=True)   # samo polja koja je proces poslao
    postavi = ", ".join(f"{stupac} = ${i}" for i, stupac in enumerate(promjene, start=2))
    red = await baza.pool.fetchrow(
        f"""UPDATE fotografije SET {postavi}, azurirano = now()
            WHERE id = $1 RETURNING {STUPCI}""",
        foto_id, *promjene.values(),
    )
    if red is None:
        raise HTTPException(status_code=404, detail=f"Fotografija s id-em {foto_id} ne postoji")
    return Fotografija(**dict(red))
