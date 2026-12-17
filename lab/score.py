from statistics import mean, median
from collections import defaultdict


def summarize(rows, weights):
    groups = defaultdict(list)
    for r in rows:
        groups[(r["args"], r["dns"])].append(r)
    ranking = []
    for group in groups.values():
        last = group[-1]
        speeds = [r["mbps"] for r in group if r["mbps"] is not None]
        lats = [r["latency"] for r in group if r["latency"] is not None]
        n = len(group)
        access = sum(bool(r["access"]) for r in group) / n
        rate = sum(bool(r["play"]) and not r.get("error") for r in group) / n
        stability = sum(
            bool(r["play"]) and not r.get("stalls") and not r.get("error")
            for r in group
        ) / max(3, n)
        speed = mean(speeds) if speeds else None
        latency = mean(lats) if lats else None
        factors = [
            access,
            rate,
            min((speed or 0) / 10, 1),
            stability,
            max(0, 1 - latency / 1000) if latency is not None else 0,
        ]
        dns = [s for r in group for s in r["dns_stats"]]
        times = [s["ms"] for s in dns if s["ok"]]
        ranking.append(
            dict(
                last,
                score=round(sum(x * y for x, y in zip(factors, weights)), 2),
                tests=n,
                errors=sum(bool(r.get("error")) for r in group),
                rate=round(rate * 100, 1),
                verified=rate == 1 and n >= 3 and stability == 1,
                stability=round(stability * 100, 1),
                confidence=round(min(n / 5, 1) * 100),
                access_rate=round(access * 100),
                mbps=round(speed, 3) if speeds else None,
                median=round(median(speeds), 3) if speeds else None,
                latency=round(latency, 1) if lats else None,
                dns_ms=round(mean(times), 2) if times else None,
                dns_success=round(100 * len(times) / len(dns), 1) if dns else None,
                dns_errors=len(dns) - len(times),
            )
        )
    return sorted(ranking, key=lambda r: (r["verified"], r["score"]), reverse=True)
