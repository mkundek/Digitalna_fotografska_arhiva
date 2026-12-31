# Operater: stanje sustava (samo uloga operater).
from fastapi import APIRouter, Depends

import klijent
from auth import samo_operater

router = APIRouter(prefix="/operater", tags=["operater"])


@router.get("/stanje")
async def stanje(uloga: str = Depends(samo_operater)):
    return await klijent.proslijedi("GET", "/operater/stanje")
