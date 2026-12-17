"""Portable launcher. Reserve localhost before touching the database or starting probes."""

import asyncio
import ctypes
import http.client
import json
import logging
import multiprocessing
import os
from pathlib import Path
import socket
import sys
import webbrowser

HOST = "127.0.0.1"
PORT = 8765
URL = f"http://{HOST}:{PORT}/"
FROZEN = getattr(sys, "frozen", False)


def bind():
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if os.name == "nt":
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        listener.bind((HOST, PORT))
        return listener
    except OSError:
        listener.close()
        raise


def existing():
    connection = http.client.HTTPConnection(HOST, PORT, timeout=1)
    try:
        connection.request("GET", "/api/health")
        response = connection.getresponse()
        return response.status == 200 and json.loads(response.read(256)) == {
            "app": "ByeDPI Lab"
        }
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def show_dashboard():
    if "--no-browser" not in sys.argv and not webbrowser.open(URL):
        if FROZEN:
            ctypes.windll.user32.MessageBoxW(
                None, f"Откройте {URL} в браузере.", "ByeDPI Lab", 64
            )


async def main():
    import uvicorn
    from lab.api import app

    try:
        listener = bind()
    except OSError as e:
        if await asyncio.to_thread(existing):
            await asyncio.to_thread(show_dashboard)
            return
        raise RuntimeError(f"Порт {PORT} занят другой программой.") from e

    with listener:
        config = uvicorn.Config(
            app,
            host=HOST,
            port=PORT,
            access_log=False,
            log_config=None,
            use_colors=False,
            ws="websockets-sansio",
        )
        server = uvicorn.Server(config)
        app.state.server = server
        task = asyncio.create_task(server.serve(sockets=[listener]))
        while not server.started and not task.done():
            await asyncio.sleep(0.05)
        if not server.started:
            await task
            raise RuntimeError(
                "Не удалось открыть сервер. Проверьте доступ к локальной базе."
            )
        if "--no-scan" not in sys.argv:
            app.state.lab.startup()
        if not FROZEN:
            print(f"ByeDPI Lab   {URL}   Ctrl+C to stop", flush=True)
        await asyncio.to_thread(show_dashboard)
        await task


def launch():
    if FROZEN:
        # Everything executable comes from the same package, including Chromium.
        for key in (
            "BYEDPI_PATH",
            "LAB_CHROMIUM",
            "PLAYWRIGHT_NODEJS_PATH",
            "NODE_OPTIONS",
        ):
            os.environ.pop(key, None)
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "0"
        folder = Path(os.environ["LOCALAPPDATA"]) / "ByeDPI Lab"
        folder.mkdir(exist_ok=True, parents=True)
        os.environ["LAB_DB"] = str(folder / "lab.sqlite")
        logging.basicConfig(
            filename=folder / "startup.log", encoding="utf-8", level=logging.WARNING
        )
        # Some libraries expect streams even in a windowed PyInstaller build.
        if sys.stderr is None:
            sys.stderr = open(os.devnull, "w")
        if sys.stdout is None:
            sys.stdout = open(os.devnull, "w")
    if "--self-test" in sys.argv:
        from lab.selftest import verify

        asyncio.run(verify())
    else:
        asyncio.run(main())


if __name__ == "__main__":
    multiprocessing.freeze_support()
    try:
        launch()
    except KeyboardInterrupt:
        pass
    except Exception as error:
        logging.exception("ByeDPI Lab startup failed")
        if FROZEN and "--no-browser" not in sys.argv and "--self-test" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(None, str(error), "ByeDPI Lab", 16)
        raise SystemExit(1) from error
