# Rute za fotografije: pretraga, dohvat, rezultat obrade, ručni unos metapodataka
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

import baza
from models import Fotografija, FotografijaObrada, MetapodaciUnos, Status

router = APIRouter(prefix="/fotografije", tags=["fotografije"])

STUPCI = """id, posao_id, naziv_datoteke, putanja_originala, putanja_slicice, status, pogreska,
            datum_od, datum_do, tocnost_datuma, mjesto, osobe, opis, fotoaparat, nedostaju_metapodaci"""

# fotografiji nedostaju metapodaci dok nema datuma ili mjesta (točka 5)
PONOVNO_IZRACUNAJ = "nedostaju_metapodaci = (datum_od IS NULL OR mjesto IS NULL)"


@router.get("", response_model=list[Fotografija])
async def pretrazi_fotografije(
    godina: Optional[int] = Query(None, ge=1826, le=2100, description="fotografije iz te godine (i približno datirane)"),
    mjesto: Optional[str] = Query(None, description="dio naziva mjesta"),
    tekst: Optional[str] = Query(None, description="traži u opisu, osobama, mjestu i nazivu datoteke"),
    posao_id: Optional[int] = None,
    nedostaju_metapodaci: Optional[bool] = None,
    status: Optional[Status] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Pretraga arhive (funkcionalnost 3). Svi uvjeti su neobavezni i kombiniraju se (AND)."""
    uvjeti, vrijednosti = [], []

    def dodaj(sql, vrijednost):
        vrijednosti.append(vrijednost)
        uvjeti.append(sql.replace("?", f"${len(vrijednosti)}"))   # svi ? dobiju isti broj

    if godina is not None:
        # približni datum je raspon od–do: fotografija odgovara ako se raspon preklapa s tom godinom
        dodaj("datum_od <= make_date(?, 12, 31)", godina)
        dodaj("datum_do >= make_date(?, 1, 1)", godina)
    # unaccent: pretraga ne razlikuje č/c, ć/c, š/s, ž/z, đ/d; ILIKE: ni velika i mala slova
    if mjesto:
        dodaj("unaccent(mjesto) ILIKE unaccent(?)", f"%{mjesto}%")
    if tekst:
        dodaj("(unaccent(opis) ILIKE unaccent(?) OR unaccent(osobe) ILIKE unaccent(?) "
              "OR unaccent(mjesto) ILIKE unaccent(?) OR unaccent(naziv_datoteke) ILIKE unaccent(?))", f"%{tekst}%")
    if posao_id is not None:
        dodaj("posao_id = ?", posao_id)
    if nedostaju_metapodaci is not None:
        dodaj("nedostaju_metapodaci = ?", nedostaju_metapodaci)
    if status is not None:
        dodaj("status = ?", status)

    where = ("WHERE " + " AND ".join(uvjeti)) if uvjeti else ""
    vrijednosti += [limit, offset]
    redovi = await baza.pool.fetch(
        f"SELECT {STUPCI} FROM fotografije {where} ORDER BY id "
        f"LIMIT ${len(vrijednosti) - 1} OFFSET ${len(vrijednosti)}",
        *vrijednosti,
    )
    return [Fotografija(**dict(r)) for r in redovi]


@router.get("/{foto_id}", response_model=Fotografija)
async def dohvati_fotografiju(foto_id: int):
    """Proces obrade ovime provjerava je li fotografija već obrađena."""
    red = await baza.pool.fetchrow(f"SELECT {STUPCI} FROM fotografije WHERE id = $1", foto_id)
    if red is None:
        raise HTTPException(status_code=404, detail=f"Fotografija s id-em {foto_id} ne postoji")
    return Fotografija(**dict(red))


@router.patch("/{foto_id}", response_model=Fotografija)
async def upisi_rezultat_obrade(foto_id: int, podaci: FotografijaObrada):
    """Proces obrade upisuje status i metapodatke. IDEMPOTENTNO: vrijednosti se POSTAVLJAJU
    (status = 'obradeno'), a ne zbrajaju (+1), pa isti zahtjev poslan dvaput daje isti rezultat."""
    promjene = podaci.model_dump(exclude_unset=True)
    postavi = ", ".join(f"{stupac} = ${i}" for i, stupac in enumerate(promjene, start=2))
    red = await baza.pool.fetchrow(
        f"UPDATE fotografije SET {postavi}, azurirano = now() WHERE id = $1 RETURNING {STUPCI}",
        foto_id, *promjene.values(),
    )
    if red is None:
        raise HTTPException(status_code=404, detail=f"Fotografija s id-em {foto_id} ne postoji")
    return Fotografija(**dict(red))


@router.patch("/{foto_id}/metapodaci", response_model=Fotografija)
async def unesi_metapodatke(foto_id: int, unos: MetapodaciUnos):
    """Ručni unos metapodataka koji nedostaju skeniranoj fotografiji (točka 5)."""
    promjene = unos.stupci()
    if not promjene:
        raise HTTPException(status_code=400, detail="Nije upisan nijedan metapodatak")
    postavi = ", ".join(f"{stupac} = ${i}" for i, stupac in enumerate(promjene, start=2))
    async with baza.pool.acquire() as conn:
        async with conn.transaction():
            red = await conn.fetchrow(
                f"UPDATE fotografije SET {postavi}, azurirano = now() WHERE id = $1 RETURNING id",
                foto_id, *promjene.values(),
            )
            if red is None:
                raise HTTPException(status_code=404, detail=f"Fotografija s id-em {foto_id} ne postoji")
            red = await conn.fetchrow(
                f"UPDATE fotografije SET {PONOVNO_IZRACUNAJ} WHERE id = $1 RETURNING {STUPCI}", foto_id
            )
    return Fotografija(**dict(red))
