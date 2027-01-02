# Digitalna fotografska arhiva: raspodijeljena obrada i migracija fotografija

Projekt iz kolegija **Raspodijeljeni sustavi** izv. prof. dr. sc. Nikola Tanković (Fakultet informatike u Puli).
Autorica: **Marija Kundek** (0297001284) – projekt izrađujem samostalno.

Arhivisti učitavaju velike pakete skeniranih fotografija. Sustav za svaku fotografiju **paralelno, u više procesa**
izrađuje sličicu, čita metapodatke iz EXIF-a i sprema je u pretraživu arhivu. Metapodatke koji skeniranim
fotografijama nedostaju arhivist unosi ručno ili skupno za cijeli paket. Operater prati stanje obrade i ponovno
pokreće neuspjele fotografije.

- Opis projekta (PDF): [`docs/Opis_projekta_Digitalna_fotografska_arhiva_Marija_Kundek.pdf`](docs/Opis_projekta_Digitalna_fotografska_arhiva_Marija_Kundek.pdf)
- Demonstracije (zahtjevi profesora): [`docs/demonstracije.md`](docs/demonstracije.md)
- Rezultati mjerenja: [`docs/mjerenja.md`](docs/mjerenja.md)

---

## Arhitektura

```mermaid
flowchart LR
    S["Web-sučelje<br/>Vue.js :8080"] -->|REST + token| G["API-pristupnik<br/>FastAPI :8000"]
    G -->|REST| A["Usluga arhive<br/>FastAPI + outbox"]
    A -->|SQL| DB[("PostgreSQL")]
    G -->|sprema originale| V[("Docker volumen<br/>slike")]
    A -. objava zadataka .-> R[["RabbitMQ<br/>red zadaci_obrade"]]
    R -. poruka .-> W["Procesi obrade ×N<br/>Python + Pillow"]
    W -->|čita original, sprema sličicu| V
    W -->|PATCH status| A
    W -. ack .-> R
```

