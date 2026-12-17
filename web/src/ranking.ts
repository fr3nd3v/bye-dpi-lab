import type { State, Row } from "./model";

export function eligible(r: Row) {
  return (
    !!r.args &&
    (r.verified ||
      (r.rate ?? 0) > 0 ||
      (r.rate == null && r.access_rate > 0 && !r.error))
  );
}

// The server ranks pairs. Show one row per command, retaining its winning DNS.
export function board(data: State) {
  const s = data.session;
  const pending = new Map<string, string>();
  const results = new Map<string, Row>();
  for (const item of s?.pending || [])
    if (!pending.has(item.args)) pending.set(item.args, item.dns);
  for (const r of s?.ranking || [])
    if (r.args && !results.has(r.args)) results.set(r.args, r);
  const running = new Set(s?.live.map((r) => r.args));
  const ordered = [...results.values()].filter(eligible).map((r) => r.args);
  const commands = new Set([
    ...ordered,
    ...data.profiles,
    ...pending.keys(),
    ...results.keys(),
  ]);
  return [...commands]
    .map((args) => {
      const result = results.get(args);
      const live = running.has(args);
      return {
        args,
        result,
        live,
        queued: pending.has(args),
        dns:
          result?.dns ??
          pending.get(args) ??
          (s?.options || data.settings).dns[0],
      };
    })
    .sort((a, b) => {
      const priority = (x: typeof a) =>
        x.result && eligible(x.result)
          ? 0
          : x.live
            ? 1
            : x.queued
              ? 2
              : x.result
                ? 3
                : 4;
      return priority(a) - priority(b);
    });
}
