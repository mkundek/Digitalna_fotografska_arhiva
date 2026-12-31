# Provjera korisnika (Dependency Injection, RS6): svaki zahtjev nosi token u zaglavlju
#     Authorization: Bearer <token>
# Tokeni su u .env (ARHIVIST_TOKEN, OPERATER_TOKEN) – nikad u kodu.
import os

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)   # u Swaggeru se pojavi gumb "Authorize"

TOKENI = {
    os.getenv("ARHIVIST_TOKEN"): "arhivist",
    os.getenv("OPERATER_TOKEN"): "operater",
}
TOKENI.pop(None, None)   # ako token nije postavljen u .env, ne smije vrijediti


def zahtijeva_ulogu(*dozvoljene):
    """Vraća ovisnost (dependency) koja propušta samo navedene uloge."""
    def provjeri(vjerodajnice: HTTPAuthorizationCredentials = Depends(bearer)):
        if vjerodajnice is None or vjerodajnice.credentials not in TOKENI:
            # 401 = ne znamo tko si (nema tokena ili je pogrešan)
            raise HTTPException(status_code=401, detail="Nedostaje ili je pogrešan token",
                                headers={"WWW-Authenticate": "Bearer"})
        uloga = TOKENI[vjerodajnice.credentials]
        if uloga not in dozvoljene:
            # 403 = znamo tko si, ali to ne smiješ
            raise HTTPException(status_code=403, detail=f"Uloga '{uloga}' nema pristup ovoj ruti")
        return uloga
    return provjeri


arhivist_ili_operater = zahtijeva_ulogu("arhivist", "operater")
samo_arhivist = zahtijeva_ulogu("arhivist")
samo_operater = zahtijeva_ulogu("operater")