Puna strelica = sinkroni poziv (REST/HTTP). Isprekidana = asinkrona poruka kroz RabbitMQ.
Sve komponente rade u Docker kontejnerima **na jednom računalu** (Docker Compose) – vidi [Ograničenja](#ograničenja-točka-4).

| Komponenta | Mapa | Odgovornost | Tehnologija |
|---|---|---|---|
| Web-sučelje | `sucelje/` | arhivist (učitavanje, napredak, pretraga, metapodaci) i operater (stanje, neuspjele) | Vue.js 3, nginx |
| API-pristupnik | `api-pristupnik/` | jedina ulazna točka; provjera tokena i uloge; sprema originale; prosljeđuje zahtjeve | FastAPI, httpx |
| Usluga arhive | `usluga-arhive/` | poslovi, fotografije, metapodaci, pretraga; **outbox** (objava zadataka u RabbitMQ) | FastAPI, asyncpg, aio-pika |
| Baza | `db/init.sql` | tablice `poslovi`, `fotografije`, `neobjavljeni_zadaci` | PostgreSQL 16 |
| Red poruka | – | jedna poruka = jedna fotografija | RabbitMQ |
| Procesi obrade (×N) | `proces-obrade/` | sličica, EXIF, javljanje statusa, potvrda poruke | Python, Pillow, aio-pika |
| Pohrana datoteka | – | originali i sličice, zajednički svim procesima | Docker volumen |

### Put jedne fotografije

1. Arhivist učita paket u sučelju → API-pristupnik spremi datoteke u Docker volumen.
2. Usluga arhive u **jednoj transakciji** upiše posao, fotografije i zadatke u tablicu `neobjavljeni_zadaci`.
3. Pozadinska korutina (**outbox**) objavljuje zadatke u RabbitMQ; ako RabbitMQ ne radi, pokušava ponovno (backoff).
4. Slobodni proces obrade preuzme poruku (`prefetch_count = 1`) i **provjeri** je li fotografija već obrađena.
5. Izradi sličicu `{foto_id}.jpg` i pročita EXIF (datum, fotoaparat).
6. Upiše status i metapodatke: `PATCH /fotografije/{foto_id}` (**idempotentno**).
7. Tek tada **potvrdi poruku** (ack).
8. Napredak posla = **broj fotografija sa statusom „obrađeno” u bazi** (prebrojavanje, ne +1).

---

## Pokretanje

**Preduvjeti:** Docker Desktop (na Windowsima uz WSL 2), pokrenut – *Engine running*.

1. Kopiraj `.env.example` u `.env` i upiši svoje lozinke i tokene (samo slova i brojke).
   Datoteka `.env` **ne ide na GitHub** (navedena je u `.gitignore`).

2. Pokreni cijeli sustav s dva procesa obrade:

   ```
   docker compose up -d --build --scale proces-obrade=2
   ```

3. Otvori sučelje: <http://localhost:8080> i prijavi se tokenom `ARHIVIST_TOKEN` ili `OPERATER_TOKEN` iz `.env`.

4. Gašenje: `docker compose down` (podaci ostaju) · `docker compose down -v` (briše bazu i slike).

### Adrese

| Adresa | Što je |
|---|---|
| <http://localhost:8080> | web-sučelje |
| <http://localhost:8000/docs> | Swagger API-pristupnika (gumb **Authorize** → token) |
| <http://localhost:8001/docs> | Swagger Usluge arhive – **samo za razvoj i demonstracije** |
| <http://localhost:15672> | RabbitMQ sučelje (korisnik i lozinka iz `.env`) |

Portovi 8001 i 15672 otvoreni su radi razvoja i demonstracija; u stvarnom radu prema van bi bili otvoreni samo
sučelje i API-pristupnik.

### Testne slike

```
docker compose run --rm proces-obrade python generiraj_testne_slike.py 20
```

Izrađuje `sken_001.jpg` … u Docker volumenu (svaka treća ima EXIF datum, ostale glume skenove bez metapodataka).

---

## Zahtjevi profesora i gdje su riješeni

| # | Zahtjev | Rješenje | Demonstracija |
|---|---|---|---|
| 1 | oporavak nakon spremanja sličice i statusa, a prije potvrde poruke, bez dvostrukog brojanja | provjera statusa prije obrade, idempotentni PATCH, isto ime sličice, napredak prebrojavanjem; `PAD_PRIJE_ACK` za simulaciju pada | [točka 1](docs/demonstracije.md#točka-1--oporavak-prije-potvrde-poruke-bez-dvostrukog-brojanja) |
| 2 | naknadna objava zadataka nakon nedostupnosti RabbitMQ-a | **outbox**: zadatak u istoj transakciji kao fotografija; korutina objavljuje uz retry i backoff | [točka 2](docs/demonstracije.md#točka-2--naknadna-objava-zadataka-nakon-nedostupnosti-rabbitmq-a) |
| 3 | usporedba iste obrade s različitim brojem radnika; vremena su procjene dok se ne izmjere | `scripts/mjeri_skaliranje.py`: 1000 fotografija s 1, 2, 4 i 8 procesa, po 3 mjerenja | [točka 3](docs/demonstracije.md#točka-3--usporedba-obrade-s-različitim-brojem-procesa), [rezultati](docs/mjerenja.md) |
| 4 | razlikovati raspodjelu procesa na jednom računalu od otpornosti na ispad računala | vidi [Ograničenja](#ograničenja-točka-4) | [točka 4](docs/demonstracije.md#točka-4--ispad-procesa-nije-isto-što-i-ispad-računala) |
| 5 | unos metapodataka koji nedostaju skeniranim fotografijama | oznaka `nedostaju_metapodaci`; ručni i skupni unos; približan datum (godina, desetljeće) kao raspon od–do | [točka 5](docs/demonstracije.md#točka-5--unos-metapodataka-koji-nedostaju) |

### Rezultati mjerenja (1000 testnih fotografija, prosjek 3 mjerenja)

| Procesi | Vrijeme | Ubrzanje |
|---|---|---|
| 1 | 37,2 s | 1,00× |
| 2 | 22,1 s | 1,69× |
| 4 | 16,9 s | 2,21× |
| 8 | 13,8 s | 2,69× |

Ubrzanje raste sve sporije jer svi procesi dijele dijelove kojih ima samo jedan: Uslugu arhive (GET i PATCH za
svaku fotografiju), bazu, outbox i disk. Jezgre nisu usko grlo (18 logičkih procesora).

---

## Ograničenja (točka 4)

**Raspodjela procesa na jednom računalu nije isto što i otpornost na ispad računala.**

| Situacija | Ponašanje | Otporno? |
|---|---|---|
| ispad jednog procesa obrade | nepotvrđenu poruku RabbitMQ predaje drugom procesu; Docker srušeni proces ponovno pokreće (`restart: on-failure`) | da |
| ispad RabbitMQ-a | učitavanje radi, zadaci čekaju u outboxu i objave se nakon povratka | da |
| ispad Usluge arhive | procesi poruku vraćaju u red (`nack`) i pokušavaju kasnije; pristupnik vraća 503 | djelomično – obrada i pretraga stoje dok se usluga ne vrati |
| ispad baze | stoje učitavanje, pretraga i upis statusa | ne |
| **ispad cijelog računala** | staju sve komponente odjednom: baza, RabbitMQ, volumen, svi procesi | **ne** |
| kvar diska | gube se baza i slike – nema replike ni sigurnosne kopije | **ne** |

Sustav pokazuje **horizontalno skaliranje procesa** i **otpornost na ispad pojedinog procesa** na jednom računalu.
Za otpornost na ispad računala trebalo bi:

- više računala i orkestrator (Docker Swarm ili Kubernetes) koji premješta kontejnere s palog računala,
- više replika API-pristupnika i Usluge arhive iza raspoređivača opterećenja (load balancer),
- RabbitMQ klaster s replikama redova (*quorum queues*),
- replikaciju baze (primarna + rezervna) s automatskim preuzimanjem,
- mrežnu ili objektnu pohranu s replikama (npr. raspodijeljeni MinIO) umjesto lokalnog Docker volumena,
- redovite sigurnosne kopije baze i slika.

To nije dio ovog projekta – navodi se kao ograničenje i moguća nadogradnja.

---

## Struktura repozitorija

```
├── docker-compose.yml        sve usluge, mreža i volumeni
├── .env.example              primjer postavki (pravi .env nije na GitHubu)
├── db/init.sql               tablice baze
├── sucelje/                  Vue.js sučelje (index.html, app.js, style.css) + nginx
├── api-pristupnik/           FastAPI: auth.py (tokeni), klijent.py, routers/
├── usluga-arhive/            FastAPI: models.py, baza.py, outbox.py, routers/
├── proces-obrade/            worker.py, obrada.py (Pillow), generiraj_testne_slike.py
├── scripts/mjeri_skaliranje.py   mjerenje s 1, 2, 4 i 8 procesa
└── docs/                     opis projekta, demonstracije, mjerenja, upute
```

## Tehnologije

Python 3.11 · FastAPI · Uvicorn · Pydantic · asyncio · httpx · asyncpg · aio-pika · Pillow · PostgreSQL 16 ·
RabbitMQ 3 · Docker i Docker Compose · Vue.js 3 · nginx.
Izvan popisa preporučenih tehnologija: **Vue.js** (sučelje) i **Pillow** (obrada slika).
