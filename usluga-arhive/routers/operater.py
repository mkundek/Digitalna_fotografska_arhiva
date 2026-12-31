# Rute za operatera: stanje sustava
from typing import Optional

from fastapi import APIRouter

import baza

router = APIRouter(prefix="/operater", tags=["operater"])


@router.get("/stanje")
async def stanje_sustava():
    """Koliko zadataka čeka na objavu (outbox) i koliko je fotografija u kojem statusu."""
    neobjavljeno = await baza.pool.fetchval(
        "SELECT count(*) FROM neobjavljeni_zadaci WHERE objavljen = FALSE"
    )
    statusi = await baza.pool.fetch(
        "SELECT status, count(*) AS broj FROM fotografije GROUP BY status"
    )
    return {
        "neobjavljeni_zadaci": neobjavljeno,
        "fotografije_po_statusu": {r["status"]: r["broj"] for r in statusi},
    }


@router.post("/ponovno-pokreni")
async def ponovno_pokreni_neuspjele(posao_id: Optional[int] = None):
    """Neuspjele fotografije vraća u status 'ceka' i ponovno ih šalje na obradu (funkcionalnost 6).
    Zadaci idu kroz outbox, u istoj transakciji kao promjena statusa – isto kao pri učitavanju."""
    async with baza.pool.acquire() as conn:
        async with conn.transaction():
            redovi = await conn.fetch(
                """UPDATE fotografije SET status = 'ceka', pogreska = NULL, azurirano = now()
                   WHERE status = 'neuspjelo' AND ($1::int IS NULL OR posao_id = $1)
                   RETURNING id""",
                posao_id,
            )
            for r in redovi:
                await conn.execute("INSERT INTO neobjavljeni_zadaci (foto_id) VALUES ($1)", r["id"])
    return {"ponovno_pokrenuto": len(redovi)}
