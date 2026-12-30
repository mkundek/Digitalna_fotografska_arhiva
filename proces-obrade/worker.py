# Proces obrade: uzima poruke iz reda, obrađuje fotografije, javlja status, pa potvrđuje poruku.
# Redoslijed je važan (točka 1):  provjeri -> obradi -> PATCH status -> ack
import asyncio
import json
import os
import socket

import aio_pika
import httpx

import obrada

RABBITMQ_URL = os.getenv("RABBITMQ_URL")
USLUGA_ARHIVE_URL = os.getenv("USLUGA_ARHIVE_URL", "http://usluga-arhive:8000")
RED = "zadaci_obrade"
# za demonstraciju točke 1: proces se sruši nakon PATCH-a, a prije ack, kod fotografije s ovim id-em
PAD_PRIJE_ACK = int(os.getenv("PAD_PRIJE_ACK", "0") or 0)
IME = socket.gethostname()  # da u logu vidimo koji je proces obradio koju fotografiju


async def posalji_status(http, foto_id, podaci, pokusaja=3):
    """PATCH prema Usluzi arhive uz ponavljanje (retry + backoff)."""
    odgoda = 1
    for pokusaj in range(1, pokusaja + 1):
        try:
            r = await http.patch(f"{USLUGA_ARHIVE_URL}/fotografije/{foto_id}", json=podaci)
            r.raise_for_status()
            return True
        except httpx.HTTPError as e:
            print(f"[{IME}] PATCH {foto_id} nije uspio ({pokusaj}/{pokusaja}): {e}")
            if pokusaj < pokusaja:
                await asyncio.sleep(odgoda)
                odgoda *= 2
    return False


async def obradi_poruku(poruka, http):
    zadatak = json.loads(poruka.body)
    foto_id, putanja = zadatak["foto_id"], zadatak["putanja"]

    # 1. PROVJERI: je li fotografija već obrađena? (npr. isporučena drugi put nakon pada)
    try:
        r = await http.get(f"{USLUGA_ARHIVE_URL}/fotografije/{foto_id}")
    except httpx.HTTPError as e:
        print(f"[{IME}] Usluga arhive ne odgovara ({type(e).__name__}) – poruka se vraća u red.")
        await asyncio.sleep(2)
        await poruka.nack(requeue=True)
        return
    if r.status_code == 404:
        print(f"[{IME}] fotografija {foto_id} ne postoji – potvrđujem poruku.")
        await poruka.ack()
        return
    if r.json()["status"] == "obradeno":
        print(f"[{IME}] fotografija {foto_id} je već obrađena – samo potvrđujem poruku.")
        await poruka.ack()
        return

    # 2. OBRADI: Pillow blokira, pa ga pokrećemo u zasebnoj dretvi (event loop ostaje slobodan)
    try:
        rezultat = await asyncio.to_thread(obrada.obradi, foto_id, putanja)
    except Exception as e:
        rezultat = {"status": "neuspjelo", "pogreska": f"{type(e).__name__}: {e}"}

    # 3. JAVI STATUS Usluzi arhive
    if not await posalji_status(http, foto_id, rezultat):
        print(f"[{IME}] status za {foto_id} nije upisan – poruka se vraća u red.")
        await asyncio.sleep(2)
        await poruka.nack(requeue=True)
        return

    # demonstracija točke 1: pad NAKON upisa statusa, a PRIJE potvrde poruke
    if foto_id == PAD_PRIJE_ACK:
        print(f"[{IME}] PAD_PRIJE_ACK: rušim se nakon upisa statusa za {foto_id}, bez ack!")
        os._exit(1)

    # 4. POTVRDI poruku tek sada – RabbitMQ je briše iz reda
    await poruka.ack()
    print(f"[{IME}] fotografija {foto_id}: {rezultat['status']}")


async def main():
    odgoda = 1
    while True:
        try:
            veza = await aio_pika.connect(RABBITMQ_URL)
            async with veza, httpx.AsyncClient(timeout=10) as http:
                kanal = await veza.channel()
                await kanal.set_qos(prefetch_count=1)   # jedna poruka po procesu odjednom
                red = await kanal.declare_queue(RED, durable=True)
                print(f"[{IME}] spojen na RabbitMQ, čekam zadatke...")
                odgoda = 1
                async with red.iterator() as poruke:
                    async for poruka in poruke:
                        await obradi_poruku(poruka, http)
        except Exception as e:
            print(f"[{IME}] veza prekinuta ({type(e).__name__}); novi pokušaj za {odgoda} s.")
            await asyncio.sleep(odgoda)
            odgoda = min(odgoda * 2, 30)


if __name__ == "__main__":
    asyncio.run(main())
