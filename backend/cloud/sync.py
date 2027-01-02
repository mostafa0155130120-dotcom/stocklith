"""Opt-in replication for paired devices. Cursor pages use committed shop order."""

from uuid import UUID, uuid4
import secrets
from pydantic import Field
from fastapi import Request, HTTPException
from psycopg.errors import UniqueViolation
from .domain import Strict, Command, require
from .store import permit, lock, branch, digest, post


class Push(Strict):
    commands: list[Command] = Field(max_length=100)


def routes(api, user):
    @api.post("/v1/devices")
    def pair(r: Request, b: UUID, name: str):
        with user(r) as (c, u):
            permit(u, "owner")
            branch(c, b)
            require(1 <= len(name.strip()) <= 100)
            token = secrets.token_urlsafe(32)
            i = uuid4()
            c.execute(
                "insert into devices(shop,id,token,uid,branch,name) values(%s,%s,%s,%s,%s,%s)",
                (u["shop"], i, digest(token), u["id"], b, name),
            )
            return dict(shop=u["shop"], branch=b, id=i, token=token)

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
                try:
                    with c.transaction():
                        require(
                            cmd.branch == u["branch"] and cmd.kind != "transfer",
                            "فرع غير مصرح",
                            403,
                        )
                        require(not ids.intersection(blocked), "حركة سابقة تحتاج مراجعة", 409)
                        result = post(c, u, cmd)
                        ack.append(dict(id=cmd.id, seq=result["seq"], payload=result["payload"]))
                except (HTTPException, UniqueViolation) as e:
                    blocked.update(ids)
                    conflicts.append(dict(id=cmd.id, reason=getattr(e, "detail", "كود مكرر")))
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
                "select seq,command,kind,payload,posted from events where seq>%s and (payload->>'branch'=%s or payload->>'destination'=%s or kind in ('price','alias','add','import')) order by seq limit 100",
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
