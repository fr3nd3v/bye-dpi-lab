import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Power,
  AudioLines,
  ChartNoAxesCombined,
  CheckCheck,
  ChevronRight,
  Copy,
  FlaskConical,
  Gauge,
  Globe2,
  History,
  LayoutDashboard,
  Languages,
  Menu,
  Moon,
  Pause,
  Play,
  ScanLine,
  ScrollText,
  Settings2,
  SlidersHorizontal,
  Square,
  Sun,
  Table2,
  Timer,
  Wifi,
} from "lucide-react";
import "@fontsource-variable/manrope";
import "./style.css";
import { Button as B } from "./components/ui/button";
import { Profiles, Active } from "./profiles";
import { eligible } from "./ranking";
import { Addresses } from "./addresses";
import { Controls } from "./forms";
import { Plot, Logs, Optimization, Results } from "./reports";
import { api, date, num, type State, type T, type Options } from "./model";

function Signal() {
  return (
    <svg
      className="signal"
      viewBox="0 0 640 240"
      preserveAspectRatio="none"
      aria-hidden
    >
      {Array.from({ length: 36 }, (_, i) => (
        <path
          key={i}
          d={`M0 ${172 + i * 2} C160 ${166 - i * 4} 170 ${32 + i * 6} 315 ${117 + i * 1.6} S485 ${307 - i * 10} 660 ${20 + i * 3}`}
          stroke="currentColor"
          strokeOpacity={0.16 + i * 0.014}
          strokeWidth=".95"
          fill="none"
        />
      ))}
    </svg>
  );
}
function App() {
  const [lang, setLang] = useState(localStorage.lang || "ru"),
    [theme, setTheme] = useState(localStorage.theme || "dark");
  const t: T = (r, e) => (lang === "ru" ? r : e);
  const [closed, setClosed] = useState(false);
  const [data, setData] = useState<State>(),
    [o, setOptions] = useState<Options>(),
    [online, setOnline] = useState(false),
    [page, go] = useState(0),
    [msg, notify] = useState(""),
    [sid, select] = useState(""),
    [menu, toggle] = useState(false);
  const pages = t(
    "Обзор,Автоподбор,Конфигурации,Результаты,Тест DNS,Оптимизация,Журнал,Настройки",
    "Overview,Auto scan,Configuration lab,Results,DNS benchmark,Optimization,Logs,Settings",
  ).split(",");
  const icons = [
    LayoutDashboard,
    ScanLine,
    FlaskConical,
    Table2,
    Globe2,
    ChartNoAxesCombined,
    ScrollText,
    Settings2,
  ];
  useEffect(() => {
    localStorage.lang = lang;
    localStorage.theme = theme;
    document.documentElement.lang = lang;
    document.documentElement.className = theme;
  }, [lang, theme]);
  useEffect(() => {
    if (closed) return;
    let disposed = false,
      socket: WebSocket,
      timer: number,
      sequence = 0;
    async function sync() {
      const id = ++sequence;
      try {
        const state = await api<State>("state" + (sid ? "?sid=" + sid : ""));
        if (!disposed && id === sequence) {
          setData(state);
          setOptions((prev) => prev || state.settings);
          setOnline(true);
        }
      } catch {
        if (!disposed) setOnline(false);
      }
    }
    function connect() {
      socket = new WebSocket("ws://" + location.host + "/ws");
      socket.onmessage = sync;
      socket.onclose = () => {
        if (!disposed) {
          setOnline(false);
          timer = window.setTimeout(connect, 2000);
        }
      };
    }
    sync();
    connect();
    return () => {
      disposed = true;
      clearTimeout(timer);
      socket.close();
    };
  }, [sid, closed]);
  useEffect(() => {
    if (msg) {
      const handle = setTimeout(() => notify(""), 6500);
      return () => clearTimeout(handle);
    }
  }, [msg]);
  if (closed)
    return (
      <article>
        <h1>ByeDPI Lab</h1>
        <p>
          {t(
            "Приложение остановлено. Вкладку можно закрыть.",
            "Application stopped. You can close this tab.",
          )}
        </p>
      </article>
    );
  if (!data || !o)
    return (
      <main>
        ByeDPI Lab ·{" "}
        {t("Соединение с локальным сервером…", "Connecting to local server…")}
      </main>
    );
  const s = data.session,
    dns = s?.options.mode === "DNS",
    opts = s?.options || o;
  const busy = ["paused", "running"].includes(data.history[0]?.status);
  const nav = (i: number) => {
    go(i);
    toggle(false);
    window.scrollTo(0, 0);
  };
  const change = (p: Partial<Options>) => setOptions({ ...o, ...p });
  async function act(path: string, body: unknown = {}) {
    try {
      await api(path, body);
      if (path === "exit") setClosed(true);
      if (path === "start") {
        select("");
        nav((body as Options).mode === "DNS" ? 4 : 0);
      }
    } catch (e) {
      notify(String(e));
    }
  }
  function start(p: Partial<Options> = {}) {
    if (!data?.engine.version && p.mode !== "DNS") {
      notify(
        t(
          "ByeDPI недоступен. Проверьте файл или скачайте готовый EXE.",
          "Connect ciadpi or use DNS benchmark",
        ),
      );
      return;
    }
    act("start", { ...o, ...p });
  }
  const rows = (s?.ranking || []).filter((r) => !!r.args);
  const complete = rows.filter((r) => r.verified);
  const best = rows.find(eligible);
  const rates = (s?.rows || []).filter((r) => r.args && r.play != null);
  const speeds = (s?.rows || [])
    .filter((r) => r.args)
    .flatMap((r) => (r.mbps == null ? [] : [r.mbps]));
  const status: Record<string, string> = {
    running: t("Идёт тест", "Running"),
    paused: t("Пауза", "Paused"),
    done: t("Завершено", "Complete"),
    limited: t("Лимит", "Limited"),
    cancelled: t("Отменено", "Cancelled"),
  };
  const controls =
    busy && !sid ? (
      <>
        <B
          variant="default"
          onClick={() =>
            act("control/" + (s?.status === "running" ? "pause" : "resume"))
          }
        >
          {s?.status === "running" ? (
            <>
              <Pause />
              {t("Пауза", "Pause")}
            </>
          ) : (
            <>
              <Play />
              {t("Продолжить", "Resume")}
            </>
          )}
        </B>
        <B onClick={() => act("control/cancel")}>
          <Square />
          {t("Отменить", "Cancel")}
        </B>
      </>
    ) : sid ? (
      <B onClick={() => select("")}>
        {t("К последней сессии", "Latest session")}
      </B>
    ) : (
      <B
        variant="default"
        disabled={!online}
        onClick={() => start(data.engine.version ? {} : { mode: "DNS" })}
      >
        <Play fill="currentColor" />
        {data.engine.version
          ? t("Начать автоматический подбор", "Start automatic scan")
          : t("Проверить DNS", "Benchmark DNS")}
      </B>
    );
  const optimize = (lines: string[]) => {
    change({
      mode: "Smart",
      initial: [...new Set(lines)],
      count: Math.max(o.count, 24),
    });
    nav(1);
  };
  const reports = s && (
    <Results
      key={s.id}
      s={s}
      t={t}
      notify={notify}
      optimize={optimize}
      dns={dns}
    />
  );
  const metrics = [
    [FlaskConical, t("Проверено пар", "Pairs tested"), rows.length],
    [CheckCheck, t("Стабильные", "Stable"), complete.length],
    [
      Activity,
      t("Успех видео", "Playback rate"),
      rates.length
        ? Math.round(
            (100 * rates.filter((r) => r.play).length) / rates.length,
          ) + "%"
        : "—",
    ],
    [
      Gauge,
      t("Пик, Мбит/с", "Peak, Mbps"),
      speeds.length ? Math.max(...speeds) : "—",
    ],
  ] as const;
  return (
    <>
      <aside className={menu ? "open" : ""}>
        <div className="brand">
          <b>
            <AudioLines />
          </b>
          ByeDPI <em>Lab</em>
        </div>
        <small>{t("Рабочая область", "Workspace")}</small>
        {pages.map((p, i) => {
          const Icon = icons[i];
          return (
            <div key={i}>
              {i === 5 && (
                <small>{t("Анализ и система", "Analysis and system")}</small>
              )}
              <button
                onClick={() => nav(i)}
                className={"nav " + (page === i ? "active" : "")}
              >
                <Icon />
                {p}
              </button>
            </div>
          );
        })}
        <button className="engine" onClick={() => nav(7)}>
          <span className={data.engine.version ? "dot" : "dot off"} />
          ByeDPI {data.engine.version || t("не найден", "missing")}
          <ChevronRight />
        </button>
      </aside>
      {menu && (
        <button
          aria-label="Close"
          className="overlay"
          onClick={() => toggle(false)}
        />
      )}
      <main>
        <header>
          <B className="mobile" variant="ghost" onClick={() => toggle(true)}>
            <Menu />
          </B>
          <div className="connection">
            <Wifi />
            {online
              ? t("Локальный сервер", "Local server")
              : t("Нет связи", "Offline")}
          </div>
          <div className="grow" />
          <B
            size="sm"
            variant="ghost"
            onClick={() => setLang(lang === "ru" ? "en" : "ru")}
          >
            <Languages />
            {lang.toUpperCase()}
          </B>
          <B
            size="sm"
            variant="ghost"
            aria-label="Theme"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? <Sun /> : <Moon />}
          </B>
          {data.can_exit && (
            <B
              variant="ghost"
              size="sm"
              title={t("Завершить приложение", "Exit app")}
              aria-label={t("Завершить приложение", "Exit app")}
              onClick={() => {
                if (
                  window.confirm(
                    t(
                      "Завершить ByeDPI Lab? Незавершённая проверка останется на паузе.",
                      "Exit ByeDPI Lab? Unfinished scans will be paused.",
                    ),
                  )
                )
                  act("exit");
              }}
            >
              <Power />
            </B>
          )}
        </header>
        <article>
          <div className="title">
            <h1>{pages[page]}</h1>
            {!!data.history.length && (
              <div className="row">
                <History />
                <select
                  aria-label="Session"
                  value={sid}
                  onChange={(e) => select(e.target.value)}
                >
                  {data.history.map((h, i) => (
                    <option key={h.id} value={i ? h.id : ""}>
                      #{h.id} · {h.mode} · {date(h.updated)}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>
          {msg && (
            <button className="toast" onClick={() => notify("")}>
              {msg}
            </button>
          )}
          {data.engine.error && (
            <div className="warn">
              {t(
                "ByeDPI недоступен. Доступна проверка DNS.",
                "ByeDPI unavailable. DNS checks are available.",
              )}{" "}
              {data.engine.error} ·{" "}
              <a
                className="accent"
                href="https://github.com/fr3nd3v/bye-dpi-lab/releases/latest"
                target="_blank"
                rel="noreferrer"
              >
                {t("Скачать EXE", "Download EXE")}
              </a>
            </div>
          )}
          <Active data={data} t={t} notify={notify} />
          {s?.reason && <div className="warn">{s.reason}</div>}
          {busy && page !== 0 && <div className="row mb-4">{controls}</div>}
          {page === 0 && (
            <>
              <section className="hero">
                <Signal />
                <div className="relative summaryBar">
                  <div>
                    <div className="eyebrow">
                      <span
                        className={data.engine.version ? "dot" : "dot off"}
                      />
                      {s
                        ? status[s.status]
                        : data.engine.version
                          ? t("Готово к запуску", "Ready to scan")
                          : t("Требуется ByeDPI", "Connect ByeDPI")}
                    </div>
                    <h2>
                      {dns
                        ? t("Тест DNS", "DNS benchmark")
                        : s?.phase === "final"
                          ? t("Проверка видео", "Testing playback")
                          : t("Подбор конфигурации", "Configuration scan")}
                    </h2>
                    <p>
                      {s
                        ? `${opts.mode}  ·  ${t("Поколение", "Generation")} ${s.generation}  ·  ${s.elapsed} ${t("с", "s")}  ·  ${(s.used / 1e6).toFixed(1)} / ${opts.budget} MB`
                        : t(
                            "Сравните профили ByeDPI и DNS в своей сети.",
                            "Compare ByeDPI profiles and DNS on your network.",
                          )}
                    </p>
                  </div>
                  <div className="row">
                    {controls}
                    <B onClick={() => nav(1)}>
                      <SlidersHorizontal />
                      {t("Параметры", "Options")}
                    </B>
                  </div>
                </div>
              </section>
              {s && (
                <div className="progress">
                  <Timer /> {t("Выполнено", "Completed")} {s.rows.length} ·{" "}
                  {t("В очереди", "Queued")} {s.queue}{" "}
                  <progress
                    max={Math.max(1, s.rows.length + s.queue)}
                    value={s.rows.length}
                  />
                </div>
              )}
              <Profiles data={data} t={t} notify={notify} />
              {s && (
                <Addresses key={s.id} session={s} hosts={data.hosts} t={t} />
              )}
              <div className="metrics">
                {metrics.map(([Icon, name, value]) => (
                  <section key={name}>
                    <div>
                      <Icon />
                      {name}
                    </div>
                    <strong>{value}</strong>
                  </section>
                ))}
              </div>
              <div className="charts">
                <section>
                  <h2>
                    {dns
                      ? t("Время DNS, мс", "DNS time, ms")
                      : t("Рейтинг по поколениям", "Score by generation")}
                  </h2>
                  <Plot s={s} dns={dns} t={t} />
                </section>
                <section>
                  <h2>{t("Лучший профиль", "Top profile")}</h2>
                  {best ? (
                    <>
                      <code>{best.args}</code>
                      <p>
                        {best.dns} · {best.score}/100
                        <br />
                        {num(best.mbps, " Mbps")} · {num(best.latency, " ms")}
                      </p>
                      <p>
                        {best.comparison && (
                          <>
                            {best.comparison.outside
                              ? t(
                                  "Разница с контролем ",
                                  "Difference vs control ",
                                ) +
                                best.comparison.delta +
                                " Mbps"
                              : t(
                                  "В пределах колебаний сети",
                                  "Within network variation",
                                )}
                            <br />
                          </>
                        )}
                        {best.verified
                          ? t("Стабильное видео", "Stable video")
                          : t(
                              "Стабильность не подтверждена",
                              "Stability unconfirmed",
                            )}
                      </p>
                      <B
                        onClick={() =>
                          navigator.clipboard
                            .writeText(best.args)
                            .then(() => notify(t("Скопировано", "Copied")))
                            .catch((e) => notify(String(e)))
                        }
                      >
                        <Copy />
                        {t("Скопировать", "Copy")}
                      </B>
                    </>
                  ) : (
                    <>
                      <p>
                        {t(
                          "После проверки здесь появятся аргументы запуска и оценка стабильности видео.",
                          "After a scan, launch arguments and playback stability will appear here.",
                        )}
                      </p>
                      <B size="sm" onClick={() => nav(2)}>
                        {pages[2]}
                        <ChevronRight />
                      </B>
                    </>
                  )}
                </section>
              </div>
              <Logs events={s?.events || []} t={t} compact />
            </>
          )}
          {[1, 2, 4, 7].includes(page) && (
            <Controls
              key={page}
              {...{ o, t, data, change, start, notify, page, busy }}
              refresh={() => act("refresh")}
            />
          )}
          {page === 4 && dns && (
            <>
              <section className="mt-5">
                <h2>{t("Средняя задержка DNS, мс", "Mean DNS latency, ms")}</h2>
                <Plot s={s} t={t} dns />
              </section>
              {reports}
            </>
          )}
          {page === 3 && reports}
          {page === 5 && s && !dns && <Optimization s={s} t={t} />}
          {((page === 3 && !s) || (page === 5 && (!s || dns))) && (
            <section>
              <p>
                {t(
                  "Выберите сессию подбора или запустите новую проверку.",
                  "Select a scan or start a new one.",
                )}
              </p>
              <B onClick={() => nav(1)}>
                {pages[1]}
                <ChevronRight />
              </B>
            </section>
          )}
          {page === 6 && <Logs events={s?.events || []} t={t} />}
        </article>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
