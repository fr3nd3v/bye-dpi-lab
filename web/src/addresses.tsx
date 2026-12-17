import { eligible } from "./ranking";
import { useState } from "react";
import {
  CircleCheck,
  CircleDashed,
  CircleAlert,
  LoaderCircle,
} from "lucide-react";
import type { Row, Session, T } from "./model";

export function Addresses({
  session,
  hosts,
  t,
}: {
  session: Session;
  hosts: string[];
  t: T;
}) {
  const [picked, setPicked] = useState("");
  const running = session.status === "running";
  const dnsOnly = session.options.mode === "DNS";
  const last = session.rows.at(-1);
  const preferred = session.ranking.find(eligible);
  const automatic =
    session.live[0] ??
    (running
      ? last
      : (preferred ?? session.rows.filter((r) => r.args).at(-1) ?? last));
  const row = picked === "" ? automatic : session.rows[Number(picked)];
  const label = (r: Row) =>
    [r.args || (dnsOnly ? "DNS" : t("Напрямую", "Direct")), r.dns].join(" · ");
  const results = hosts.map((host, i) => {
    const site = row?.sites?.[host];
    const lookup = row?.dns_stats?.find((stat) => stat.host === host);
    const current = row?.current === host && running;
    const failed = site?.error || lookup?.ok === false;
    const badHttp =
      site?.http && (site.http >= 400 || (i === 0 && !site.verified));
    const done = !current && (!!site || !!lookup);
    const warn = failed || badHttp;
    const Icon = current
      ? LoaderCircle
      : !done
        ? CircleDashed
        : warn
          ? CircleAlert
          : CircleCheck;
    const stage = current
      ? t("Проверка", "Checking")
      : !done
        ? t("Ожидание", "Pending")
        : lookup?.ok === false
          ? t("Ошибка DNS", "DNS error")
          : failed
            ? t("Сбой HTTPS", "HTTPS failed")
            : site?.http
              ? "HTTP " + site.http
              : dnsOnly
                ? "DNS OK"
                : "DNS";
    const timing = site?.tls_ms ?? lookup?.ms;
    return {
      done,
      view: (
        <div
          className="endpoint"
          key={host}
          title={site?.error || lookup?.error || host}
        >
          <Icon
            className={
              current
                ? "accent animate-spin"
                : !done
                  ? ""
                  : warn
                    ? "WARNING"
                    : "accent"
            }
          />
          <div>
            <b>{host}</b>
            <div>
              {stage}
              {timing != null &&
                !current &&
                " · " +
                  (site?.tls_ms != null ? "TCP + TLS " : "DNS ") +
                  timing +
                  t(" мс", " ms")}
            </div>
          </div>
        </div>
      ),
    };
  });
  return (
    <section className="addresses">
      <div className="address-heading">
        <h2>
          {t("Проверка адресов", "Address checks")}{" "}
          <span>
            {results.filter((x) => x.done).length} / {hosts.length}
          </span>
        </h2>
        <select
          aria-label={t("Проверка", "Probe")}
          value={picked}
          onChange={(e) => setPicked(e.target.value)}
        >
          <option value="">
            {row && picked === ""
              ? label(row)
              : t("Автоматически", "Automatic")}
          </option>
          {session.rows.map((r, i) => (
            <option key={i} value={i}>
              #{i + 1} · {label(r)}
            </option>
          ))}
        </select>
      </div>
      <div className="addresses-grid">{results.map((x) => x.view)}</div>
      {row?.cdn?.length ? (
        <div className="cdn">CDN · {row.cdn.join(", ")}</div>
      ) : null}
      {row?.error && <div className="cdn WARNING">{row.error}</div>}
      {row?.play != null && (
        <div className="cdn">
          {row.play
            ? t("Видео воспроизводится", "Playback verified")
            : t("Воспроизведение не подтверждено", "Playback unverified")}
        </div>
      )}
    </section>
  );
}
