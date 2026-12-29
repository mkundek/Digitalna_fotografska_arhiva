# Outbox (točka 2): pozadinska korutina koja zadatke iz baze šalje u RabbitMQ.
# Ako RabbitMQ nije dostupan, zadaci čekaju u tablici neobjavljeni_zadaci
# i objave se kad se RabbitMQ vrati.
import asyncio
import json
import os

import aio_pika

import baza

RABBITMQ_URL = os.getenv("RABBITMQ_URL")
RED = "zadaci_obrade"      # ime reda u RabbitMQ-u
VELICINA_SERIJE = 100      # koliko zadataka objavljujemo odjednom
RAZMAK = 2                 # sekundi između provjera kad nema novih zadataka


async def objavi_seriju(kanal):
    """Uzme do 100 neobjavljenih zadataka, pošalje ih u red i označi kao objavljene."""
    async with baza.pool.acquire() as conn:
        zadaci = await conn.fetch(
            """SELECT z.id, z.foto_id, f.putanja_originala
               FROM neobjavljeni_zadaci z JOIN fotografije f ON f.id = z.foto_id
               WHERE z.objavljen = FALSE
               ORDER BY z.id LIMIT $1""",
            VELICINA_SERIJE,
        )
        for z in zadaci:
            tijelo = {"foto_id": z["foto_id"], "putanja": z["putanja_originala"]}
            poruka = aio_pika.Message(
                body=json.dumps(tijelo).encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,  # poruka preživi restart RabbitMQ-a
            )
            # 1. pošalji (čeka potvrdu RabbitMQ-a da je primio poruku)
            await kanal.default_exchange.publish(poruka, routing_key=RED)
            # 2. tek onda označi kao objavljen
            await conn.execute(
                "UPDATE neobjavljeni_zadaci SET objavljen = TRUE, objavljen_u = now() WHERE id = $1",
                z["id"],
            )
    return len(zadaci)


async def outbox_petlja():
    """Radi cijelo vrijeme dok radi usluga. Kod pogreške čeka i pokušava ponovno (backoff)."""
    odgoda = 1
    while True:
        try:
            veza = await aio_pika.connect(RABBITMQ_URL)
            async with veza:
                kanal = await veza.channel()
                await kanal.declare_queue(RED, durable=True)  # red preživi restart RabbitMQ-a
                print("Outbox: spojen na RabbitMQ.")
                odgoda = 1
                while True:
                    broj = await objavi_seriju(kanal)
                    if broj:
                        print(f"Outbox: objavljeno {broj} zadataka.")
                    if broj < VELICINA_SERIJE:      # nema više zadataka – pričekaj malo
                        await asyncio.sleep(RAZMAK)
        except Exception as e:
            print(f"Outbox: RabbitMQ nije dostupan ({type(e).__name__}); novi pokušaj za {odgoda} s.")
            await asyncio.sleep(odgoda)
            odgoda = min(odgoda * 2, 30)   # 1, 2, 4, 8, 16, 30, 30 ... sekundi
