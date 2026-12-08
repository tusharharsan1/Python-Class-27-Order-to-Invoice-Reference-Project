"""Reads one product many times, and asks MySQL how many SELECTs it ran for that.

python -m tools.reads 100              100 reads, one after the other
python -m tools.reads 20 --together    20 reads at the same moment
python -m tools.reads 3 --id <an id>   a product of your choice (the first product if you leave it out)
"""
import argparse
import asyncio
import time
from collections import Counter

import httpx
from sqlalchemy import text

from app.db.database import engine

SHOP = "http://localhost:8000/api/v1/products"


async def selects() -> int:
    """MySQL counts every SELECT that it runs. We read its counter before and after."""
    async with engine.connect() as connection:
        row = (await connection.execute(text("SHOW GLOBAL STATUS LIKE 'Com_select'"))).one()
        return int(row[1])


async def one_by_one(address: str, reads: int) -> list[int]:
    async with httpx.AsyncClient() as http:
        return [(await http.get(address)).status_code for _ in range(reads)]


async def together(address: str, reads: int) -> list[int]:
    """Open all the connections first, and only then send every request. So they really arrive as a crowd."""
    url = httpx.URL(address)
    request = f"GET {url.path} HTTP/1.1\r\nHost: {url.host}\r\nConnection: close\r\n\r\n".encode()
    doors = await asyncio.gather(*[asyncio.open_connection(url.host, url.port) for _ in range(reads)])
    for _, writer in doors:
        writer.write(request)
    answers = await asyncio.gather(*[reader.read() for reader, _ in doors])
    return [int(answer.split()[1]) for answer in answers]  # "HTTP/1.1 200 OK": the second word is the status


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reads", type=int)
    parser.add_argument("--together", action="store_true")
    parser.add_argument("--id")
    args = parser.parse_args()

    first = httpx.get(SHOP, params={"size": 1}).json()[0]["id"]  # this also wakes the shop up, so a new start does not count
    product_id = args.id or first
    address = f"{SHOP}/{product_id}"
    before, start = await selects(), time.perf_counter()
    statuses = await (together if args.together else one_by_one)(address, args.reads)
    seconds, after = time.perf_counter() - start, await selects()
    await engine.dispose()

    for status, count in Counter(statuses).items():
        print(f"{count} answers with status {status}")
    print(f"SELECTs in MySQL: {after - before}")
    print(f"Time for all of them: {seconds:.2f} seconds")


asyncio.run(main())
