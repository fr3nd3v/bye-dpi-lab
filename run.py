"""Use asyncio's default Proactor loop for Windows child processes."""

import asyncio
import sys
import webbrowser
import uvicorn
from sqlalchemy.exc import DatabaseError
from lab.api import app


async def main():
    config = uvicorn.Config(app, host="127.0.0.1", port=8765, access_log=False)
    server = uvicorn.Server(config)

    async def open_dashboard():
        while not server.started:
            await asyncio.sleep(0.2)
        print("ByeDPI Lab   http://127.0.0.1:8765   Ctrl+C to stop")
        if "--no-browser" not in sys.argv:
            await asyncio.to_thread(webbrowser.open, "http://127.0.0.1:8765")

    opener = asyncio.create_task(open_dashboard())
    try:
        await server.serve()
        if not server.started:
            raise SystemExit("Startup failed. Check the database, port and log above.")
    finally:
        opener.cancel()
        await asyncio.gather(opener, return_exceptions=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except DatabaseError as e:
        raise SystemExit("Back up data/lab.sqlite before recovery. " + str(e)) from e
