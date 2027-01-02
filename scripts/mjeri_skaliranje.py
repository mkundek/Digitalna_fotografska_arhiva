# Mjerenje skaliranja (točka 3): ista obrada s 1, 2, 4 i 8 procesa obrade.
#
# Pokretanje (u mapi projekta, sustav mora biti pokrenut):
#     python scripts/mjeri_skaliranje.py 1000 3
#         1000 = broj slika u poslu (sken_001.jpg ... sken_1000.jpg moraju postojati)
#         3    = koliko puta se svako mjerenje ponavlja
#     python scripts/mjeri_skaliranje.py 200 1 proba
#         proba = samo ispiše rezultate, NE prepisuje docs/mjerenja.md (za pokazivanje uživo)
#
# Skripta za svaki broj procesa:
#   1. pokrene točno N procesa obrade (docker compose --scale)
#   2. pošalje posao i zapamti vrijeme početka
#   3. svakih pola sekunde pita za napredak, dok sve fotografije nisu gotove
#   4. zapiše trajanje
# Na kraju upiše rezultate u docs/mjerenja.md i docs/mjerenja.csv.
# Koristi samo standardnu Python biblioteku – ništa ne treba instalirati.
import json
import os
import statistics
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

USLUGA_ARHIVE = "http://localhost:8001"
BROJEVI_PROCESA = [1, 2, 4, 8]
MAPA_PROJEKTA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def zahtjev(metoda, putanja, tijelo=None):
    """Mali HTTP klijent (urllib) – šalje JSON i vraća JSON."""
    podaci = json.dumps(tijelo).encode() if tijelo is not None else None
    req = urllib.request.Request(USLUGA_ARHIVE + putanja, data=podaci, method=metoda,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as odgovor:
        return json.loads(odgovor.read())


def postavi_broj_procesa(n):
    """Pokrene točno n procesa obrade i pričeka da se spoje na RabbitMQ."""
    print(f"  pokrećem {n} proces(a) obrade...")
    subprocess.run(["docker", "compose", "up", "-d", "--scale", f"proces-obrade={n}", "proces-obrade"],
                   cwd=MAPA_PROJEKTA, check=True, capture_output=True)
    time.sleep(8)


def jedno_mjerenje(broj_slika, oznaka):
    """Pošalje posao i mjeri vrijeme dok sve fotografije nisu obrađene (ili neuspjele)."""
    datoteke = [f"sken_{i:03d}.jpg" for i in range(1, broj_slika + 1)]
    pocetak = time.perf_counter()
    posao = zahtjev("POST", "/poslovi", {"naziv": f"Mjerenje {oznaka}", "datoteke": datoteke})
    while True:
        napredak = zahtjev("GET", f"/poslovi/{posao['id']}/napredak")
        gotovo = napredak["obradeno"] + napredak["neuspjelo"]
        if gotovo == napredak["ukupno"]:
            trajanje = time.perf_counter() - pocetak
            break
        time.sleep(0.5)
    if napredak["neuspjelo"]:
        print(f"  UPOZORENJE: {napredak['neuspjelo']} fotografija nije uspjelo – postoje li sve slike?")
    return trajanje


def zapisi_rezultate(rezultati, broj_slika, ponavljanja):
    mapa_docs = os.path.join(MAPA_PROJEKTA, "docs")
    os.makedirs(mapa_docs, exist_ok=True)
    t1 = statistics.mean(rezultati[1])

    with open(os.path.join(mapa_docs, "mjerenja.csv"), "w", encoding="utf-8") as f:
        f.write("procesi;ponavljanje;trajanje_s\n")
        for n, vremena in rezultati.items():
            for i, t in enumerate(vremena, start=1):
                f.write(f"{n};{i};{t:.2f}\n")

    redovi = []
    for n, vremena in rezultati.items():
        prosjek = statistics.mean(vremena)
        redovi.append(f"| {n} | {prosjek:.1f} s | {min(vremena):.1f} – {max(vremena):.1f} s "
                      f"| {t1 / prosjek:.2f}× | {broj_slika / prosjek:.1f} |")
    sadrzaj = f"""# Mjerenja (točka 3)

Ista obrada ({broj_slika} fotografija) s različitim brojem procesa obrade.
Svako mjerenje ponovljeno {ponavljanja} puta; u tablici je prosjek.

- datum mjerenja: {datetime.now():%d.%m.%Y. %H:%M}
- logičkih procesora na računalu: {os.cpu_count()}

| Procesi | Prosječno vrijeme | Raspon | Ubrzanje | Fotografija u sekundi |
|---|---|---|---|---|
""" + "\n".join(redovi) + """

Ubrzanje = vrijeme s 1 procesom / vrijeme s N procesa.
Sirovi podaci: `mjerenja.csv`.
"""
    with open(os.path.join(mapa_docs, "mjerenja.md"), "w", encoding="utf-8") as f:
        f.write(sadrzaj)
    print("\n" + sadrzaj)
    print("Rezultati su spremljeni u docs/mjerenja.md i docs/mjerenja.csv")


def main():
    broj_slika = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    ponavljanja = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    proba = len(sys.argv) > 3 and sys.argv[3] == "proba"
    try:
        zahtjev("GET", "/zdravlje")
    except OSError:
        print("Usluga arhive ne odgovara na http://localhost:8001 – je li sustav pokrenut?")
        sys.exit(1)

    print(f"Mjerim obradu {broj_slika} fotografija, {ponavljanja} ponavljanja po broju procesa.\n")
    rezultati = {}
    for n in BROJEVI_PROCESA:
        print(f"== {n} proces(a) obrade ==")
        postavi_broj_procesa(n)
        rezultati[n] = []
        for i in range(1, ponavljanja + 1):
            t = jedno_mjerenje(broj_slika, f"{n} proc. #{i}")
            rezultati[n].append(t)
            print(f"  ponavljanje {i}: {t:.1f} s")
    if proba:
        t1 = statistics.mean(rezultati[1])
        print("\nPROBA (rezultati nisu spremljeni):")
        for n, vremena in rezultati.items():
            print(f"  {n} proc.: {statistics.mean(vremena):.1f} s, ubrzanje {t1 / statistics.mean(vremena):.2f}×")
    else:
        zapisi_rezultate(rezultati, broj_slika, ponavljanja)
    postavi_broj_procesa(2)  # vrati na uobičajena 2 procesa


if __name__ == "__main__":
    main()
