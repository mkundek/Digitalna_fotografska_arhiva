# Spajanje na PostgreSQL (asyncpg) – zajednički "bazen" (pool) veza za cijelu uslugu
import asyncio
import os

import asyncpg

DATABASE_URL = os.getenv("DATABASE_URL")
pool = None  # postavlja se pri pokretanju usluge


async def spoji(broj_pokusaja=10):
    """Spaja se na bazu; ako baza još nije spremna, pokušava ponovno (retry + backoff)."""
    global pool
    odgoda = 1
    for pokusaj in range(1, broj_pokusaja + 1):
        try:
            pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=10)
            # proširenje za pretragu bez kvačica na slovima ("porec" pronađe "Poreč")
            await pool.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
            print("Spojeno na bazu.")
            return
        except (OSError, asyncpg.PostgresError) as e:
            print(f"Baza nije spremna ({pokusaj}/{broj_pokusaja}): {e}")
            if pokusaj == broj_pokusaja:
                raise
            await asyncio.sleep(odgoda)
            odgoda = min(odgoda * 2, 10)  # eksponencijalna odgoda, najviše 10 s


async def zatvori():
    if pool is not None:
        await pool.close()
