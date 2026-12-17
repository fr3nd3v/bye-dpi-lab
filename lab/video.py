import os
import time
import asyncio
from urllib.parse import urlsplit
from playwright.async_api import async_playwright, TimeoutError as BrowserTimeout
from .transport import gateway, Limit


class Challenge(Exception):
    pass


class Browser:
    """One browser per session, a new isolated context per candidate."""

    def __init__(self):
        self.lock = asyncio.Lock()
        self.runtime = self.browser = None

    async def open(self):
        async with self.lock:
            if not self.runtime:
                self.runtime = await async_playwright().start()
            if not self.browser or not self.browser.is_connected():
                self.browser = await self.runtime.chromium.launch(
                    executable_path=os.getenv("LAB_CHROMIUM")
                    or self.runtime.chromium.executable_path,
                    args=[
                        "--disable-quic",
                        "--disable-background-networking",
                        "--disable-features=DnsOverHttps",
                        "--autoplay-policy=no-user-gesture-required",
                        "--proxy-bypass-list=<-loopback>",
                    ],
                )
            return self.browser

    async def close(self):
        try:
            if self.browser:
                await self.browser.close()
        finally:
            if self.runtime:
                await self.runtime.stop()


async def playback(pool, resolver, port, budget, opt, data):
    errors = data["tunnel_errors"] = []
    async with gateway(resolver, port, budget, errors) as url:
        browser = await pool.open()
        ctx = await browser.new_context(
            proxy={"server": url, "bypass": "<-loopback>"}, service_workers="block"
        )
        try:
            page = await ctx.new_page()
            cdp = await ctx.new_cdp_session(page)
            await cdp.send("Network.enable")
            segments = set()
            protocols = set()
            cdns = set()
            blocked = asyncio.Event()
            data.update(
                segments=0,
                media_bytes=0,
                stalls=0,
                failed_requests=0,
                player=False,
                progress=0,
                quic=False,
                play=False,
            )

            def response(event):
                resp = event["response"]
                uri = urlsplit(resp["url"])
                host = uri.hostname or ""
                if (
                    resp["status"] in (401, 429)
                    or "/sorry/" in uri.path
                    or (
                        event.get("type") == "Document"
                        and host.startswith(("accounts.google.", "consent."))
                    )
                ):
                    blocked.set()
                if (
                    host.endswith(".googlevideo.com")
                    and "/videoplayback" in uri.path
                    and resp["status"] in (200, 206)
                ):
                    if "video/" in resp["mimeType"] or "mime=video" in uri.query:
                        segments.add(event["requestId"])
                        cdns.add(host)
                        protocols.add(resp.get("protocol", "unknown"))

            def chunk(event):
                if event["requestId"] in segments:
                    data["media_bytes"] += event["dataLength"]
                    data["segments"] = len(segments)

            cdp.on("Network.responseReceived", response)
            cdp.on("Network.dataReceived", chunk)
            page.on(
                "requestfailed",
                lambda _: data.update(failed_requests=data["failed_requests"] + 1),
            )
            await page.add_init_script("""window.__stalls=0;
              document.addEventListener('waiting',e=>{if(e.target.currentTime>0) window.__stalls++},true)""")
            first_time = None
            started = time.monotonic()
            try:
                await page.goto(
                    "https://www.youtube.com/watch?v=" + opt.video,
                    wait_until="domcontentloaded",
                    timeout=opt.timeout * 1000,
                )
                data["page_loaded"] = True
                while time.monotonic() - started < opt.timeout:
                    if (
                        blocked.is_set()
                        or await page.locator(
                            'iframe[src*="recaptcha"], #captcha-form, form[action*="consent"]'
                        ).count()
                    ):
                        raise Challenge("CAPTCHA / consent / authentication / 429")
                    if not budget.left:
                        raise Limit("Traffic limit")
                    state = await page.evaluate("""() => {
                      const v=document.querySelector('video');
                      const ad=document.querySelector('.ad-showing');
                      if(!v || ad) return null;
                      v.muted=true;
                      if(v.paused) v.play().catch(()=>{});
                      return [v.currentTime,v.readyState,window.__stalls,!!v.error,v.videoWidth]
                    }""")
                    if state:
                        current, ready, stalls, failed, width = state
                        data.update(
                            player=True, stalls=stalls, progress=round(current, 2)
                        )
                        if failed:
                            raise RuntimeError("Video playback error")
                        if ready >= 2 and width and current > 0:
                            if first_time is None or current < first_time:
                                first_time = current
                            data.setdefault(
                                "startup_ms", round(1000 * (time.monotonic() - started))
                            )
                            if (
                                current - first_time >= 3
                                and data["media_bytes"] > 0
                                and data["segments"] > 0
                            ):
                                data["play"] = True
                                break
                    await asyncio.sleep(0.4)
            except BrowserTimeout as e:
                raise TimeoutError("Video page timeout") from e
            finally:
                data.update(cdn=sorted(cdns), protocols=sorted(protocols))
                if data["media_bytes"]:
                    data["mbps"] = round(
                        data["media_bytes"] * 8 / 1e6 / (time.monotonic() - started), 3
                    )
                if blocked.is_set():
                    raise Challenge("Authentication / consent / 429")
            if not data["play"]:
                raise RuntimeError("No verified video playback")
        finally:
            await ctx.close()
