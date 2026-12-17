"""One writer on the event loop. Keep network I/O outside transactions."""

import time
from pathlib import Path
import sqlalchemy as sa

schema = sa.MetaData()


def table(name, *columns):
    return sa.Table(
        name,
        schema,
        sa.Column("id", sa.Integer, primary_key=True),
        *columns,
        sa.Column("data", sa.JSON, nullable=False),
    )


def session_ref():
    return sa.Column("session", sa.Integer, index=True)


sessions = table("test_sessions", sa.Column("updated", sa.Float, index=True))
configs = table("configurations", sa.Column("digest", sa.String, unique=True))
params = table("configuration_parameters", sa.Column("config", sa.Integer, index=True))
results = table(
    "test_results", session_ref(), sa.Column("config", sa.Integer, index=True)
)
servers = table("dns_servers", sa.Column("name", sa.String, unique=True))
dns_results = table("dns_results", session_ref())
optimization = table("optimization_sessions", session_ref())
generations = table("generations", session_ref())
settings = table("application_settings")
logs = table("event_logs", session_ref())


class Store:
    def __init__(self, path):
        Path(path).parent.mkdir(exist_ok=True, parents=True)
        self.engine = sa.create_engine("sqlite:///" + str(path))
        with self.engine.begin() as c:
            if c.exec_driver_sql("PRAGMA quick_check").scalar() != "ok":
                raise RuntimeError(
                    "SQLite integrity check failed. Back up the data directory."
                )
            version = c.exec_driver_sql("PRAGMA user_version").scalar()
            if version > 1:
                raise RuntimeError("Newer database schema detected")
            if version == 0:
                schema.create_all(c)
                c.exec_driver_sql("PRAGMA user_version=1")

    def create(self, state):
        with self.engine.begin() as c:
            sid = c.execute(
                sessions.insert().values(data=state, updated=time.time())
            ).inserted_primary_key[0]
            c.execute(optimization.insert().values(session=sid, data=state["options"]))
            for name in state["options"]["dns"]:
                c.execute(
                    servers.insert().prefix_with("OR IGNORE").values(name=name, data={})
                )
        return sid

    def save(self, sid, state, row=None, generation=None, event=None):
        with self.engine.begin() as c:
            c.execute(
                sessions.update()
                .where(sessions.c.id == sid)
                .values(data=state, updated=time.time())
            )
            if row:
                cid = None
                if row["hash"]:
                    cid = c.scalar(
                        sa.select(configs.c.id).where(configs.c.digest == row["hash"])
                    )
                    if not cid:
                        cid = c.execute(
                            configs.insert().values(
                                digest=row["hash"], data=row["args"]
                            )
                        ).inserted_primary_key[0]
                        tokens = row["args"].split()
                        for k, v in zip(tokens[::2], tokens[1::2]):
                            c.execute(params.insert().values(config=cid, data={k: v}))
                c.execute(results.insert().values(session=sid, config=cid, data=row))
                if row.get("dns_stats"):
                    c.execute(
                        dns_results.insert().values(
                            session=sid,
                            data={"dns": row["dns"], "stats": row["dns_stats"]},
                        )
                    )
            for t, value in [(generations, generation), (logs, event)]:
                if value:
                    c.execute(t.insert().values(session=sid, data=value))

    def history(self):
        with self.engine.connect() as c:
            return [
                dict(id=i, updated=t, status=d["status"], mode=d["options"]["mode"])
                for i, t, d in c.execute(
                    sa.select(sessions).order_by(sessions.c.id.desc())
                )
            ]

    def read(self, sid):
        with self.engine.connect() as c:
            state = c.scalar(sa.select(sessions.c.data).where(sessions.c.id == sid))
            if not state:
                return None
            return dict(
                state,
                id=sid,
                **{
                    name: list(
                        c.scalars(
                            sa.select(t.c.data)
                            .where(t.c.session == sid)
                            .order_by(t.c.id)
                        )
                    )
                    for name, t in [
                        ("rows", results),
                        ("events", logs),
                        ("trend", generations),
                    ]
                },
            )

    def preferences(self, value=None):
        with self.engine.begin() as c:
            if value is not None:
                c.execute(
                    settings.insert().prefix_with("OR REPLACE").values(id=1, data=value)
                )
            return c.scalar(sa.select(settings.c.data))

    def clean(self, days, keep):
        with self.engine.begin() as c:
            old = sa.select(sessions.c.id).where(
                sessions.c.updated < time.time() - days * 86400, sessions.c.id != keep
            )
            for t in (generations, optimization, logs, results, dns_results):
                c.execute(t.delete().where(t.c.session.in_(old)))
            c.execute(sessions.delete().where(sessions.c.id.in_(old)))
            used = sa.select(results.c.config).where(results.c.config.is_not(None))
            c.execute(params.delete().where(params.c.config.not_in(used)))
            c.execute(configs.delete().where(configs.c.id.not_in(used)))
