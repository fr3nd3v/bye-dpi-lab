"""A generation contains unique (argv, resolver) pairs. No network access."""

from random import Random
from .rules import METHODS, RECORD, BASE, canonical, digest


def job(line, dns, generation, phase="scan", source="random"):
    return dict(
        args=line,
        dns=dns,
        generation=generation,
        phase=phase,
        source=source,
        hash=digest(line) if line else "",
    )


def generate(opt, flags, generation, ranked, seen, size):
    rng = Random(opt.seed + generation)
    items = []
    methods = [m for m in METHODS if m in flags]
    positions = [
        str(n) + suffix
        for n in range(opt.minimum, opt.maximum + 1)
        for suffix in ("", "+s")
    ]

    def add(line, dns, origin):
        if len(items) >= size:
            return
        try:
            line = canonical(line, flags)
        except ValueError:
            return
        if (line, dns) in seen:
            return
        seen.add((line, dns))
        items.append(job(line, dns, generation, source=origin))

    if generation == 1:
        for line in opt.initial:
            for dns in opt.dns:
                add(line, dns, "import")
    if opt.mode == "Manual":
        return items
    if opt.mode == "Quick":
        # Test each strategy before spending the next round on another DNS.
        for dns in opt.dns:
            for line in BASE:
                if (
                    all(p in positions for p in line.split()[1::2])
                    and len(line.split()) <= 2 * opt.complexity
                ):
                    add(line, dns, "base")

    def random_line():
        parts = []
        if methods and (RECORD not in flags or rng.random() < 0.8):
            parts.append(rng.choice(methods) + " " + rng.choice(positions))
        if RECORD in flags and (
            not parts or opt.complexity > 1 and rng.random() < 0.55
        ):
            parts.append(RECORD + " " + rng.choice(positions))
        return " ".join(parts)

    def genes(line):
        tokens = line.split()
        return [
            " ".join(tokens[:2]) if tokens[0] != RECORD else "",
            " ".join(tokens[-2:]) if tokens[-2] == RECORD else "",
        ]

    parents = ranked[: max(2, opt.population // 2)]
    if opt.mode == "Genetic":
        for row in ranked[: opt.elite]:
            if len(items) < size:
                items.append(job(row["args"], row["dns"], generation, source="elite"))
    for _ in range(size * 50):
        if len(items) >= size:
            break
        line = random_line()
        dns = rng.choice(opt.dns)
        origin = "random"
        if (
            parents
            and opt.mode in ("Genetic", "Smart", "Continuous")
            and rng.random() < 0.8
        ):
            parent = rng.choices(parents, weights=[p["score"] + 1 for p in parents])[0]
            a = genes(parent["args"])
            if opt.mode == "Genetic":
                b = genes(rng.choice(parents)["args"])
                line = " ".join([a[0], b[1]]).strip()
                dns = parent["dns"]
                origin = "crossover"
                if rng.random() < opt.mutation:
                    child = genes(line or random_line())
                    idx = rng.randrange(2)
                    child[idx] = genes(random_line())[idx]
                    line = " ".join(child).strip()
                    origin = "mutation"
            else:
                tokens = parent["args"].split()
                tokens[rng.randrange(1, len(tokens), 2)] = rng.choice(positions)
                line = " ".join(tokens)
                if rng.random() < 0.7:
                    dns = parent["dns"]
                origin = "adaptive"
        if len(line.split()) <= opt.complexity * 2:
            add(line, dns, origin)
    return items
