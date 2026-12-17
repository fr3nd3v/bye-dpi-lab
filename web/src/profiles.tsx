import { useState } from "react";
import { Copy, ExternalLink, LoaderCircle, Square, Trophy } from "lucide-react";
import { api, num, type State, type T } from "./model";
import { Button as B } from "./components/ui/button";
import { board, eligible } from "./ranking";

type Props = { data: State; t: T; notify: (message: string) => void };

export function Active({ data, t, notify }: Props) {
  const active = data.active;
  const [closing, close] = useState(false);
  if (!active) return null;
  return (
    <section className="activeProfile">
      <div>
        <b className="accent">
          {t("Окно YouTube открыто", "YouTube window open")}
        </b>
        <div>
          <code>{active.args}</code> · {active.dns}
          {active.ipv6 ? " · IPv6" : ""}
        </div>
        {data.apply_error && (
          <div role="alert">
            {t("Ошибка загрузки", "Page load error")} · {data.apply_error}
          </div>
        )}
      </div>
      <B
        disabled={closing}
        onClick={async () => {
          close(true);
          try {
            await api("disconnect", {});
          } catch (e) {
            notify(String(e));
          } finally {
            close(false);
          }
        }}
      >
        <Square />
        {t("Отключить", "Disconnect")}
      </B>
    </section>
  );
}

export function Profiles({ data, t, notify }: Props) {
  const [expanded, expand] = useState(false);
  const [opening, open] = useState("");
  const session = data.session;
  const list = board(data);
  const leader = list.find((x) => x.result && eligible(x.result));
  const ipv6 = (session?.options || data.settings).ipv6;
  const count = list.filter((item) => item.result).length;
  const busy = session?.status === "running" || session?.status === "paused";
  async function apply(args: string, dns: string) {
    open(args);
    try {
      await api("apply", { args, dns, ipv6 });
      notify(
        t(
          "Профиль применён в отдельном окне YouTube",
          "Profile applied in a separate YouTube window",
        ),
      );
    } catch (e) {
      notify(String(e));
    } finally {
      open("");
    }
  }
  async function copy(args: string) {
    try {
      await navigator.clipboard.writeText(args);
      notify(t("Скопировано", "Copied") + " · " + args);
    } catch {
      const field = document.createElement("textarea");
      field.value = args;
      document.body.append(field);
      field.select();
      try {
        if (!document.execCommand("copy")) throw Error();
        notify(t("Скопировано", "Copied"));
      } catch {
        window.prompt(t("Скопируйте аргументы", "Copy arguments"), args);
      } finally {
        field.remove();
      }
    }
  }
  return (
    <section className="profiles">
      <div className="profileHeading">
        <div>
          <h2>
            {t("Готовые конфигурации", "Ready configurations")}{" "}
            <span>
              {count} / {list.length} {t("проверено", "tested")}
            </span>
          </h2>
          <p>
            {t(
              "«Применить» откроет YouTube в отдельном окне Chromium. Настройки Windows не изменятся.",
              "Apply opens YouTube in a separate Chromium window. Windows network settings stay unchanged.",
            )}
          </p>
        </div>
        {list.length > 10 && (
          <B
            size="sm"
            onClick={() => expand(!expanded)}
            aria-expanded={expanded}
          >
            {expanded
              ? t("Первые 10", "First 10")
              : t("Все ", "All ") + list.length}
          </B>
        )}
      </div>
      {!leader && !busy && count > 0 && (
        <p role="status">
          {t(
            "Проверка не выявила подходящего профиля.",
            "No suitable profile was found.",
          )}
        </p>
      )}
      {(expanded ? list : list.slice(0, 10)).map(
        ({ args, dns, result: r, live, queued }, idx) => {
          const top = leader?.args === args;
          const active =
            data.active?.args === args &&
            data.active.dns === dns &&
            data.active.ipv6 === ipv6;
          const status = r?.verified
            ? t("Стабильное видео", "Stable video")
            : r?.rate
              ? t("Видео", "Video") + " " + r.rate + "%"
              : r?.rate === 0
                ? t("Видео не запустилось", "Video failed")
                : r && eligible(r)
                  ? t("Сайт доступен", "Page available")
                  : r
                    ? t("Нет доступа", "Failed")
                    : live
                      ? t("Проверка", "Checking")
                      : queued && busy
                        ? t("В очереди", "Queued")
                        : t("Без проверки", "Untested");
          return (
            <div
              key={args}
              className={"preset" + (top ? " leadingProfile" : "")}
            >
              <span className="position">
                {top ? <Trophy /> : String(idx + 1).padStart(2, "0")}
              </span>
              <div className="command">
                <code>{args}</code>
                <div>
                  {top && (
                    <b className="accent">
                      {r?.verified
                        ? t("Лучший", "Best")
                        : t("Кандидат", "Candidate")}{" "}
                      ·{" "}
                    </b>
                  )}
                  {dns}
                  {ipv6 ? " · IPv6" : ""}
                  {r && " · " + num(r.latency, " " + t("мс", "ms"))}
                </div>
              </div>
              <div className="profileStatus" title={r?.error}>
                <div className={r && eligible(r) ? "accent" : ""}>
                  {live && <LoaderCircle className="animate-spin" />}
                  {status}
                </div>
                {r && (
                  <span>
                    {t("Адреса", "Hosts")} {r.reachable}/{data.hosts.length}
                  </span>
                )}
              </div>
              <div className="profileActions">
                <B size="sm" onClick={() => copy(args)}>
                  <Copy />
                  {t("Скопировать", "Copy")}
                </B>
                <B
                  size="sm"
                  variant={top ? "default" : "secondary"}
                  disabled={!!opening || active || !data.engine.version}
                  onClick={() => apply(args, dns)}
                >
                  {opening === args ? (
                    <LoaderCircle className="animate-spin" />
                  ) : (
                    <ExternalLink />
                  )}
                  {active ? t("Активен", "Active") : t("Применить", "Apply")}
                </B>
              </div>
            </div>
          );
        },
      )}
    </section>
  );
}
