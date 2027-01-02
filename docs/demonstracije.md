# Demonstracije za obranu projekta

Sve naredbe upisuju se u terminal VS Codea, u mapi projekta.
Prije početka: Docker Desktop mora biti pokrenut (dolje lijevo piše **Engine running**).

---

## Točka 1 – oporavak prije potvrde poruke, bez dvostrukog brojanja

**Što pokazujem:** proces obrade spremi sličicu i upiše status, ali se sruši PRIJE potvrde poruke (ack).
RabbitMQ poruku preda ponovno, proces vidi da je fotografija već obrađena i samo potvrdi poruku.
Napredak na kraju iznosi točno 20 / 20 – ništa nije brojano dvaput.

### Priprema

1. Testne slike (ako ih još nema):

   ```
   docker compose run --rm proces-obrade python generiraj_testne_slike.py 20
   ```

2. Pronaći najveći id fotografije u bazi:

   ```
   docker compose exec baza psql -U arhiva -d arhiva -c "SELECT max(id) FROM fotografije"
   ```

   Novi posao dobit će id-eve od `max + 1` nadalje. Npr. ako je max **47**, nove fotografije su 48–67.

3. U `.env` postaviti fotografiju na kojoj se proces sruši, npr. peta u novom poslu:

   ```
   PAD_PRIJE_ACK=52
   ```

4. Ponovno pokrenuti procese obrade da pročitaju novu vrijednost:

   ```
   docker compose up -d --scale proces-obrade=2 proces-obrade
   ```

### Koraci

1. **Pratiti log procesa** (u zasebnom terminalu):

   ```
   docker compose logs -f proces-obrade
   ```

2. **Učitati posao** – Swagger → `POST /poslovi` → JSON s 20 slika (`sken_001.jpg` … `sken_020.jpg`),
   naziv npr. „Demonstracija točke 1” → Execute → zapamtiti `id` posla.

3. **U logu pokazati pad i oporavak:**
   - *„PAD_PRIJE_ACK: rušim se nakon upisa statusa za 52, bez ack!”*
   - Docker ponovno pokreće srušeni proces (`restart: on-failure`)
   - *„fotografija 52 je već obrađena – samo potvrđujem poruku.”*

4. **Pokazati napredak** – Swagger → `GET /poslovi/{posao_id}/napredak`
   → `"ukupno": 20, "obradeno": 20` – **ne 21**.

5. **Pokazati red** – RabbitMQ sučelje → Queues and Streams → `zadaci_obrade` → **0 poruka**.

6. **Vratiti postavku:** u `.env` staviti `PAD_PRIJE_ACK=0` i ponovno pokrenuti procese:

   ```
   docker compose up -d --scale proces-obrade=2 proces-obrade
   ```

### Što objašnjavam

- Redoslijed u procesu: **provjeri → obradi → PATCH status → ack**.
- Napredak se **prebrojava** iz baze (`count(*) WHERE status = 'obradeno'`), ne zbraja (+1),
  pa ponovljena poruka ne može povećati napredak.
- PATCH je **idempotentan**: postavlja `status = 'obradeno'`, pa ponovljeni upis ima isti učinak.
- Sličica se uvijek sprema pod istim imenom (`{foto_id}.jpg`) – ponovna obrada samo prepiše istu datoteku.
- Proces prije obrade provjerava status – već obrađenu fotografiju ne obrađuje ponovno, samo potvrdi poruku.

---

## Točka 2 – naknadna objava zadataka nakon nedostupnosti RabbitMQ-a

**Što pokazujem:** kad RabbitMQ ne radi, učitavanje i dalje radi, zadaci čekaju u bazi
(tablica `neobjavljeni_zadaci`), a kad se RabbitMQ vrati, outbox ih sam objavi. Nijedan se ne izgubi.

### Priprema

```
docker compose up -d --build --scale proces-obrade=2
```

Otvoriti:
- Swagger Usluge arhive: http://localhost:8001/docs
- RabbitMQ sučelje: http://localhost:15672

### Koraci

1. **Ugasiti RabbitMQ**

   ```
   docker compose stop rabbitmq
   ```

2. **Učitati novi posao** – Swagger → `POST /poslovi` → Try it out → upisati:

   ```json
   {
     "naziv": "Paket dok RabbitMQ ne radi",
     "datoteke": ["sken_101.jpg", "sken_102.jpg"]
   }
   ```

   → Execute → **Code 201**. Učitavanje radi iako RabbitMQ ne radi.

