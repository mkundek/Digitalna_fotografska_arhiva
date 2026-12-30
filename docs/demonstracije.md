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

*(dodajemo kad napravimo proces obrade)*

---

## Točka 3 – usporedba obrade s različitim brojem procesa

*(dodajemo kad napravimo proces obrade i skriptu za mjerenje)*

---

## Kraj demonstracije

```
docker compose down
```

(bez `-v`, da podaci u bazi ostanu)
