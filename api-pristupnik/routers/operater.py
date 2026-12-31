# Operater: stanje sustava (samo uloga operater).
from fastapi import APIRouter, Depends, Request

import klijent
from auth import samo_operater

router = APIRouter(prefix="/operater", tags=["operater"])


@router.get("/stanje")
async def stanje(uloga: str = Depends(samo_operater)):
    return await klijent.proslijedi("GET", "/operater/stanje")


@router.post("/ponovno-pokreni")
async def ponovno_pokreni(request: Request, uloga: str = Depends(samo_operater)):
    """Ponovno pokreće neuspjele fotografije (po želji samo jednog posla: ?posao_id=…)."""
    return await klijent.proslijedi("POST", "/operater/ponovno-pokreni", params=request.query_params)
