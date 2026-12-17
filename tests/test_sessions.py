import pytest
from fastapi.testclient import TestClient
from lab.api import app
from lab.models import Options
from lab.rules import FLAGS
from lab.scheduler import Scheduler
from lab.search import generate
from lab.store import Store
from lab.video import Challenge


@pytest.mark.parametrize("mode", ["Quick", "Random", "Genetic", "Smart", "Continuous"])
def test_search(mode):
    opt = Options(mode=mode)
    a = generate(opt, FLAGS, 1, [], set(), 6)
    assert a == generate(opt, FLAGS, 1, [], set(), 6)
    keys = {(j["args"], j["dns"]) for j in a}
    assert len(keys) == 6
    next_batch = generate(opt, FLAGS, 2, [dict(j, score=55) for j in a], keys.copy(), 6)
    assert all(
        (j["args"], j["dns"]) not in keys or j["source"] == "elite" for j in next_batch
    )


def test_api(tmp_path, monkeypatch):
    monkeypatch.setenv("LAB_DB", str(tmp_path / "lab.sqlite"))
    base = "http://127.0.0.1:8765"
    headers = {"origin": base, "x-lab": "1"}
    with TestClient(app, base_url=base) as c:
        assert c.get("/api/state", headers={"host": "bad"}).status_code == 403
        assert c.post("/api/start", json={}).status_code == 403
        assert (
            c.post(
                "/api/start", headers=dict(headers, origin="https://bad.test"), json={}
            ).status_code
            == 403
        )
        assert (
            c.post(
                "/api/validate", headers=headers, json={"lines": ["--shell bad"]}
            ).status_code
            == 400
        )
        assert (
            c.post("/api/settings", headers=headers, json={"workers": 10}).status_code
            == 422
        )
        assert c.post(
            "/api/validate", headers=headers, json={"lines": ["-s 1"]}
        ).json() == ["--split 1"]
        with c.websocket_connect("ws://127.0.0.1:8765/ws", headers=headers) as ws:
            assert ws.receive_json()["revision"] == 0


@pytest.mark.asyncio
async def test_resume(monkeypatch, tmp_path):
    async def blocked(*args):
        raise Challenge("429")

    monkeypatch.setattr("lab.scheduler.measure", blocked)
    db = Store(tmp_path / "test.sqlite")
    runner = Scheduler(db)
    runner.info = dict(error=None, flags=FLAGS)
    runner.start(Options(count=1, repeats=1, cpu=100, ram=100))
    await runner.task
    assert runner.state["status"] == "paused" and runner.state["reason"] == "429"
    db.save(1, dict(runner.state, status="running"))
    recovered = Scheduler(db)
    recovered.info = runner.info
    assert recovered.state["status"] == "paused"

    async def measure(job, *args):
        return dict(
            job,
            time=1,
            access=True,
            play=None if job.get("screen") else True,
            latency=15,
            mbps=2,
            dns_stats=[],
        )

    async def fast(*args):
        pass

    monkeypatch.setattr("lab.scheduler.measure", measure)
    monkeypatch.setattr("lab.scheduler.asyncio.sleep", fast)
    await recovered.command("resume")
    await recovered.task
    assert recovered.state["status"] == "done"
    assert len(db.read(1)["rows"]) == 6
    assert len(db.read(1)["trend"]) == 1
