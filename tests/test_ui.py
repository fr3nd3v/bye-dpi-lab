"""Local end-to-end UI test with a temporary database and no outbound tests."""

import asyncio
import os
import pytest
import uvicorn
from playwright.async_api import async_playwright
from lab.api import app
from lab.process import ROOT


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("LAB_E2E"), reason="requires web build and Chromium")
async def test_ui(tmp_path, monkeypatch):
    assert (ROOT / "web/dist/index.html").exists()
    monkeypatch.setenv("LAB_DB", str(tmp_path / "lab.sqlite"))
    monkeypatch.setenv("BYEDPI_PATH", str(tmp_path / "missing"))
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=8765, ws="websockets-sansio")
    )
    task = asyncio.create_task(server.serve())
    try:
        async with asyncio.timeout(10):
            while not server.started:
                if task.done():
                    await task
                await asyncio.sleep(0.05)
        async with async_playwright() as runtime:
            browser = await runtime.chromium.launch(
                executable_path=os.getenv("LAB_CHROMIUM")
            )
            page = await browser.new_page(viewport={"width": 1366, "height": 920})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            await page.goto("http://127.0.0.1:8765")
            await page.context.grant_permissions(["clipboard-read", "clipboard-write"])
            await page.locator(".preset").first.wait_for()
            assert await page.locator(".preset").count() == 10
            await page.get_by_text("Все 24", exact=True).click()
            assert await page.locator(".preset").count() == 24
            first = page.locator(".preset").first
            assert await first.get_by_text("Применить").is_disabled()
            await first.get_by_text("Скопировать").click()
            await page.locator(".toast").wait_for()
            assert await page.evaluate("navigator.clipboard.readText()") == "--split 1"
            await page.locator(".toast").click()
            await page.locator(".nav").nth(2).click()
            await page.locator("textarea").fill("-s 1\n--split 1")
            await page.get_by_text("Проверить и применить").click()
            await page.locator(".toast").wait_for()
            assert await page.locator("textarea").input_value() == "--split 1"
            async with page.expect_download() as downloaded:
                await page.get_by_text("TXT", exact=True).click()
            assert (await (await downloaded.value).path()).read_text() == "--split 1"
            await page.set_viewport_size({"width": 390, "height": 844})
            for i in range(8):
                await page.locator(".mobile").click()
                await page.locator(".nav").nth(i).click()
                assert await page.evaluate("document.body.scrollWidth <= innerWidth")
            await page.get_by_text("RU", exact=True).click()
            assert await page.locator("h1").inner_text() == "Settings"
            assert not errors
            await browser.close()
    finally:
        server.should_exit = True
        await task
