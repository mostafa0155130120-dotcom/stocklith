"""Opt-in replication for paired devices. Cursor pages use committed shop order."""

from uuid import UUID, uuid4
import os, secrets
from pydantic import Field
from fastapi import Request, HTTPException
from psycopg.errors import UniqueViolation
from .authority import unlinked, issued_by
from .domain import Strict, Command, require
from .store import permit, lock, branch, digest, post


class Push(Strict):
    commands: list[Command] = Field(max_length=100)


def routes(api, user):
    @api.post("/v1/devices")
    def pair(r: Request, b: UUID, name: str, counter: bool = False):
        with user(r) as (c, u):
            permit(u, "owner")
            lock(c, u)
            unlinked(c)
            branch(c, b)
            require(
                counter or os.getenv("STOCK_SIGNUP") != "invite", "التجربة تدعم كاشير واحد فقط", 409
            )
            if counter:
                require(
                    not c.execute("select 1 from devices where active").fetchone()
                    and c.execute("select count(*) n from branches").fetchone()["n"] == 1,
                    "راجع الأجهزة والفروع قبل الربط",
                    409,
                )
            require(1 <= len(name.strip()) <= 100)
            token = secrets.token_urlsafe(32)
            i = uuid4()
            c.execute(
                "insert into devices(shop,id,token,uid,branch,name) values(%s,%s,%s,%s,%s,%s)",
                (u["shop"], i, digest(token), u["id"], b, name),
            )
            if counter:
                c.execute(
                    "insert into counter_binding(shop,device,branch) values(%s,%s,%s)",
                    (u["shop"], i, b),
                )
            return dict(shop=u["shop"], branch=b, id=i, token=token, counter=counter)

    @api.post("/v1/sync/push")
    def push(r: Request, x: Push):
        with user(r, True) as (c, u):
            require(u.get("device"), "اربط الجهاز", 403)
            lock(c, u)
            ack = []
            conflicts = []
            blocked = set()
            for cmd in x.commands:
                ids = {line.product for line in cmd.lines}
                key = (u["shop"], u["device"], cmd.id, digest(cmd.model_dump_json()))
                try:
                    with c.transaction():
                        require(
                            cmd.branch == u["branch"] and cmd.kind not in ("transfer", "category"),
                            "فرع غير مصرح",
                            403,
                        )
                        require(not ids.intersection(blocked), "حركة سابقة تحتاج مراجعة", 409)
                        result = post(c, issued_by(c, u, cmd), cmd)
                    # Only the exact accepted retry clears an outstanding warning.
                    c.execute(
                        "delete from sync_conflicts where shop=%s and device=%s and command=%s and digest=%s",
                        key,
                    )
                    ack.append(dict(id=cmd.id, seq=result["seq"], payload=result["payload"]))
                except (HTTPException, UniqueViolation) as e:
                    blocked.update(ids)
                    reason = getattr(e, "detail", "كود مكرر")
                    conflicts.append(dict(id=cmd.id, reason=reason))
                    c.execute(
                        """insert into sync_conflicts(shop,device,command,digest,kind,reason)
                            values(%s,%s,%s,%s,%s,%s)
                            on conflict(shop,device,command,digest) do update set seen=now(),reason=excluded.reason""",
                        (*key, cmd.kind, reason),
                    )
            c.execute(
                "insert into sync_status(shop,device,last_conflicts) values(%s,%s,%s) on conflict(shop,device) do update set seen=now(),last_conflicts=excluded.last_conflicts",
                (u["shop"], u["device"], len(conflicts)),
            )
            return dict(ack=ack, conflicts=conflicts)

    @api.get("/v1/sync/pull")
    def pull(r: Request, since: int = 0):
        with user(r, True) as (c, u):
            require(u.get("device"), "اربط الجهاز", 403)
            high = lock(c, u)
            require(0 <= since <= high, "أعد مطابقة النسخة", 409)
            c.execute(
                "insert into sync_status(shop,device,cursor) values(%s,%s,%s) on conflict(shop,device) do update set seen=now(),cursor=excluded.cursor",
                (u["shop"], u["device"], since),
            )
            rows = c.execute(
                "select seq,command,kind,payload,posted from events where seq>%s and (payload->>'branch'=%s or payload->>'destination'=%s or kind in ('price','alias','category','add','import')) order by seq limit 100",
                (since, str(u["branch"]), str(u["branch"])),
            ).fetchall()
            for e in rows:
                if e["payload"].get("branch") != str(u["branch"]):
                    e["payload"] = {"resnapshot": True}
            return dict(
                shop=u["shop"],
                branch=u["branch"],
                cursor=rows[-1]["seq"] if len(rows) == 100 else high,
                high=high,
                events=rows,
            )

    @api.get("/v1/sync/snapshot")
    def snapshot(r: Request):
        with user(r, True) as (c, u):
            require(u.get("device"), "اربط الجهاز", 403)
            high = lock(c, u)
            rows = c.execute(
                "select p.*,b.qty,b.version as rev from products p join balances b on (p.shop,p.id)=(b.shop,b.product) where b.branch=%s order by p.id",
                (u["branch"],),
            ).fetchall()
            return dict(shop=u["shop"], branch=u["branch"], cursor=high, items=rows)
