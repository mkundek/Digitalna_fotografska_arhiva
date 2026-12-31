# Rute za poslove: stvaranje posla, popis poslova, napredak posla
import os

from fastapi import APIRouter, HTTPException

import baza
from models import Napredak, Posao, PosaoCreate, SkupniRezultat, SkupniUnos

router = APIRouter(prefix="/poslovi", tags=["poslovi"])

MAPA_SLIKA = os.getenv("MAPA_SLIKA", "/podaci")


@router.post("", response_model=Posao, status_code=201)
async def stvori_posao(posao: PosaoCreate):
    """Stvara posao, fotografije i zadatke u JEDNOJ transakciji (outbox – točka 2)."""
    async with baza.pool.acquire() as conn:
        async with conn.transaction():  # sve ili ništa
            red = await conn.fetchrow(
                "INSERT INTO poslovi (naziv) VALUES ($1) RETURNING id, naziv, stvoren",
                posao.naziv,
            )
            for naziv_datoteke in posao.datoteke:
                foto_id = await conn.fetchval(
                    """INSERT INTO fotografije (posao_id, naziv_datoteke, putanja_originala)
                       VALUES ($1, $2, $3) RETURNING id""",
                    red["id"], naziv_datoteke, f"{MAPA_SLIKA}/originali/{naziv_datoteke}",
                )
                await conn.execute(
                    "INSERT INTO neobjavljeni_zadaci (foto_id) VALUES ($1)", foto_id
                )
    return Posao(**dict(red), broj_fotografija=len(posao.datoteke))


@router.get("", response_model=list[Posao])
async def popis_poslova():
    redovi = await baza.pool.fetch(
        """SELECT p.id, p.naziv, p.stvoren, count(f.id) AS broj_fotografija
           FROM poslovi p LEFT JOIN fotografije f ON f.posao_id = p.id
           GROUP BY p.id ORDER BY p.id"""
    )
    return [Posao(**dict(r)) for r in redovi]


@router.get("/{posao_id}/napredak", response_model=Napredak)
async def napredak_posla(posao_id: int):
    """Napredak se PREBROJAVA iz baze, ne zbraja (+1) – nema dvostrukog brojanja (točka 1)."""
    red = await baza.pool.fetchrow(
        """SELECT count(*)                                      AS ukupno,
                  count(*) FILTER (WHERE status = 'obradeno')  AS obradeno,
                  count(*) FILTER (WHERE status = 'neuspjelo') AS neuspjelo,
                  count(*) FILTER (WHERE status = 'ceka')      AS ceka
           FROM fotografije WHERE posao_id = $1""",
        posao_id,
    )
    if red["ukupno"] == 0:
        raise HTTPException(status_code=404, detail=f"Posao s id-em {posao_id} ne postoji")
    postotak = round(100 * red["obradeno"] / red["ukupno"], 1)
    return Napredak(posao_id=posao_id, postotak=postotak, **dict(red))


@router.patch("/{posao_id}/metapodaci", response_model=SkupniRezultat)
async def skupni_unos_metapodataka(posao_id: int, unos: SkupniUnos):
    """Skupni unos za cijeli paket (točka 5), npr. isto mjesto ili desetljeće za sve fotografije.
    Ako je samo_prazna = true, upisuje se samo tamo gdje vrijednost još nedostaje."""
    promjene = unos.stupci()
    if not promjene:
        raise HTTPException(status_code=400, detail="Nije upisan nijedan metapodatak")
    dijelovi = []
    for i, stupac in enumerate(promjene, start=2):
        if not unos.samo_prazna:
            dijelovi.append(f"{stupac} = ${i}")
        elif stupac in ("datum_od", "datum_do", "tocnost_datuma"):
            # datum se upisuje samo fotografijama koje ga još nemaju (sva tri polja zajedno)
            dijelovi.append(f"{stupac} = CASE WHEN datum_od IS NULL THEN ${i} ELSE {stupac} END")
        else:
            dijelovi.append(f"{stupac} = COALESCE({stupac}, ${i})")
    async with baza.pool.acquire() as conn:
        async with conn.transaction():
            rezultat = await conn.execute(
                f"UPDATE fotografije SET {', '.join(dijelovi)}, azurirano = now() WHERE posao_id = $1",
                posao_id, *promjene.values(),
            )
            broj = int(rezultat.split()[-1])   # npr. "UPDATE 20" -> 20
            if broj == 0:
                raise HTTPException(status_code=404, detail=f"Posao s id-em {posao_id} ne postoji")
            await conn.execute(
                "UPDATE fotografije SET nedostaju_metapodaci = (datum_od IS NULL OR mjesto IS NULL) "
                "WHERE posao_id = $1", posao_id,
            )
    return SkupniRezultat(posao_id=posao_id, azurirano_fotografija=broj)
