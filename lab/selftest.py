"""Offline smoke check for the packaged app, including its actual child processes."""

from .process import ROOT, inspect, proxy
from .video import Browser
from .store import Store


async def verify():
    from .api import app

    if not app or not (ROOT / "web/dist/index.html").is_file():
        raise RuntimeError("Missing web application")
    db = Store(":memory:")
    db.engine.dispose()
    engine = await inspect()
    if engine["error"]:
        raise RuntimeError(engine["error"])
    async with proxy("--split 1", engine["flags"]):
        pool = Browser()
        try:
            browser = await pool.open()
            page = await browser.new_page()
            if await page.evaluate("6 * 7") != 42:
                raise RuntimeError("Chromium startup check failed")
        finally:
            await pool.close()
