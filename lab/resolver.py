import asyncio
import socket
import time
from ipaddress import ip_address
import dns.asyncquery as query
import dns.message
from .models import PROVIDERS

HOSTS = (
    "www.youtube.com",
    "youtube.com",
    "youtu.be",
    "ytimg.com",
    "i.ytimg.com",
    "googlevideo.com",
)


class Resolver:
    def __init__(self, name, ipv6=False):
        self.name = name
        self.ipv6 = ipv6
        self.stats = []
        self.cache = {}

    async def lookup(self, host):
        if host in self.cache:
            return self.cache[host]
        start = time.monotonic()
        entry = {"host": host, "ok": False}
        try:
            async with asyncio.timeout(5):
                addr = ip_address(await self.resolve(host))
                if (
                    not addr.is_global
                    or addr.is_multicast
                    or addr.version != (6 if self.ipv6 else 4)
                ):
                    raise ValueError("Unexpected address")
                self.cache[host] = str(addr)
                entry["ok"] = True
                return str(addr)
        except Exception as e:
            entry["error"] = type(e).__name__
            raise ConnectionError(f"DNS {host}: {type(e).__name__}") from e
        finally:
            entry["ms"] = round((time.monotonic() - start) * 1000, 2)
            self.stats.append(entry)

    async def resolve(self, host):
        if self.name == "System":
            items = await asyncio.get_running_loop().getaddrinfo(
                host,
                443,
                family=socket.AF_INET6 if self.ipv6 else socket.AF_INET,
                type=socket.SOCK_STREAM,
            )
            return items[0][4][0]
        protocol, _, provider = self.name.rpartition("/")
        ip, domain = PROVIDERS.get(provider, (provider, None))
        q = dns.message.make_query(host, "AAAA" if self.ipv6 else "A")
        if protocol == "DoH":
            answer = await query.https(
                q, f"https://{domain}/dns-query", bootstrap_address=ip, timeout=4
            )
        elif protocol == "DoT":
            answer = await query.tls(q, ip, server_hostname=domain, timeout=4)
        else:
            answer, _ = await query.udp_with_fallback(q, ip, timeout=4)
        rr = answer.resolve_chaining().answer
        if not rr:
            raise LookupError(host)
        return rr[0].address