3. **Pokazati da zadaci čekaju** – Swagger → `GET /operater/stanje` → Execute

   → `neobjavljeni_zadaci` je **veći od 0**.

4. **Pokazati da outbox pokušava ponovno** (retry i backoff)

   ```
   docker compose logs usluga-arhive | Select-String "Outbox"
   ```

   → poruke *„Outbox: RabbitMQ nije dostupan … novi pokušaj za 1, 2, 4, 8 … s”*.

5. **Upaliti RabbitMQ**

   ```
   docker compose start rabbitmq
   ```

   Pričekati do 30 sekundi.

6. **Pokazati da su zadaci objavljeni**

   ```
   docker compose logs usluga-arhive | Select-String "Outbox"
   ```

   → *„Outbox: spojen na RabbitMQ.”* i *„Outbox: objavljeno … zadataka.”*

   Swagger → `GET /operater/stanje` → `neobjavljeni_zadaci` je **0**.

   RabbitMQ sučelje → kartica **Queues and Streams** → red `zadaci_obrade` sadrži poruke.

### Što objašnjavam

- Fotografija i njezin zadatak upisuju se u **istoj transakciji** – ne može postojati fotografija bez zadatka.
- Outbox **prvo pošalje** poruku, **tek onda** u bazi označi zadatak kao objavljen.
  Ako usluga padne između ta dva koraka, zadatak se pošalje ponovno (isporuka „barem jednom”);
  dvostruku poruku proces obrade prepozna i ne obradi dvaput (točka 1).
- Odgoda između pokušaja raste (1, 2, 4 … najviše 30 s) – eksponencijalna odgoda (backoff).

---

## Točka 3 – usporedba obrade s različitim brojem procesa

**Što pokazujem:** ista obrada (1000 fotografija) s 1, 2, 4 i 8 procesa – izmjerena vremena umjesto procjena.

### Koraci

1. **Pokazati rezultate** – otvoriti `docs/mjerenja.md` (u VS Codeu Ctrl + Shift + V) ili na GitHubu:

   | Procesi | Vrijeme | Ubrzanje |
   |---|---|---|
   | 1 | 37,2 s | 1,00× |
   | 2 | 22,1 s | 1,69× |
   | 4 | 16,9 s | 2,21× |
   | 8 | 13,8 s | 2,69× |

2. **Pokazati kako je mjereno** – `scripts/mjeri_skaliranje.py`: za svaki broj procesa
   `docker compose up -d --scale proces-obrade=N`, pošalje posao, mjeri vrijeme dok napredak ne dođe do kraja; 3 ponavljanja.

3. **(Po želji) kratko mjerenje uživo** – oko 2 minute, **ne prepisuje** spremljene rezultate:

   ```
   python scripts/mjeri_skaliranje.py 200 1 proba
   ```

   Preduvjet: testne slike `sken_001.jpg` … postoje (generator iz poglavlja Točka 1).

### Što objašnjavam

- Više procesa skraćuje obradu, ali ubrzanje raste sve sporije (8 procesa ≈ 2,7×, ne 8×).
- Jezgre nisu usko grlo (18 logičkih procesora) – usko grlo su dijelovi kojih ima **samo jedan**:
  Usluga arhive (GET i PATCH za svaku fotografiju), baza, outbox koji objavljuje jednu po jednu poruku i zajednički disk.
- Prema Amdahlovu zakonu oko 28 % posla nije paralelizirano.
- `prefetch_count = 1`: svaki proces dobiva jednu poruku odjednom, pa se posao ravnomjerno dijeli.

---

## Točka 4 – ispad procesa nije isto što i ispad računala

**Što pokazujem:** sustav preživi ispad pojedinih procesa obrade, ali ispad računala (svih kontejnera) zaustavi sve.

### Priprema

```
docker compose up -d --scale proces-obrade=4
```

### Koraci – ispad dijela sustava (otporno)

1. **Pratiti log** (zasebni terminal):

   ```
   docker compose logs -f proces-obrade
   ```

2. **Poslati velik posao** (1000 slika) izravno Usluzi arhive, iz PowerShella:

   ```
   $tijelo = @{ naziv = "Ispad procesa"; datoteke = 1..1000 | ForEach-Object { "sken_{0:D3}.jpg" -f $_ } } | ConvertTo-Json
   Invoke-RestMethod -Method Post -Uri http://localhost:8001/poslovi -ContentType "application/json" -Body $tijelo
   ```

