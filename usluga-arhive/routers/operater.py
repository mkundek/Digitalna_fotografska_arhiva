# Rute za operatera: stanje sustava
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
