import pytest
from lab.models import Options
from lab.probe import measure
from lab.search import job
from lab.transport import Budget
from lab.resolver import HOSTS
from lab.scheduler import Scheduler
from lab.rules import FLAGS
from lab.store import Store
from lab.video import Challenge


@pytest.mark.asyncio
async def test_probe_keeps_going(monkeypatch):
    visits = []

    async def check(host, *args):
        visits.append(host)
        if host == HOSTS[0]:
            raise ConnectionRefusedError("offline")
        if host == HOSTS[2]:
            raise TimeoutError()
        return dict(http=200, tls_ms=35, verified=True)

    async def video(*args):
        pytest.fail("unavailable main page must skip playback")

    monkeypatch.setattr("lab.probe.check", check)
    monkeypatch.setattr("lab.probe.playback", video)
    updates = []
    data = await measure(
        job("", "System", 0),
        Options(),
        FLAGS,
        Budget(1),
        None,
        lambda r: updates.append(r["current"]),
    )
    assert visits == list(HOSTS) and list(data["sites"]) == visits
    assert updates == visits + [None]
    assert data["access"] is False and data["play"] is None
    assert (
        "error" in data["sites"][HOSTS[2]] and data["sites"][HOSTS[-1]]["http"] == 200
    )


@pytest.mark.asyncio
async def test_rate_limit_still_stops(monkeypatch):
    async def stop(*args):
        raise Challenge("429")

    monkeypatch.setattr("lab.probe.check", stop)
    with pytest.raises(Challenge):
        await measure(job("", "System", 0), Options(), FLAGS, Budget(1), None)


def test_once_per_launcher(tmp_path, monkeypatch):
    db = Store(tmp_path / "lab.sqlite")
    db.preferences(Options(mode="Continuous", workers=3, budget=50).model_dump())
    lab = Scheduler(db)
    lab.info = {"error": None, "flags": FLAGS}
    starts = []
    monkeypatch.setattr(lab, "launch", lambda: starts.append(1))
    lab.startup()
    lab.startup()
    assert lab.state["status"] == "running"
    assert (
        lab.state["options"]["mode"] == "Quick" and lab.state["options"]["budget"] == 50
    )
    assert len(starts) == 1 and len(db.history()) == 1
    recovered = Scheduler(db)
    recovered.startup()
    assert recovered.state["status"] == "paused" and len(db.history()) == 1


def test_missing_engine_starts_dns(tmp_path, monkeypatch):
    lab = Scheduler(Store(tmp_path / "lab.sqlite"))
    lab.info = {"error": "ciadpi missing", "flags": []}
    monkeypatch.setattr(lab, "launch", lambda: None)
    lab.startup()
    assert lab.state["phase"] == "dns"
