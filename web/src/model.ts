export type T = (ru: string, en: string) => string;
export interface Options {
  mode: string;
  dns: string[];
  initial: string[];
  depth: string;
  seed: number;
  population: number;
  workers: number;
  count: number;
  timeout: number;
  budget: number;
  repeats: number;
  video: string;
  weights: number[];
  ipv6: boolean;
  minimum: number;
  maximum: number;
  generations: number;
  mutation: number;
  elite: number;
  patience: number;
  complexity: number;
  target: number;
  cpu: number;
  ram: number;
  days: number;
  delay: number;
  retries: number;
}
export interface Row {
  reachable?: number;
  current?: string | null;
  cdn?: string[];
  sites?: Record<
    string,
    { http?: number; error?: string; verified?: boolean; tls_ms?: number }
  >;
  dns_stats?: { host: string; ms: number; ok: boolean; error?: string }[];
  args: string;
  dns: string;
  score: number;
  mbps: number | null;
  median: number | null;
  latency: number | null;
  verified: boolean;
  tests: number;
  comparison?: { delta: number; outside: boolean } | null;
  rate: number | null;
  stability: number | null;
  errors: number;
  confidence: number;
  time: number;
  access_rate: number;
  play: boolean | null;
  dns_ms: number | null;
  dns_success: number | null;
  dns_errors: number;
  phase: string;
  error?: string;
  generation: number;
  access: boolean | null;
}
export interface Event {
  time: number;
  level: string;
  message: string;
}
export interface Session {
  id: number;
  status: string;
  phase: string;
  options: Options;
  rows: Row[];
  ranking: Row[];
  live: Row[];
  pending: { args: string; dns: string }[];
  events: Event[];
  generation: number;
  queue: number;
  reason: string;
  used: number;
  elapsed: number;
  trend: {
    generation: number;
    best: number;
    avg: number;
    args: string;
    dns: string;
    mutations: string[];
  }[];
}
export interface State {
  profiles: string[];
  active: { args: string; dns: string; ipv6: boolean } | null;
  apply_error: string | null;
  hosts: string[];
  can_exit: boolean;
  session: Session | null;
  settings: Options;
  servers: string[];
  engine: {
    version: string | null;
    bundled: boolean;
    error: string | null;
    flags: string[];
    path: string;
  };
  history: { id: number; mode: string; updated: number; status: string }[];
}
export async function api<T>(url: string, body?: unknown): Promise<T> {
  const res = await fetch(
    "/api/" + url,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Lab": "1" },
          body: JSON.stringify(body),
        },
  );
  const val = await res.json();
  if (!res.ok)
    throw Error(
      Array.isArray(val.detail)
        ? val.detail
            .map(
              (e: { loc: string[]; msg: string }) =>
                e.loc.slice(1).join(".") + " " + e.msg,
            )
            .join(", ")
        : val.detail,
    );
  return val;
}
export function parse(text: string): string[] {
  const raw = text.replace(/^\uFEFF/, "").trim();
  if (raw.startsWith("[")) {
    const data = JSON.parse(raw);
    return data
      .map((r: string | Row) => (typeof r === "string" ? r : r.args))
      .filter(Boolean);
  }
  const lines = raw
    .split(/\r?\n/)
    .map((x) => x.trim())
    .filter(Boolean);
  if (lines[0]?.startsWith("args,"))
    return lines
      .slice(1)
      .map((l) => l.split(",")[0].replaceAll('"', ""))
      .filter(Boolean);
  return lines;
}
export function csv(rows: Row[]) {
  const keys = [
    "args",
    "dns",
    "score",
    "mbps",
    "median",
    "latency",
    "stability",
    "tests",
    "rate",
    "verified",
    "time",
    "dns_ms",
    "dns_success",
  ] as const;
  return [
    keys.join(","),
    ...rows.map((r) =>
      keys
        .map((k) => '"' + String(r[k] ?? "").replaceAll('"', '""') + '"')
        .join(","),
    ),
  ].join("\r\n");
}
export function save(text: string, ext: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([text], { type: "text/plain;charset=utf-8" }),
  );
  link.download = "byedpi-lab." + ext;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
}
export const stamp = (n: number) => new Date(n * 1000).toLocaleTimeString();
export const date = (n: number) => new Date(n * 1000).toLocaleString();
export const num = (n: number | null | undefined, unit = "") =>
  n == null ? "—" : n + unit;
