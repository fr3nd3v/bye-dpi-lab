import os

import pytest
from fastapi.testclient import TestClient

from lab.api import app
from lab.models import Options
from lab.process import inspect, proxy
from lab.rules import BASE, FLAGS, canonical, catalog
from lab.scheduler import Scheduler
from lab.score import summarize
from lab.store import Store


def test_catalog():
    assert len({canonical(line) for line in BASE}) == 24
    assert catalog(["--tlsrec"]) == [
        line for line in BASE if line.startswith("--tlsrec ")
    ]
    assert catalog([]) == []


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("BYEDPI_PATH"), reason="requires local ByeDPI")
async def test_ready_profiles():
    info = await inspect()
    assert catalog(info["flags"]) == list(BASE)
    for line in BASE:
        async with proxy(line, info["flags"]) as port:
            assert port > 0


def test_screen_first(monkeypatch, tmp_path):
    runner = Scheduler(Store(tmp_path / "lab.sqlite"))
    runner.info = {"flags": FLAGS, "error": None}
    monkeypatch.setattr(runner, "launch", lambda: None)
    runner.startup()
    s = runner.state
    snap = runner.snapshot()
    assert len(snap["pending"]) == 48
    assert [r["args"] for r in snap["pending"][:24]] == list(BASE)
    assert all(r["screen"] for r in s["queue"])
    rows = [
        dict(r, access=True, time=0, play=None, latency=i + 1, dns_stats=[], mbps=None)
        for i, r in enumerate(s["queue"])
        if r["args"]
    ]
    s.update(rows=rows, queue=[])
    assert runner.advance(Options())
    finals = [r for r in s["queue"] if r["phase"] == "final"]
    assert [r["args"] for r in finals] == list(BASE[:3]) * 3
    assert not any(r.get("screen") for r in finals)
    results = [
        dict(
            r,
            time=1,
            access=True,
            play=(r["args"] == BASE[1]),
            mbps=1,
            latency=30,
            dns_stats=[],
        )
        for r in finals
    ]
    ranking = summarize(rows + results, Options().weights)
    assert ranking[0]["verified"] and ranking[0]["args"] == BASE[1]
    assert ranking[0]["rate"] == 100 and ranking[0]["video_tests"] == 3
    assert not any(r["verified"] for r in ranking[1:])
    assert ranking[-1]["rate"] == 0


def test_reject_unsafe_selection(monkeypatch, tmp_path):
    monkeypatch.setenv("LAB_DB", str(tmp_path / "db.sqlite"))
    base = "http://127.0.0.1:8765"
    headers = {"origin": base, "x-lab": "1"}
    with TestClient(app, base_url=base) as client:
        assert client.get("/api/state").json()["profiles"] == list(BASE)
        app.state.lab.info = {"flags": FLAGS, "error": None}
        for data in [
            {"args": "--port 8080"},
            {"args": BASE[0], "dns": "127.0.0.1"},
            {"args": BASE[0], "url": "http://localhost"},
        ]:
            assert client.post(
                "/api/apply", json=data, headers=headers
            ).status_code in (400, 422)
        assert client.post("/api/apply", json={"args": BASE[0]}).status_code == 403
        assert client.get("/api/state").json()["active"] is None
