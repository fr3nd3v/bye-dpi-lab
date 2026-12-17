import asyncio
import os
import pytest
from lab.process import proxy, inspect
from lab.rules import canonical, digest
from lab.transport import connect, Budget, Limit
from lab.models import Options
from lab.resolver import Resolver
from lab.score import summarize


@pytest.mark.parametrize(
    "line",
    [
        "--ip 0",
        "-s -1",
        "-s 3 ;test",
        "--split 1 --oob 4",
        "-d 0",
        "--tlsrec 5 --tlsrec 6",
        "--split 999",
        "-d 01",
    ],
)
def test_invalid(line):
    with pytest.raises(ValueError):
        canonical(line)


def test_identity():
    assert digest("-r 1+s -s 2") == digest("--split=2 --tlsrec 1+s")
    with pytest.raises(ValueError):
        canonical("-s 1", [])
    with pytest.raises(ValueError):
        Options(dns=["127.0.0.1"])
    b = Budget(1)
    with pytest.raises(Limit):
        b.charge(1000001)


def test_missing():
    r = dict(
        args="",
        dns="System",
        access=True,
        play=None,
        mbps=None,
        latency=0,
        dns_stats=[],
    )
    a = summarize([r] * 3, Options().weights)[0]
    assert not a["verified"] and a["mbps"] is None and a["score"] == 35
    r.update(play=True, mbps=0)
    assert summarize([r] * 3, Options().weights)[0]["verified"]


@pytest.mark.asyncio
async def test_numeric_only():
    seen = []

    async def socks(reader, writer):
        assert await reader.readexactly(3) == bytes([5, 1, 0])
        writer.write(bytes([5, 0]))
        seen.append(await reader.readexactly(10))
        writer.write(bytes([5, 0, 0, 1]) + bytes(6))
        writer.close()

    async with await asyncio.start_server(socks, "127.0.0.1", 0) as listener:
        _, w = await connect("1.2.3.4", listener.sockets[0].getsockname()[1])
        w.close()
    assert seen == [bytes([5, 1, 0, 1, 1, 2, 3, 4, 1, 187])]


@pytest.mark.asyncio
async def test_fail_closed(monkeypatch):
    async def fail(*a, **kw):
        raise TimeoutError()

    monkeypatch.setattr("lab.resolver.query.udp_with_fallback", fail)
    r = Resolver("Cloudflare")
    with pytest.raises(ConnectionError):
        await r.lookup("www.youtube.com")
    assert not r.stats[0]["ok"]


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("BYEDPI_PATH"), reason="requires trusted local ciadpi"
)
async def test_real_proxy():
    info = await inspect()
    async with proxy("-s 1", info["flags"]) as port:
        assert port > 0
    with pytest.raises(OSError):
        await asyncio.open_connection("127.0.0.1", port)


def test_control_variation():
    common = dict(access=True, play=True, dns="System", latency=20, dns_stats=[])
    rows = [dict(common, args="", phase="control", mbps=speed) for speed in [4, 6]]
    rows.extend(
        dict(common, args="-s 1", phase=phase, mbps=6)
        for phase in ["scan", "final", "final"]
    )
    pair = next(r for r in summarize(rows, Options().weights) if r["args"])
    assert pair["comparison"]["delta"] == 1 and not pair["comparison"]["outside"]
