# Pydantic modeli Usluge arhive (RS6: ulazni i izlazni modeli)
from datetime import datetime

from pydantic import BaseModel, Field


class PosaoCreate(BaseModel):
    """Ulazni model: što API-pristupnik šalje kad arhivist učita paket."""
    naziv: str = Field(min_length=1, max_length=200, description="naziv paketa fotografija")
    datoteke: list[str] = Field(min_length=1, description="nazivi datoteka spremljenih u Docker volumen")


class Posao(BaseModel):
    """Izlazni model: posao kakav vraćamo korisniku."""
    id: int
    naziv: str
    stvoren: datetime
    broj_fotografija: int


class Napredak(BaseModel):
    """Napredak posla – računa se prebrojavanjem iz baze (točka 1)."""
    posao_id: int
    ukupno: int
    obradeno: int
    neuspjelo: int
    ceka: int
    postotak: float
