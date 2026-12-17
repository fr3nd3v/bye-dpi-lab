import asyncio
import ssl
import time
from .process import proxy
from .resolver import Resolver, HOSTS
from .transport import connect, Limit
from .video import playback, Challenge

TLS = ssl.create_default_context()


async def check(host, resolver, port, budget):
    address = await resolver.lookup(host)
    start = time.monotonic()
    reader, writer = await connect(address, port)
    try:
        tcp = round(1000 * (time.monotonic() - start), 2)
        await writer.start_tls(TLS, server_hostname=host)
        latency = round(1000 * (time.monotonic() - start), 2)
        request = f"GET / HTTP/1.1\r\nHost: {host}\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n".encode()
        budget.charge(len(request))
        writer.write(request)
        await writer.drain()
        header = await reader.readuntil(b"\r\n\r\n")
        budget.charge(len(header))
        code = int(header.split()[1])
        body = b""
        if host == "www.youtube.com" and code == 200:
            while len(body) < 32768:
                piece = await reader.read(4096)
                if not piece:
                    break
                budget.charge(len(piece))
                body += piece
                if b"youtube" in body.lower():
                    break
        sample = header.lower() + body.lower()
        if code in (401, 429) or any(
            t in sample
            for t in (
                b"/sorry/",
                b"captcha-form",
                b"location: https://accounts.google.com/",
                b"location: https://consent.",
            )
        ):
            raise Challenge(f"HTTP {code}, CAPTCHA / authentication")
        return {
            "http": code,
            "tcp_ms": tcp,
            "tls_ms": latency,
            "verified": code == 200
            and b"youtube" in body.lower()
            and b"text/html" in header.lower(),
        }
    finally:
        writer.close()


async def measure(job, opt, flags, budget, browser, progress=None):
    resolver = Resolver(job["dns"], opt.ipv6)
    data = {
        **job,
        "time": time.time(),
        "dns_stats": resolver.stats,
        "sites": {},
        "access": None,
        "play": None,
        "mbps": None,
        "latency": None,
    }
    try:
        async with proxy(job["args"], flags) as port:
            for host in HOSTS:
                if progress:
                    progress(dict(data, current=host))
                if budget.left <= 0:
                    raise Limit("Traffic limit")
                try:
                    async with asyncio.timeout(
                        min(opt.timeout, 3 if job.get("screen") else 10)
                    ):
                        if opt.mode == "DNS":
                            await resolver.lookup(host)
                            data["sites"][host] = {"dns": True}
                        else:
                            info = await check(host, resolver, port, budget)
                            data["sites"][host] = info
                            if host == HOSTS[0]:
                                data.update(
                                    access=info["verified"], latency=info["tls_ms"]
                                )
                                if not data["access"]:
                                    data["error"] = (
                                        f"Unverified YouTube HTML (HTTP {info['http']})"
                                    )
                except (Limit, Challenge):
                    raise
                except Exception as e:
                    data["sites"][host] = {
                        "error": f"{type(e).__name__} {str(e)[:160]}"
                    }
                    if host == HOSTS[0] and opt.mode != "DNS":
                        data["access"] = False
                        data["error"] = data["sites"][host]["error"]
                await asyncio.sleep(0.12)
            if progress:
                progress(dict(data, current=None))
            if opt.mode == "DNS":
                data["access"] = all(x["ok"] for x in resolver.stats)
                if not data["access"]:
                    data["error"] = "DNS lookup failed"
            elif not job.get("screen") and opt.depth == "video" and data["access"]:
                data["video_test"] = True
                await playback(browser, resolver, port, budget, opt, data)
    except (Limit, Challenge):
        raise
    except Exception as e:
        data["error"] = (
            f"{type(e).__name__}: {str(e).splitlines()[0][:180] if str(e) else 'timeout'}"
        )
    if budget.left <= 0:
        raise Limit("Traffic limit")
    return data
