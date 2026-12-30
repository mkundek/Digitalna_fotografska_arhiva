# Demonstracije za obranu projekta

Sve naredbe upisuju se u terminal VS Codea, u mapi projekta.
Prije početka: Docker Desktop mora biti pokrenut (dolje lijevo piše **Engine running**).

---

## Točka 2 – naknadna objava zadataka nakon nedostupnosti RabbitMQ-a

**Što pokazujem:** kad RabbitMQ ne radi, učitavanje i dalje radi, zadaci čekaju u bazi
(tablica `neobjavljeni_zadaci`), a kad se RabbitMQ vrati, outbox ih sam objavi. Nijedan se ne izgubi.

### Priprema

```
docker compose up -d --build baza rabbitmq usluga-arhive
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

## Točka 3 – usporedba obrade s različitim brojem procesa

*(dodajemo kad napravimo proces obrade i skriptu za mjerenje)*

---

## Kraj demonstracije

```
docker compose down
```

(bez `-v`, da podaci u bazi ostanu)
