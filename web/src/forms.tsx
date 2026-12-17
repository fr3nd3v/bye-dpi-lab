import { useState } from "react";
import { Check, Play, Plus, RefreshCw, Save, Upload } from "lucide-react";
import { Button as B } from "./components/ui/button";
import { api, parse, save, type Options, type State, type T } from "./model";
type Props = {
  t: T;
  o: Options;
  data: State;
  change: (p: Partial<Options>) => void;
  start: (p?: Partial<Options>) => void;
  notify: (msg: string) => void;
  busy: boolean;
};
export function Controls({
  t,
  o,
  data,
  change,
  start,
  notify,
  busy,
  page,
  refresh,
}: Props & { page: number; refresh: () => void }) {
  const [custom, setCustom] = useState("");
  const [preset, setPreset] = useState(-1);
  const [method, setMethod] = useState("--split");
  const [offset, setOffset] = useState("1");
  const [record, setRecord] = useState("");
  const [text, setText] = useState(o.initial.join("\n") || "--split 1");
  const input = (
    key: keyof Options,
    ru: string,
    en: string,
    min = 1,
    max = 1000,
    step = 1,
  ) => (
    <label key={key}>
      {t(ru, en)}
      <input
        type="number"
        min={min}
        max={max}
        step={step}
        value={Number(o[key])}
        onChange={(e) => {
          setPreset(-1);
          change({ [key]: Number(e.target.value) });
        }}
      />
    </label>
  );
  const group = (title: string, body: React.ReactNode) => (
    <section>
      <h2>{title}</h2>
      <div className="fields">{body}</div>
    </section>
  );
  const submit = async (fn: () => Promise<void>) => {
    try {
      await fn();
    } catch (e) {
      notify(String(e));
    }
  };
  const dns = (
    <section>
      <h2>{t("Серверы DNS", "DNS servers")}</h2>
      <div className="flex flex-wrap gap-2">
        {[...new Set([...data.servers, ...o.dns])].map((d) => (
          <button
            key={d}
            className={"chip " + (o.dns.includes(d) ? "selected" : "")}
            onClick={() =>
              change({
                dns: o.dns.includes(d)
                  ? o.dns.filter((x) => x !== d)
                  : [...o.dns, d],
              })
            }
          >
            {o.dns.includes(d) && <Check />}
            {d}
          </button>
        ))}
      </div>
      <div className="row mt-5">
        <input
          placeholder={t("Публичный IP сервера", "Public DNS IP")}
          value={custom}
          onChange={(e) => setCustom(e.target.value)}
        />
        <B
          disabled={!custom.trim()}
          onClick={() => {
            change({ dns: [...new Set([...o.dns, custom.trim()])] });
            setCustom("");
          }}
        >
          <Plus />
          DNS
        </B>
        <label className="inline">
          <input
            type="checkbox"
            checked={o.ipv6}
            onChange={(e) => change({ ipv6: e.target.checked })}
          />
          IPv6 (AAAA)
        </label>
      </div>
    </section>
  );
  const presets: Partial<Options>[] = [
    { mode: "Quick", count: 24, depth: "tls", repeats: 1 },
    { mode: "Smart", count: 24, generations: 4, depth: "video", repeats: 2 },
    {
      mode: "Genetic",
      count: 48,
      generations: 8,
      depth: "video",
      weights: [20, 30, 35, 10, 5],
    },
    {
      mode: "Smart",
      count: 24,
      repeats: 5,
      depth: "video",
      weights: [20, 30, 10, 35, 5],
    },
    {},
  ];
  const run = (
    <B
      variant="default"
      disabled={busy || !o.dns.length}
      onClick={() => start(page === 4 ? { mode: "DNS" } : {})}
    >
      <Play />
      {page === 4
        ? t("Проверить DNS", "Benchmark DNS")
        : t("Начать автоматический подбор", "Start automatic scan")}
    </B>
  );
  if (page === 4)
    return (
      <>
        {dns}
        <div className="row">
          {input("repeats", "Повторы", "Repeats", 1, 5)}
          {run}
        </div>
      </>
    );
  if (page === 7)
    return (
      <>
        <section>
          <h2>ByeDPI {data.engine.version}</h2>
          {data.engine.bundled ? (
            <p>
              {t(
                "Встроенная версия для Windows x64",
                "Bundled Windows x64 engine",
              )}
            </p>
          ) : (
            <>
              <code>{data.engine.path}</code>
              <p>
                {t(
                  "Для смены пути задайте BYEDPI_PATH перед запуском. Используйте только доверенную сборку.",
                  "Set BYEDPI_PATH before launch to change the path. Only use trusted builds.",
                )}
              </p>
            </>
          )}
          <B onClick={refresh}>
            <RefreshCw />
            {t("Проверить файл", "Check binary")}
          </B>
        </section>
        {group(
          t("Лимиты и хранение", "Limits and retention"),
          <>
            {input("cpu", "CPU, %", "CPU, %", 20, 100)}
            {input("ram", "RAM, %", "RAM, %", 20, 100)}
            {input("days", "История, дней", "History, days", 1, 3650)}
            {input("budget", "Трафик, МБ", "Traffic, MB", 1, 5000)}
            {input("delay", "Интервал, с", "Interval, s", 0.5, 60, 0.5)}
            {input("retries", "Повтор при ошибке", "Retries", 0, 2)}
          </>,
        )}
        {group(
          t("Веса рейтинга", "Score weights") +
            " · " +
            o.weights.reduce((a, b) => a + b, 0) +
            "/100",
          t(
            "Доступность,Видео,Скорость,Стабильность,Задержка",
            "Access,Playback,Speed,Stability,Latency",
          )
            .split(",")
            .map((s, i) => (
              <label key={i}>
                {s}
                <input
                  type="number"
                  min="0"
                  max="100"
                  value={o.weights[i]}
                  onChange={(e) =>
                    change({
                      weights: o.weights.map((n, j) =>
                        i === j ? Number(e.target.value) : n,
                      ),
                    })
                  }
                />
              </label>
            )),
        )}
        <B
          variant="default"
          onClick={() =>
            submit(async () => {
              await api("settings", o);
              notify(t("Настройки сохранены", "Settings saved"));
            })
          }
        >
          <Save />
          {t("Сохранить параметры поиска", "Save scan preferences")}
        </B>
      </>
    );
  if (page === 2) {
    const validate = async () => {
      const lines = await api<string[]>("validate", { lines: parse(text) });
      setText(lines.join("\n"));
      return lines;
    };
    return (
      <>
        <section>
          <h2>{t("Конструктор профиля", "Profile builder")}</h2>
          <div className="row">
            <label>
              {t("Метод", "Method")}
              <select
                value={method}
                onChange={(e) => setMethod(e.target.value)}
              >
                {["--split", "--disorder", "--oob", "--disoob", "--tlsrec"].map(
                  (k) => (
                    <option key={k}>{k}</option>
                  ),
                )}
              </select>
            </label>
            <label>
              {t("Позиция", "Position")}
              <input
                value={offset}
                onChange={(e) => setOffset(e.target.value)}
              />
            </label>
            {method !== "--tlsrec" && (
              <label>
                --tlsrec
                <input
                  placeholder={t("Необязательно", "Optional")}
                  value={record}
                  onChange={(e) => setRecord(e.target.value)}
                />
              </label>
            )}
            <B
              onClick={() =>
                setText(
                  [
                    ...new Set([
                      ...text.split("\n"),
                      method +
                        " " +
                        offset +
                        (record && method !== "--tlsrec"
                          ? " --tlsrec " + record
                          : ""),
                    ]),
                  ].join("\n"),
                )
              }
            >
              <Plus />
              {t("Добавить", "Add")}
            </B>
          </div>
          <p>
            {t(
              "split делит запрос, disorder меняет порядок частей, oob использует срочные данные, disoob совмещает oob и disorder. tlsrec разделяет запись TLS. Позиции 1–128, суффикс +s задаёт смещение от SNI.",
              "split divides a request, disorder reverses chunks, oob uses urgent data, disoob combines both. tlsrec splits a TLS record. Positions 1–128, +s is relative to SNI.",
            )}
          </p>
        </section>
        <section>
          <h2>{t("По одному профилю на строку", "One profile per line")}</h2>
          <textarea
            rows={6}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <div className="row mt-4">
            <B
              variant="default"
              onClick={() =>
                submit(async () => {
                  const lines = await validate();
                  change({ initial: lines });
                  notify(
                    t("Добавлено в подбор", "Added to scan") +
                      " · " +
                      lines.length,
                  );
                })
              }
            >
              <Check />
              {t("Проверить и применить", "Validate and apply")}
            </B>
            <B
              onClick={() =>
                submit(async () =>
                  setText(
                    (
                      await api<string[]>("generate", {
                        ...o,
                        mode: "Random",
                        initial: [],
                      })
                    ).join("\n"),
                  ),
                )
              }
            >
              {t("Сгенерировать", "Generate")}
            </B>
            <B
              onClick={() =>
                submit(async () => {
                  const lines = await validate();
                  start({
                    mode: "Manual",
                    count: 1,
                    initial: [lines[0]],
                    dns: o.dns.slice(0, 1),
                  });
                })
              }
              disabled={busy}
            >
              {t("Тест первой строки", "Test first line")}
            </B>
            <B asChild>
              <label className="cursor-pointer">
                <Upload />
                {t("Импорт", "Import")}
                <input
                  hidden
                  type="file"
                  accept=".json,.csv,.txt"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f)
                      submit(async () => {
                        if (f.size > 2e6) throw Error("Max 2 MB");
                        setText(parse(await f.text()).join("\n"));
                      });
                  }}
                />
              </label>
            </B>
            {["txt", "json", "csv"].map((ext) => (
              <B
                key={ext}
                onClick={() =>
                  submit(async () => {
                    const l = await validate();
                    save(
                      ext === "json"
                        ? JSON.stringify(l, null, 2)
                        : ext === "csv"
                          ? "args,\n" + l.map((x) => x + ",").join("\n")
                          : l.join("\n"),
                      ext,
                    );
                  })
                }
              >
                {ext.toUpperCase()}
              </B>
            ))}
          </div>
        </section>
      </>
    );
  }
  return (
    <>
      <section>
        <h2>{t("Профиль поиска", "Scan preset")}</h2>
        <div className="row">
          {t(
            "Быстрый,Баланс,Производительность,Стабильность,Свой режим",
            "Quick,Balanced,Performance,Stability,Custom",
          )
            .split(",")
            .map((x, i) => (
              <button
                className={"chip " + (preset === i ? "selected" : "")}
                key={x}
                onClick={() => {
                  setPreset(i);
                  change(presets[i]);
                }}
              >
                {x}
              </button>
            ))}
        </div>
      </section>
      {group(
        t("Условия проверки", "Scan parameters"),
        <>
          <label>
            {t("Алгоритм", "Algorithm")}
            <select
              value={o.mode}
              onChange={(e) => change({ mode: e.target.value })}
            >
              {["Quick", "Random", "Smart", "Genetic", "Continuous"].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          </label>
          <label>
            {t("Глубина", "Depth")}
            <select
              value={o.depth}
              onChange={(e) => change({ depth: e.target.value })}
            >
              <option value="tls">DNS + TLS + HTTP</option>
              <option value="video">
                {t("С проверкой видео", "Include playback")}
              </option>
            </select>
          </label>
          {input("count", "Пар для проверки", "Candidate pairs")}
          {input("workers", "Параллельных задач", "Workers", 1, 3)}
          {input("timeout", "Тайм-аут, с", "Timeout, s", 3, 90)}
          {input("budget", "Трафик, МБ", "Traffic, MB", 1, 5000)}
          {input("repeats", "Повторы финала", "Final repeats", 1, 5)}
          {input("target", "Цель, баллы", "Target score", 1, 100)}
          <label>
            YouTube ID
            <input
              value={o.video}
              onChange={(e) => change({ video: e.target.value })}
            />
          </label>
        </>,
      )}
      {dns}
      <section>
        <details>
          <summary>
            {t("Генерация и оптимизация", "Generation and optimization")} ·{" "}
            {o.initial.length} {t("своих профилей", "custom profiles")}
          </summary>
          <div className="fields mt-4">
            {input("seed", "Seed", "Seed", 0, 2147483647)}
            {input("minimum", "Мин. позиция", "Min position", 1, 128)}
            {input("maximum", "Макс. позиция", "Max position", 1, 128)}
            {input("complexity", "Число ключей", "Max flags", 1, 2)}
            {input("generations", "Поколения", "Generations", 1, 100)}
            {input("population", "Популяция", "Population", 2, 40)}
            {input(
              "mutation",
              "Вероятность мутации",
              "Mutation rate",
              0,
              1,
              0.05,
            )}
            {input("elite", "Элита", "Elite", 1, 10)}
            {input("patience", "Предел без роста", "Patience", 1, 100)}
          </div>
          {o.initial.length > 0 && (
            <B className="mt-4" onClick={() => change({ initial: [] })}>
              {t("Исключить свои профили", "Remove custom profiles")}
            </B>
          )}
        </details>
      </section>
      {run}
    </>
  );
}
