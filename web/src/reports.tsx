import { useEffect, useRef, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Copy, ChevronLeft, ChevronRight } from "lucide-react";
import { Button as B } from "./components/ui/button";
import {
  csv,
  date,
  num,
  save,
  stamp,
  type Session,
  type T,
  type Row,
  type Event,
} from "./model";

export function Plot({
  s,
  t,
  dns = false,
}: {
  s: Session | null;
  t: T;
  dns?: boolean;
}) {
  const points = dns
    ? (s?.ranking || [])
        .filter((r) => r.dns_ms != null)
        .sort((a, b) => a.dns_ms! - b.dns_ms!)
    : s?.trend;
  if (!points?.length)
    return (
      <div className="empty">
        {t(
          "Здесь появятся результаты измерений",
          "Measurements will appear here",
        )}
      </div>
    );
  const axes = (
    <>
      <CartesianGrid vertical={false} stroke="var(--line)" />
      <XAxis
        dataKey={dns ? "dns" : "generation"}
        stroke="var(--muted)"
        tickLine={false}
      />
      <YAxis
        width={35}
        domain={[0, dns ? "auto" : 100]}
        tickLine={false}
        axisLine={false}
        stroke="var(--muted)"
      />
      <Tooltip
        contentStyle={{ background: "var(--card)", borderColor: "var(--line)" }}
      />
    </>
  );
  return (
    <ResponsiveContainer width="100%" height={215}>
      {dns ? (
        <BarChart data={points as Row[]}>
          {axes}
          <Bar
            radius={[4, 4, 0, 0]}
            maxBarSize={85}
            dataKey="dns_ms"
            fill="var(--accent)"
          />
        </BarChart>
      ) : (
        <AreaChart data={points as Session["trend"]}>
          {axes}
          <Area dataKey="avg" stroke="#978aff" fill="#978aff22" dot />
          <Area dataKey="best" stroke="var(--accent)" fill="#54e9b71a" dot />
        </AreaChart>
      )}
    </ResponsiveContainer>
  );
}
export function Logs({
  events,
  t,
  compact = false,
}: {
  events: Event[];
  t: T;
  compact?: boolean;
}) {
  const [q, setQ] = useState(""),
    [level, setLevel] = useState(""),
    [auto, setAuto] = useState(true);
  const ref = useRef<HTMLDivElement>(null);
  const filtered = events.filter(
    (e) =>
      e.message.toLowerCase().includes(q.toLowerCase()) &&
      e.level.includes(level),
  );
  useEffect(() => {
    if (auto && ref.current) ref.current.scrollTop = ref.current.scrollHeight;
  }, [filtered.length, auto]);
  return (
    <section>
      <h2>{t("Журнал событий", "Event log")}</h2>
      {!compact && (
        <div className="row mb-4">
          <input
            value={q}
            placeholder={t("Поиск", "Search")}
            onChange={(e) => setQ(e.target.value)}
          />
          <select value={level} onChange={(e) => setLevel(e.target.value)}>
            <option value="">{t("Все уровни", "All levels")}</option>
            {["INFO", "SUCCESS", "WARNING", "ERROR", "DEBUG"].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <label className="inline">
            <input
              type="checkbox"
              checked={auto}
              onChange={(e) => setAuto(e.target.checked)}
            />
            {t("Автопрокрутка", "Autoscroll")}
          </label>
          <B onClick={() => save(JSON.stringify(filtered, null, 2), "json")}>
            JSON
          </B>
        </div>
      )}
      <div className="log" ref={ref}>
        {(compact ? filtered.slice(-6) : filtered).map((e, i) => (
          <div key={i}>
            <span>{stamp(e.time)}</span> <b className={e.level}>{e.level}</b>{" "}
            {e.message}
          </div>
        ))}
        {!filtered.length && <p>{t("Записей пока нет", "No entries yet")}</p>}
      </div>
    </section>
  );
}
export function Results({
  s,
  t,
  notify,
  optimize,
  dns = false,
}: {
  s: Session;
  t: T;
  notify: (msg: string) => void;
  optimize: (lines: string[]) => void;
  dns?: boolean;
}) {
  const [q, setQ] = useState(""),
    [only, setOnly] = useState(false),
    [page, setPage] = useState(0),
    [sort, setSort] = useState<keyof Row>(dns ? "dns_ms" : "score"),
    [dir, setDir] = useState(dns ? 1 : -1),
    [chosen, pick] = useState<string[]>([]),
    [detail, show] = useState("");
  const key = (r: Row) => r.args + " / " + r.dns;
  const rows = s.ranking
    .filter(
      (r) =>
        (!only || r.verified) && key(r).toLowerCase().includes(q.toLowerCase()),
    )
    .sort((a, b) =>
      a[sort] == null
        ? 1
        : b[sort] == null
          ? -1
          : typeof a[sort] === "number" && typeof b[sort] === "number"
            ? dir * (Number(a[sort]) - Number(b[sort]))
            : dir *
              String(a[sort]).localeCompare(String(b[sort]), undefined, {
                numeric: true,
              }),
    );
  const selected = rows.filter((r) => chosen.includes(key(r)));
  const subset = selected.length ? selected : rows;
  const headers: Exclude<
    keyof Row,
    "comparison" | "cdn" | "sites" | "dns_stats"
  >[] = dns
    ? ["dns", "dns_ms", "dns_success", "dns_errors", "tests", "time"]
    : [
        "args",
        "dns",
        "score",
        "mbps",
        "latency",
        "stability",
        "access_rate",
        "rate",
        "tests",
        "verified",
        "time",
      ];
  const names = dns
    ? t(
        "DNS,Среднее мс,Успех %,Ошибки,Прогоны,Когда",
        "DNS,Mean ms,Success %,Errors,Runs,Time",
      )
    : t(
        "Профиль,DNS,Балл,Мбит/с,мс,Стаб. %,Сайт %,Видео %,Тесты,Статус,Когда",
        "Profile,DNS,Score,Mbps,ms,Stable %,Site %,Video %,Tests,Status,Time",
      );
  function table(data: Row[]) {
    return (
      <div className="overflow-auto">
        <table>
          <thead>
            <tr>
              <th></th>
              {headers.map((k, i) => (
                <th key={k}>
                  <button
                    onClick={() => {
                      setSort(k);
                      setDir(k === sort ? -dir : 1);
                    }}
                  >
                    {names.split(",")[i]}
                    {k === sort ? (dir > 0 ? " ↑" : " ↓") : ""}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.map((r) => (
              <tr key={key(r)}>
                <td>
                  <input
                    aria-label={key(r)}
                    type="checkbox"
                    checked={chosen.includes(key(r))}
                    onChange={(e) =>
                      pick(
                        e.target.checked
                          ? [...chosen, key(r)]
                          : chosen.filter((x) => x !== key(r)),
                      )
                    }
                  />
                </td>
                {headers.map((k) => (
                  <td key={k}>
                    {k === "args" || (dns && k === "dns") ? (
                      <button
                        className="accent"
                        onClick={() => show(detail === key(r) ? "" : key(r))}
                      >
                        {r[k] || t("Контроль", "Control")}
                      </button>
                    ) : k === "verified" ? (
                      r.verified ? (
                        t("Стабильно", "Stable")
                      ) : r.play ? (
                        t("Видео", "Playback")
                      ) : r.error ? (
                        t("Ошибка", "Error")
                      ) : (
                        t("Без видео", "Unverified")
                      )
                    ) : k === "time" ? (
                      date(r.time)
                    ) : k === "rate" && r.rate == null ? (
                      "—"
                    ) : (
                      (r[k] ?? "—")
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  return (
    <section>
      <div className="row mb-4">
        <input
          placeholder={t("Поиск по профилю или DNS", "Search profile or DNS")}
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(0);
          }}
        />
        {!dns && (
          <label className="inline">
            <input
              type="checkbox"
              checked={only}
              onChange={(e) => {
                setOnly(e.target.checked);
                setPage(0);
              }}
            />
            {t("Стабильные", "Stable")}
          </label>
        )}
        <B onClick={() => save(JSON.stringify(subset, null, 2), "json")}>
          JSON
        </B>
        <B onClick={() => save(csv(subset), "csv")}>CSV</B>
        <B
          onClick={() =>
            save(
              subset
                .map((r) => (dns ? r.dns : r.args))
                .filter(Boolean)
                .join("\n"),
              "txt",
            )
          }
        >
          TXT
        </B>
        {!dns && (
          <B
            disabled={!subset.some((r) => r.args)}
            onClick={() =>
              optimize(
                subset
                  .map((r) => r.args)
                  .filter(Boolean)
                  .slice(0, 20),
              )
            }
          >
            {t("Оптимизировать", "Optimize")}
          </B>
        )}
      </div>
      {selected.length > 1 && (
        <>
          <h2>{t("Сравнение", "Comparison")}</h2>
          {table(selected)}
        </>
      )}
      {table(rows.slice(page * 10, page * 10 + 10))}
      <div className="row mt-4">
        <B
          aria-label="Previous"
          size="sm"
          disabled={!page}
          onClick={() => setPage(page - 1)}
        >
          <ChevronLeft />
        </B>
        {page + 1} / {Math.max(1, Math.ceil(rows.length / 10))}
        <B
          aria-label="Next"
          size="sm"
          disabled={rows.length <= (page + 1) * 10}
          onClick={() => setPage(page + 1)}
        >
          <ChevronRight />
        </B>
      </div>
      {detail && (
        <>
          <h2 className="mt-4">{detail}</h2>
          {!dns && detail.split(" / ")[0] && (
            <B
              onClick={() =>
                navigator.clipboard
                  .writeText(detail.split(" / ")[0])
                  .then(() => notify(t("Скопировано", "Copied")))
                  .catch((e) => notify(String(e)))
              }
            >
              <Copy />
              CLI
            </B>
          )}
          <pre>
            {JSON.stringify(
              s.rows.filter((r) => key(r) === detail),
              null,
              2,
            )}
          </pre>
        </>
      )}
    </section>
  );
}
export function Optimization({ s, t }: { s: Session; t: T }) {
  const dist: Record<string, number> = {};
  for (const r of s.rows)
    if (r.args && r.play)
      for (const k of r.args.split(" ").filter((x) => x.startsWith("--")))
        dist[k] = (dist[k] || 0) + 1;
  return (
    <>
      <section>
        <h2>
          {t(
            "Лучший и средний балл по поколениям",
            "Best and average score by generation",
          )}
        </h2>
        <Plot s={s} t={t} />
      </section>
      <section>
        <h2>{t("Параметры с воспроизведением", "Flags with playback")}</h2>
        <code>
          {Object.entries(dist)
            .map(([k, v]) => k + " × " + v)
            .join("   ") || "—"}
        </code>
      </section>
      <section>
        <h2>{t("Поколения и мутации", "Generations and mutations")}</h2>
        {s.trend.map((g) => (
          <p key={g.generation}>
            #{g.generation} · {g.args} / {g.dns} · {g.best} / {g.avg}
            <br />
            {g.mutations.join(", ")}
          </p>
        ))}
      </section>
    </>
  );
}
