import asyncio
import time
from statistics import mean
import psutil
from .models import Options
from .rules import BASE, canonical
from .probe import measure
from .score import summarize
from .search import generate, job
from .transport import Limit, Budget
from .video import Browser, Challenge


def rankings(state):
    return summarize(state["rows"], state["options"]["weights"])


class Scheduler:
    def __init__(self, db):
        self.db = db
        self.task = None
        self.revision = 0
        self.state = None
        self.info = {}
        self.next_launch = 0
        self.live = {}
        history = db.history()
        if history:
            self.state = db.read(history[0]["id"])
            if self.state["status"] == "running":
                self.state["status"] = "paused"
                self.save("Recovered unfinished session", "WARNING")

    def save(self, message, level="INFO", row=None, generation=None):
        s = self.state
        event = dict(time=time.time(), level=level, message=message)
        s["events"].append(event)
        if row:
            s["rows"].append(row)
        if generation:
            s["trend"].append(generation)
        self.db.save(
            s["id"],
            {k: v for k, v in s.items() if k not in ("id", "rows", "events", "trend")},
            row,
            generation,
            event,
        )
        self.revision += 1

    def snapshot(self, sid=None):
        s = self.db.read(sid) if sid else self.state
        if not s:
            return None
        return dict(
            s,
            queue=len(s["queue"]),
            ranking=rankings(s),
            live=[] if sid else list(self.live.values()),
            pending=[
                {"args": j["args"], "dns": j["dns"]} for j in s["queue"] if j["args"]
            ],
        )

    def startup(self):
        # Never resume a challenge, an interrupted job or a manual pause unattended.
        if self.state and self.state["status"] in ("paused", "running"):
            return
        options = Options(**(self.db.preferences() or {}))
        if self.info["error"]:
            # Keep diagnostics usable if the engine was quarantined or removed.
            options.mode = "DNS"
            options.repeats = 1
        else:
            options.mode = "Quick"
            options.count = min(options.count, len(BASE) * min(2, len(options.dns)))
            options.workers = min(2, options.workers)
            options.repeats = min(options.repeats, 2)
            options.budget = min(options.budget, 200)
            options.initial = options.initial[: options.count]
        self.start(options)

    def start(self, opt):
        if (
            self.task
            and not self.task.done()
            or self.state
            and self.state["status"] in ("running", "paused")
        ):
            raise ValueError("Finish or cancel the current session")
        if opt.mode != "DNS":
            if self.info["error"]:
                raise ValueError(self.info["error"])
            opt.initial = [canonical(line, self.info["flags"]) for line in opt.initial]
        if opt.mode == "DNS":
            queue = [
                job("", dns, 0, "dns") for _ in range(opt.repeats) for dns in opt.dns
            ]
        elif opt.mode == "Quick":
            # Publish the entire queue before the first network call.
            queue = [job("", "System", 0, "control")]
            queue.extend(generate(opt, self.info["flags"], 1, [], set(), opt.count))
            for item in queue:
                item["screen"] = True
        else:
            queue = [job("", "System", 0, "control") for _ in range(2)]
        base = dict(
            options=opt.model_dump(),
            status="running",
            queue=queue,
            phase="scan" if opt.mode == "Quick" else queue[0]["phase"],
            generation=1 if opt.mode == "Quick" else 0,
            used=0,
            elapsed=0,
            started=time.time(),
            reason="",
        )
        sid = self.db.create(base)
        self.state = self.db.read(sid)
        self.db.clean(opt.days, sid)
        self.save("Session started")
        self.launch()

    def launch(self):
        self.task = asyncio.create_task(self.run())

    async def command(self, action):
        s = self.state
        if not s or s["status"] not in ("running", "paused"):
            raise ValueError("No active session")
        if action == "resume":
            if s["status"] != "paused" or self.task and not self.task.done():
                raise ValueError("Session is running")
            if s["used"] >= s["options"]["budget"] * 1000000:
                raise ValueError("Traffic limit. Start a new session.")
            if s["options"]["mode"] != "DNS" and self.info["error"]:
                raise ValueError(self.info["error"])
            s.update(status="running", reason="")
            self.save("Session resumed")
            self.launch()
            return
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        s["status"] = "paused" if action == "pause" else "cancelled"
        self.save(s["status"])

    def advance(self, opt):
        s = self.state
        if s["phase"] in ("dns", "final"):
            return False
        g = s["generation"]
        rows = [r for r in s["rows"] if r["phase"] == "scan"]
        ranked = summarize(rows, opt.weights)
        if g and not ranked:
            return False
        if g and len(s["trend"]) < g:
            recent = sorted(
                [r for r in rows if r["generation"] == g], key=lambda r: r["time"]
            )
            scores = summarize(recent, opt.weights)
            trend = dict(
                generation=g,
                best=scores[0]["score"],
                avg=round(mean(r["score"] for r in scores), 2),
                args=scores[0]["args"],
                dns=scores[0]["dns"],
                mutations=[r["args"] for r in recent if r["source"] == "mutation"],
            )
            self.save(f"Generation {g} complete", generation=trend)
        batch = min(opt.population, opt.count - len(rows))
        if opt.mode in ("Quick", "Manual"):
            batch = opt.count - len(rows) if not g else 0
        if opt.mode == "Continuous":
            batch = opt.population
        if g and opt.mode != "Continuous":
            best = [r["best"] for r in s["trend"]]
            if (
                g >= opt.generations
                or (
                    len(best) > opt.patience
                    and max(best[-opt.patience :]) <= max(best[: -opt.patience])
                )
                or (ranked[0]["score"] >= opt.target and ranked[0]["play"])
            ):
                batch = 0
        if batch > 0:
            queue = generate(
                opt,
                self.info["flags"],
                g + 1,
                ranked,
                {(r["args"], r["dns"]) for r in rows},
                batch,
            )
            if any(j["source"] != "elite" for j in queue):
                s.update(queue=queue, generation=g + 1, phase="scan")
                self.save(f"Generation {g + 1}, queue {len(queue)}", "DEBUG")
                return True
        quick = any(row.get("screen") for row in rows)
        if quick and opt.depth == "tls":
            return False
        finalists = []
        for r in ranked:
            if not r["access_rate"] or (
                not quick and opt.depth == "video" and not r["rate"]
            ):
                continue
            if any(f["args"] == r["args"] for f in finalists):
                continue
            finalists.append(r)
            if len(finalists) == 3:
                break
        if not finalists:
            return False
        # The preliminary HTTPS pass is never counted as a video attempt.
        final = [
            job(r["args"], r["dns"], g, "final", "repeat")
            for _ in range(opt.repeats + int(quick))
            for r in finalists
        ]
        if quick:
            final.insert(len(finalists), job("", "System", g, "control"))
        final.append(job("", "System", g, "control"))
        s.update(phase="final", queue=final)
        self.save("Sequential verification")
        return True

    async def run(self):
        s = self.state
        opt = Options(**s["options"])
        budget = Budget(opt.budget, s["used"])
        pool = Browser()
        started = time.monotonic()
        elapsed = s["elapsed"]

        def sync():
            s.update(
                used=budget.used, elapsed=round(elapsed + time.monotonic() - started, 2)
            )

        lock = asyncio.Lock()

        async def test(j):
            key = id(j)

            def progress(data):
                self.live[key] = data
                self.revision += 1

            for attempt in range(opt.retries + 1):
                async with lock:
                    await asyncio.sleep(max(0, self.next_launch - time.monotonic()))
                    self.next_launch = time.monotonic() + opt.delay
                if (
                    psutil.cpu_percent() > opt.cpu
                    or psutil.virtual_memory().percent > opt.ram
                ):
                    raise Challenge("Resource limit (CPU/RAM)")
                try:
                    async with asyncio.timeout(opt.timeout + 80):
                        result = await measure(
                            j, opt, self.info["flags"], budget, pool, progress
                        )
                except TimeoutError:
                    result = dict(
                        j,
                        time=time.time(),
                        access=None,
                        play=None,
                        mbps=None,
                        latency=None,
                        dns_stats=[],
                        error="Test timeout",
                    )
                if not result.get("error"):
                    break
                if attempt < opt.retries:
                    await asyncio.sleep(opt.delay * (attempt + 1))
            self.live.pop(key, None)
            result["attempts"] = attempt + 1
            s["queue"].remove(j)
            if (
                j.get("screen")
                and j["args"]
                and result.get("dns_stats")
                and not any(x["ok"] for x in result["dns_stats"])
            ):
                failures = [
                    r
                    for r in s["rows"]
                    if r.get("screen") and r["args"] and r["dns"] == j["dns"]
                ]
                if (
                    failures
                    and failures[-1]["dns_stats"]
                    and not any(x["ok"] for x in failures[-1]["dns_stats"])
                ):
                    # No profile can change a failed lookup performed before SOCKS.
                    s["queue"] = [
                        other
                        for other in s["queue"]
                        if other["dns"] != j["dns"] or id(other) in pending
                    ]
                    self.save(
                        f"DNS unavailable: {j['dns']}. Skipping remaining pairs with this resolver.",
                        "WARNING",
                    )
            sync()
            self.save(
                f"{j['args'] or j['phase']} / {j['dns']} · "
                + result.get("error", "OK"),
                "ERROR" if result.get("error") else "SUCCESS",
                row=result,
            )

        try:
            while s["queue"] or self.advance(opt):
                count = opt.workers if s["phase"] == "scan" else 1
                batch_jobs = s["queue"][:count]
                pending = {id(j) for j in batch_jobs}
                jobs = [asyncio.create_task(test(j)) for j in batch_jobs]
                try:
                    await asyncio.gather(*jobs)
                finally:
                    for t in jobs:
                        if not t.done():
                            t.cancel()
                    await asyncio.gather(*jobs, return_exceptions=True)
            s["status"] = "done"
        except Limit as e:
            s.update(status="limited", reason=str(e))
        except Challenge as e:
            s.update(status="paused", reason=str(e))
        except Exception as e:
            s.update(status="paused", reason=f"{type(e).__name__}: {str(e)[:200]}")
        finally:
            self.live.clear()
            sync()
            try:
                await pool.close()
            finally:
                self.save(
                    s["reason"] or s["status"], "WARNING" if s["reason"] else "INFO"
                )
