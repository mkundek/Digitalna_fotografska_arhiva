# Pydantic modeli Usluge arhive (RS6: ulazni i izlazni modeli)
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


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
    osobe: Optional[str]
    opis: Optional[str]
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


# ---------- RUČNI I SKUPNI UNOS METAPODATAKA (točka 5) ----------


class MetapodaciUnos(BaseModel):
    """Što arhivist unosi za skeniranu fotografiju. Datum može biti točan ili približan:
    'datum' (točan dan)  ILI  'godina'  ILI  'desetljece' (npr. 1960 = 1960-e)."""
    datum: Optional[date] = None
    godina: Optional[int] = Field(None, ge=1826, le=2100)       # prva fotografija: 1826.
    desetljece: Optional[int] = Field(None, ge=1820, le=2100)
    mjesto: Optional[str] = Field(None, max_length=200)
    osobe: Optional[str] = Field(None, max_length=500)
    opis: Optional[str] = Field(None, max_length=2000)

    @model_validator(mode="after")
    def provjeri_datum(self):
        zadano = [p for p in (self.datum, self.godina, self.desetljece) if p is not None]
        if len(zadano) > 1:
            raise ValueError("Upiši samo jedno od: datum, godina, desetljece")
        if self.desetljece is not None and self.desetljece % 10 != 0:
            raise ValueError("Desetljeće mora završavati nulom, npr. 1960")
        return self

    def raspon_datuma(self):
        """Pretvara unos u (datum_od, datum_do, tocnost) ili None ako datum nije upisan."""
        if self.datum:
            return self.datum, self.datum, "tocan"
        if self.godina:
            return date(self.godina, 1, 1), date(self.godina, 12, 31), "godina"
        if self.desetljece:
            return date(self.desetljece, 1, 1), date(self.desetljece + 9, 12, 31), "desetljece"
        return None

    def stupci(self):
        """Polja za upis u bazu (samo ona koja je arhivist poslao)."""
        promjene = {k: v for k, v in self.model_dump(exclude_unset=True).items()
                    if k in ("mjesto", "osobe", "opis")}
        raspon = self.raspon_datuma()
        if raspon:
            promjene["datum_od"], promjene["datum_do"], promjene["tocnost_datuma"] = raspon
        return promjene


class SkupniUnos(MetapodaciUnos):
    """Skupni unos za cijeli paket. samo_prazna=True: ne prepisuje već upisane vrijednosti."""
    samo_prazna: bool = True


class SkupniRezultat(BaseModel):
    posao_id: int
    azurirano_fotografija: int
