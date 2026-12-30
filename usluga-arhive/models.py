# Pydantic modeli Usluge arhive (RS6: ulazni i izlazni modeli)
from datetime import date, datetime
from typing import Literal, Optional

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


# ---------- FOTOGRAFIJE ----------
Status = Literal["ceka", "obradeno", "neuspjelo"]
Tocnost = Literal["tocan", "mjesec", "godina", "desetljece", "nepoznat"]


class Fotografija(BaseModel):
    """Izlazni model: jedna fotografija sa svim podacima."""
    id: int
    posao_id: int
    naziv_datoteke: str
    putanja_originala: str
    putanja_slicice: Optional[str]
    status: Status
    pogreska: Optional[str]
    datum_od: Optional[date]
    datum_do: Optional[date]
    tocnost_datuma: Tocnost
    mjesto: Optional[str]
    fotoaparat: Optional[str]
    nedostaju_metapodaci: bool


class FotografijaObrada(BaseModel):
    """Ulazni model za PATCH: što proces obrade javlja nakon obrade (točka 1)."""
    status: Literal["obradeno", "neuspjelo"]
    putanja_slicice: Optional[str] = None
    pogreska: Optional[str] = None
    datum_od: Optional[date] = None
    datum_do: Optional[date] = None
    tocnost_datuma: Optional[Tocnost] = None
    fotoaparat: Optional[str] = None
    nedostaju_metapodaci: Optional[bool] = None
