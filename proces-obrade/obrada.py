# Obrada jedne fotografije (Pillow): sličica + metapodaci iz EXIF-a.
# Ovo je "teški" posao za procesor – zato ga dijelimo na više procesa.
import os
from datetime import datetime

from PIL import Image, ImageOps

MAPA_SLIKA = os.getenv("MAPA_SLIKA", "/podaci")
VELICINA_SLICICE = int(os.getenv("VELICINA_SLICICE", "300"))

# brojevi EXIF oznaka
EXIF_IFD = 0x8769            # podmapa s podacima o snimanju
DATUM_SNIMANJA = 36867       # DateTimeOriginal, npr. "1968:07:14 10:30:00"
PROIZVODJAC, MODEL = 271, 272
GPS_IFD = 0x8825


def procitaj_metapodatke(slika):
    """Vraća datum snimanja, fotoaparat i ima li GPS. Skenovi obično nemaju ništa od toga."""
    exif = slika.getexif()
    datum = None
    tekst = exif.get_ifd(EXIF_IFD).get(DATUM_SNIMANJA)
    if tekst:
        try:
            datum = datetime.strptime(str(tekst).strip(), "%Y:%m:%d %H:%M:%S").date()
        except ValueError:
            datum = None
    fotoaparat = " ".join(str(exif[t]).strip() for t in (PROIZVODJAC, MODEL) if exif.get(t)) or None
    ima_gps = bool(exif.get_ifd(GPS_IFD))
    return datum, fotoaparat, ima_gps


def obradi(foto_id, putanja_originala):
    """Napravi sličicu {foto_id}.jpg i pročita metapodatke. Vraća podatke za PATCH."""
    with Image.open(putanja_originala) as slika:
        datum, fotoaparat, ima_gps = procitaj_metapodatke(slika)
        slika = ImageOps.exif_transpose(slika)          # ispravi okrenute fotografije
        slika.thumbnail((VELICINA_SLICICE, VELICINA_SLICICE))
        mapa_slicica = os.path.join(MAPA_SLIKA, "slicice")
        os.makedirs(mapa_slicica, exist_ok=True)
        # uvijek isto ime -> ponovna obrada samo prepiše istu datoteku (nema duplikata)
        putanja_slicice = os.path.join(mapa_slicica, f"{foto_id}.jpg")
        slika.convert("RGB").save(putanja_slicice, "JPEG", quality=85)

    rezultat = {
        "status": "obradeno",
        "putanja_slicice": putanja_slicice,
        "fotoaparat": fotoaparat,
        # točka 5: skenirana fotografija bez datuma ili mjesta -> arhivist ih unosi ručno
        "nedostaju_metapodaci": datum is None or not ima_gps,
    }
    if datum:
        rezultat.update(datum_od=datum.isoformat(), datum_do=datum.isoformat(), tocnost_datuma="tocan")
    return rezultat