3. **Odmah „srušiti” dva od četiri procesa** (dok obrada traje):

   ```
   docker kill (docker compose ps -q proces-obrade | Select-Object -First 2)
   ```

4. **Pokazati da se posao ipak dovrši** – sučelje → Poslovi (ili `GET /poslovi/{id}/napredak`) → **1000 / 1000**.
   U RabbitMQ sučelju → Queues and Streams → `zadaci_obrade` vidi se manje potrošača (*Consumers*).
   Poruke koje su srušeni procesi držali nepotvrđene RabbitMQ je predao preostalim procesima.
   (Ovisno o verziji Dockera, ubijeni proces ostaje ugašen ili ga Docker ponovno pokrene – posao se dovrši u oba slučaja.)

### Koraci – ispad računala (nije otporno)

5. **Simulirati ispad računala** – ugasiti sve kontejnere odjednom:

   ```
   docker compose stop
   ```

6. **Pokazati da ništa ne radi** – <http://localhost:8080> i <http://localhost:8000/docs> se ne otvaraju:
   ne radi ni sučelje, ni API, ni baza, ni RabbitMQ – sve je bilo na istom računalu.

7. **Vratiti sustav:**

   ```
   docker compose start
   docker compose up -d --scale proces-obrade=2
   ```

   Podaci su tu (Docker volumeni su na disku), ali dok je računalo bilo ugašeno, sustav nije radio.
   Da se pokvario disk, baza i slike bili bi izgubljeni – nema replike.

### Što objašnjavam

- **Raspodjela procesa na jednom računalu** daje brzinu (više procesa) i otpornost na ispad **procesa**.
- **Otpornost na ispad računala** zahtijevala bi više računala: orkestrator (Docker Swarm ili Kubernetes),
  više replika usluga iza load balancera, RabbitMQ klaster s replikama redova, replikaciju baze i mrežnu pohranu
  s replikama umjesto lokalnog Docker volumena, te sigurnosne kopije.
- To je svjesno **ograničenje projekta** (opisano u README-u i opisu projekta), a ne propust.

---

## Točka 5 – unos metapodataka koji nedostaju

**Što pokazujem:** skeniranim fotografijama bez EXIF datuma i mjesta sustav to označi, a arhivist podatke unosi
ručno ili skupno, i s približnim datumom.

### Koraci (u sučelju <http://localhost:8080>, prijava tokenom arhivista)

1. **Učitavanje** → učitati nekoliko slika (npr. skenove bez EXIF-a i jednu fotografiju s mobitela).
2. **Pretraga** → kvačica *samo kojima nedostaju metapodaci* → Traži → kartice imaju oznaku **„nedostaju podaci”**;
   fotografija s mobitela ima datum i fotoaparat iz EXIF-a.
3. **Ručni unos** – klik na karticu → Datum: *desetljeće* `1960`, Mjesto `Pula, Arena`, Osobe `baka Ana`, Opis → Spremi.
   Kartica pokazuje „1960-e · Pula, Arena”, oznaka nestaje.
4. **Skupni unos** – Poslovi → *Skupni unos* → Mjesto `Pula`, Datum *godina* `1965`,
   kvačica *Upiši samo gdje podatak nedostaje* → Spremi → „Ažurirano fotografija: …”.
   Fotografija s EXIF datumom i ona s ručno upisanim mjestom **zadržale su svoje podatke**.
5. **Pretraga s približnim datumom** – Godina `1968` → pronađe i fotografiju iz „1960-ih”.
6. **Provjera unosa** – desetljeće `1965` → poruka *„Desetljeće mora završavati nulom”* (Pydantic, 422).

### Što objašnjavam

- Proces obrade postavlja `nedostaju_metapodaci`, ako fotografija nema datum ili mjesto.
- Približan datum sprema se kao **raspon** `datum_od`–`datum_do` s oznakom točnosti (točan, godina, desetljeće),
  pa pretraga po godini pronalazi sve fotografije čiji se raspon preklapa s tom godinom.
- Skupni unos sa `samo_prazna` ne prepisuje podatke iz EXIF-a ni ranije ručne unose.

---

## Kraj demonstracije

```
docker compose down
```

(bez `-v`, da podaci u bazi ostanu)
