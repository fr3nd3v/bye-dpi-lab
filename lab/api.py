import asyncio
import os
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .active import Player, Selection
from .models import SERVERS, Options
from .process import ROOT, binary, inspect
from .resolver import HOSTS as TARGETS
from .rules import FLAGS, canonical, catalog
from .scheduler import Scheduler
from .search import generate
from .store import Store

HOSTS = {"127.0.0.1:8765", "localhost:8765"}


def trusted(headers, write=False):
    host = headers.get("host")
    origin = headers.get("origin")
    return host in HOSTS and (
        origin == f"http://{host}" or (not write and origin is None)
    )


@asynccontextmanager
async def lifespan(app):
    db = Store(os.environ.get("LAB_DB", ROOT / "data" / "lab.sqlite"))
    lab = app.state.lab = Scheduler(db)
    app.state.commands = asyncio.Lock()
    lab.info = await inspect()
    app.state.player = Player(lab)
    try:
        yield
    finally:
        if lab.state and lab.state["status"] == "running":
            await lab.command("pause")
        await app.state.player.stop()
        db.engine.dispose()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)


@app.middleware("http")
async def local(request: Request, call_next):
    write = request.method != "GET"
    if (
        not trusted(request.headers, write)
        or write
        and request.headers.get("x-lab") != "1"
    ):
        return JSONResponse({"detail": "Local requests only"}, 403)
    if write:
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or int(size) > 256000:
            return JSONResponse({"detail": "Invalid request size"}, 413)
    response = await call_next(request)
    response.headers.update(
        {
            "X-Frame-Options": "DENY",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self' ws://127.0.0.1:8765 ws://localhost:8765; frame-ancestors 'none'",
        }
    )
    return response


@app.exception_handler(ValueError)
async def bad(request, exc):
    return JSONResponse({"detail": str(exc)}, 400)


@app.get("/api/health")
async def health():
    return {"app": "ByeDPI Lab"}


@app.post("/api/exit")
async def exit_app():
    server = getattr(app.state, "server", None)
    if server is None:
        raise ValueError("Launch via run.py to use this action")
    server.should_exit = True
    return {"ok": True}


@app.get("/api/state")
async def state(sid: int | None = None):
    lab = app.state.lab
    return dict(
        session=lab.snapshot(sid),
        hosts=TARGETS,
        profiles=catalog(lab.info["flags"] or FLAGS),
        active=app.state.player.active,
        apply_error=app.state.player.error,
        can_exit=hasattr(app.state, "server"),
        history=lab.db.history(),
        engine=dict(
            lab.info,
            path=str(binary()),
            bundled=(ROOT / "licenses/ByeDPI-LICENSE.txt").is_file(),
        ),
        settings=lab.db.preferences() or Options().model_dump(),
        servers=SERVERS,
        revision=lab.revision,
    )


@app.post("/api/apply")
async def apply_profile(profile: Selection):
    return await app.state.player.apply(profile)


@app.post("/api/disconnect")
async def disconnect():
    await app.state.player.stop()
    return {"ok": True}


@app.post("/api/start")
async def start(opt: Options):
    async with app.state.commands:
        app.state.lab.start(opt)
    return {"id": app.state.lab.state["id"]}


@app.post("/api/control/{action}")
async def control(action: Literal["pause", "resume", "cancel"]):
    async with app.state.commands:
        await app.state.lab.command(action)
    return {"ok": True}


@app.post("/api/settings")
async def settings(opt: Options):
    lab = app.state.lab
    for line in opt.initial:
        canonical(line)
    lab.db.preferences(opt.model_dump())
    lab.revision += 1
    return opt


@app.post("/api/refresh")
async def refresh():
    async with app.state.commands:
        lab = app.state.lab
        lab.info = await inspect()
        lab.revision += 1
        return lab.info


class Lines(BaseModel):
    lines: list[str] = Field(min_length=1, max_length=1000)


@app.post("/api/validate")
async def validate(value: Lines):
    return list(
        dict.fromkeys(
            canonical(line, app.state.lab.info["flags"] or FLAGS)
            for line in value.lines
        )
    )


@app.post("/api/generate")
async def preview(opt: Options):
    return list(
        dict.fromkeys(
            j["args"]
            for j in generate(
                opt,
                app.state.lab.info["flags"] or FLAGS,
                1,
                [],
                set(),
                min(opt.count, 100),
            )
        )
    )


@app.websocket("/ws")
async def ws(socket: WebSocket):
    if not trusted(socket.headers, True):
        await socket.close(code=1008)
        return
    await socket.accept()
    last = -1
    try:
        while True:
            lab = app.state.lab
            if last != lab.revision:
                last = lab.revision
                await socket.send_json(
                    {
                        "revision": last,
                        "event": lab.state["events"][-1]
                        if lab.state and lab.state["events"]
                        else None,
                    }
                )
            try:
                await asyncio.wait_for(socket.receive_text(), 1)
            except TimeoutError:
                pass
    except (WebSocketDisconnect, RuntimeError):
        pass


if (ROOT / "web/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True))
