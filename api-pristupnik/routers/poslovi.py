# Poslovi: popis, napredak i skupni unos metapodataka – prosljeđuje se Usluzi arhive.
from fastapi import APIRouter, Body, Depends

import klijent
from auth import arhivist_ili_operater, samo_arhivist

router = APIRouter(prefix="/poslovi", tags=["poslovi"])


@router.get("")
async def popis_poslova(uloga: str = Depends(arhivist_ili_operater)):
    return await klijent.proslijedi("GET", "/poslovi")


@router.get("/{posao_id}/napredak")
async def napredak(posao_id: int, uloga: str = Depends(arhivist_ili_operater)):
    return await klijent.proslijedi("GET", f"/poslovi/{posao_id}/napredak")


@router.patch("/{posao_id}/metapodaci")
async def skupni_unos(posao_id: int, unos: dict = Body(..., examples=[{"mjesto": "Pula", "godina": 1965, "samo_prazna": True}]),
                      uloga: str = Depends(samo_arhivist)):
    return await klijent.proslijedi("PATCH", f"/poslovi/{posao_id}/metapodaci", json=unos)
