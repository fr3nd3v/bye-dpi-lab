"""TLS is end-to-end. Only public YouTube service names on 443 are accepted."""

import asyncio
from ipaddress import ip_address
from contextlib import asynccontextmanager
from .process import hello

DOMAINS = (
    "youtube.com",
    "youtu.be",
    "ytimg.com",
    "googlevideo.com",
    "ggpht.com",
    "googleapis.com",
    "gstatic.com",
    "googleusercontent.com",
    "google.com",
    "youtube-nocookie.com",
)


class Limit(Exception):
    pass


class Budget:
    def __init__(self, mb, used=0):
        self.left = mb * 1000000 - used
        self.used = used

    def charge(self, size):
        if size > self.left:
            self.left = 0
            raise Limit("Traffic limit")
        self.left -= size
        self.used += size


async def connect(ip, port):
    addr = ip_address(ip)
    if port is None:
        return await asyncio.open_connection(str(addr), 443)
    reader, writer = await hello(port)
    try:
        writer.write(
            bytes([5, 1, 0, 1 if addr.version == 4 else 4]) + addr.packed + b"\x01\xbb"
        )
        header = await reader.readexactly(4)
        if header[:3] != b"\x05\x00\x00" or header[3] not in (1, 4):
            raise ConnectionError(f"SOCKS5 reply {header[1]}")
        await reader.readexactly(6 if header[3] == 1 else 18)
        return reader, writer
    except BaseException:
        writer.close()
        raise


@asynccontextmanager
async def gateway(resolver, proxy, budget, errors):
    clients = set()

    async def relay(r, w):
        while data := await r.read(16384):
            if budget is not None:
                budget.charge(len(data))
            w.write(data)
            await w.drain()

    async def handle(client, out):
        task = asyncio.current_task()
        clients.add(task)
        upstream = None
        streams = []
        try:
            async with asyncio.timeout(10):
                request = await client.readuntil(b"\r\n\r\n")
                method, dest, _ = request.split(b"\r\n")[0].decode("ascii").split()
                host, _, port = dest.lower().rpartition(":")
                if (
                    method != "CONNECT"
                    or port != "443"
                    or len(clients) > 64
                    or not any(host == d or host.endswith("." + d) for d in DOMAINS)
                ):
                    out.write(b"HTTP/1.1 403 Forbidden\r\n\r\n")
                    return
                r, upstream = await connect(await resolver.lookup(host), proxy)
                out.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            streams = [
                asyncio.create_task(relay(client, upstream)),
                asyncio.create_task(relay(r, out)),
            ]
            done, _ = await asyncio.wait(streams, return_when=asyncio.FIRST_COMPLETED)
            for s in done:
                s.result()
        except (Exception,) as exc:
            if len(errors) < 20:
                errors.append(type(exc).__name__)
        finally:
            for s in streams:
                s.cancel()
            if upstream:
                upstream.close()
            out.close()
            await asyncio.gather(*streams, return_exceptions=True)
            clients.discard(task)

    async with await asyncio.start_server(handle, "127.0.0.1", 0, limit=8192) as server:
        try:
            yield f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"
        finally:
            server.close()
            for task in list(clients):
                task.cancel()
            await asyncio.gather(*clients, return_exceptions=True)
