# Digitalna fotografska arhiva: raspodijeljena obrada i migracija fotografija

Projekt iz kolegija Raspodijeljeni sustavi – Marija Kundek (0297001284), samostalno.

## Komponente
| Mapa | Komponenta | Tehnologija |
|---|---|---|
| sucelje/ | Web-sučelje | Vue.js |
| api-pristupnik/ | API-pristupnik | FastAPI |
| usluga-arhive/ | Usluga arhive + outbox | FastAPI, PostgreSQL |
| proces-obrade/ | Procesi obrade (×N) | Python, Pillow |
| db/ | početne tablice baze | SQL |

## Pokretanje
```
docker compose up --build
docker compose up --scale proces-obrade=4
```
