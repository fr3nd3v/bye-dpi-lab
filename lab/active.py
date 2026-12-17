"""One disposable YouTube window, independent of the measurement sessions."""

import asyncio
import os

from playwright.async_api import Error, async_playwright
from pydantic import BaseModel, ConfigDict, Field

from .models import Options
from .process import proxy
from .resolver import Resolver
from .rules import canonical
from .transport import gateway


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    args: str = Field(max_length=120)
    dns: str = "System"
    ipv6: bool = False


class Player:
    def __init__(self, lab):
        self.lab = lab
        self.task = None
        self.active = None
        self.error = None
        self.closed = asyncio.Event()
        self.lock = asyncio.Lock()

    async def stop(self):
        async with self.lock:
            await self._stop()

    async def _stop(self):
        self.closed.set()
        if self.task:
            await self.task
            self.task = None

    async def apply(self, selection):
        flags = self.lab.info["flags"]
        line = canonical(selection.args, flags)
        Options(dns=[selection.dns])
        profile = selection.model_dump()
        profile["args"] = line
        async with self.lock:
            if self.active == profile and not self.closed.is_set():
                return self.active
            await self._stop()
            self.closed.clear()
            self.error = None
            ready = asyncio.get_running_loop().create_future()
            self.task = asyncio.create_task(self._run(profile, flags, ready))
            return await asyncio.shield(ready)

    async def _run(self, profile, flags, ready):
        resolver = Resolver(profile["dns"], profile["ipv6"])
        try:
            async with (
                proxy(profile["args"], flags) as port,
                gateway(resolver, port, None, []) as url,
                async_playwright() as runtime,
            ):
                browser = await runtime.chromium.launch(
                    headless=False,
                    timeout=25000,
                    executable_path=os.getenv("LAB_CHROMIUM"),
                    chromium_sandbox=os.name == "nt",
                    proxy={"server": url, "bypass": "<-loopback>"},
                    args=[
                        "--disable-quic",
                        "--disable-background-networking",
                        "--disable-features=DnsOverHttps",
                        "--proxy-bypass-list=<-loopback>",
                    ],
                )
                try:
                    browser.on("disconnected", lambda _: self.closed.set())
                    context = await browser.new_context(service_workers="block")

                    def watch(page):
                        page.on(
                            "close",
                            lambda _: self.closed.set() if not context.pages else None,
                        )

                    context.on("page", watch)
                    page = await context.new_page()
                    self.active = profile
                    self.lab.revision += 1
                    ready.set_result(profile)
                    visit = asyncio.create_task(self._visit(page))
                    try:
                        await self.closed.wait()
                    finally:
                        visit.cancel()
                        await asyncio.gather(visit, return_exceptions=True)
                finally:
                    if browser.is_connected():
                        await browser.close()
        except Exception as exc:
            self.error = (str(exc) or type(exc).__name__).splitlines()[0][:240]
            if not ready.done():
                ready.set_exception(ValueError(self.error))
        finally:
            self.active = None
            self.lab.revision += 1

    async def _visit(self, page):
        try:
            response = await page.goto(
                "https://www.youtube.com/", wait_until="commit", timeout=20000
            )
            if response and response.status >= 400:
                self.error = f"HTTP {response.status}"
        except Error as exc:
            if not self.closed.is_set():
                self.error = str(exc).splitlines()[0][:180]
        self.lab.revision += 1
