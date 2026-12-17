"""Opt-in browser integration. All media and responses are local test fixtures."""

import os
import shutil
import subprocess
import pytest
from lab.models import Options
from lab.transport import Budget
from lab.video import Browser, playback, Challenge

pytestmark = pytest.mark.skipif(
    not os.getenv("LAB_E2E"), reason="enable local browser tests with LAB_E2E=1"
)


@pytest.mark.asyncio
async def test_video_fixture(tmp_path, monkeypatch):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg required")
    clip = tmp_path / "test.webm"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=128x72:rate=12",
            "-t",
            "5",
            "-c:v",
            "libvpx",
            str(clip),
        ],
        check=True,
    )
    pool = Browser()
    try:
        browser = await pool.open()
        create = browser.new_context
        challenge = False

        async def route(req):
            if challenge:
                await req.fulfill(status=429, body="Rate limited")
            elif "googlevideo.com" in req.request.url:
                await req.fulfill(path=clip, content_type="video/webm")
            else:
                await req.fulfill(
                    content_type="text/html",
                    body='<video autoplay muted src="https://test.googlevideo.com/videoplayback"></video>',
                )

        async def context(**kwargs):
            ctx = await create(**kwargs)
            await ctx.route("**/*", route)
            return ctx

        monkeypatch.setattr(browser, "new_context", context)
        data = {}
        await playback(pool, None, None, Budget(1), Options(timeout=8), data)
        assert data["play"] and data["progress"] >= 3 and data["media_bytes"] > 0
        challenge = True
        with pytest.raises(Challenge):
            await playback(pool, None, None, Budget(1), Options(timeout=4), {})
    finally:
        await pool.close()
