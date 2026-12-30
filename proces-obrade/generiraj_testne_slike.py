# Izrađuje testne "skenove" u Docker volumenu (/podaci/originali).
# Pokretanje:  docker compose run --rm proces-obrade python generiraj_testne_slike.py 20
# Svaka treća slika dobiva EXIF datum snimanja; ostale glume skenove bez metapodataka (točka 5).
import json
import os
import random
import sys

from PIL import Image, ImageDraw

broj = int(sys.argv[1]) if len(sys.argv) > 1 else 20
mapa = os.path.join(os.getenv("MAPA_SLIKA", "/podaci"), "originali")
os.makedirs(mapa, exist_ok=True)

nazivi = []
for i in range(1, broj + 1):
    naziv = f"sken_{i:03d}.jpg"
    slika = Image.new("RGB", (2400, 1800), (random.randint(90, 200),) * 3)
    crtanje = ImageDraw.Draw(slika)
    for _ in range(40):
        x, y = random.randint(0, 2300), random.randint(0, 1700)
        crtanje.ellipse((x, y, x + 120, y + 120), fill=(random.randint(0, 255),) * 3)
    exif = Image.Exif()
    if i % 3 == 0:
        exif.get_ifd(0x8769)[36867] = f"19{60 + i % 30}:07:14 10:30:00"
        exif[271], exif[272] = "Zenit", "E"
    slika.save(os.path.join(mapa, naziv), "JPEG", quality=90, exif=exif)
    nazivi.append(naziv)

print(f"Izrađeno {broj} slika u {mapa}\n")
print("Zalijepi ovo u Swagger -> POST /poslovi:\n")
print(json.dumps({"naziv": f"Testni paket ({broj} slika)", "datoteke": nazivi}, ensure_ascii=False, indent=2))
