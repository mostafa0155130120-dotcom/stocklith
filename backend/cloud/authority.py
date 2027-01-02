"""One opt-in issuing counter. The web records intent, never a second receipt."""

from uuid import UUID
from fastapi import Request
from psycopg.types.json import Jsonb
from .domain import Command, require
from .store import branch, digest, lock, one, permit

MOVES = {"sale", "return", "count", "price", "purchase"}


def binding(c):
    return one(c, "select device,branch from counter_binding")


def unlinked(c):
    require(not binding(c), "المحل مربوط بكاشير. العملية دي موقوفة على الويب", 409)


def actor_can(u, kind):
    return u and (u["role"] in ("manager", "owner") or (kind == "sale" and u["role"] == "seller"))


def queue(c, u, cmd, link):
    branch(c, cmd.branch)
    require(cmd.branch == link["branch"] and cmd.kind in MOVES, "الحركة غير مدعومة بعد الربط", 409)
    require(actor_can(u, cmd.kind), "الصلاحية غير كافية", 403)
    require(
        not cmd.item
        and not cmd.destination
        and not cmd.occurred_at
        and cmd.lines
        and len({x.product for x in cmd.lines}) == len(cmd.lines)
    )
    require(cmd.kind != "return" or cmd.original, "حدد إيصال البيع")
    require(cmd.kind != "purchase" or (cmd.supplier and cmd.reference))
    require(
        not one(
            c,
            "select 1 from events where command=%s and not exists(select 1 from counter_requests where command=%s)",
            cmd.id,
            cmd.id,
        ),
        "معرف مستخدم",
        409,
    )
    h = digest(cmd.model_dump_json())
    c.execute(
        """insert into counter_requests(shop,device,actor,command,body,fingerprint)
    values(%s,%s,%s,%s,%s,%s) on conflict(shop,command) do nothing""",
        (u["shop"], link["device"], u["id"], cmd.id, Jsonb(cmd.model_dump(mode="json")), h),
    )
    row = one(
        c, "select actor,fingerprint,status,reason from counter_requests where command=%s", cmd.id
    )
    require(
        row["actor"] == u["id"] and row["fingerprint"] == h, "رقم الطلب مستخدم بمحتوى مختلف", 409
    )
    return dict(command=cmd.id, status=row["status"], reason=row["reason"])


def check_device(c, u):
    link = binding(c)
    require(
        link and link["device"] == u.get("device") and link["branch"] == u["branch"],
        "جهاز غير مصرح",
        403,
    )


def issued_by(c, u, cmd):
    """Attribute a projection to the confirmed actor. An ACK retry retains this value."""
    link = binding(c)
    if not link:
        return u
    check_device(c, u)
    require(cmd.kind in MOVES, "عملية غير مصرح بها", 403)
    pending = one(c, "select * from counter_requests where command=%s for update", cmd.id)
    if not pending:
        return u
    require(
        pending["device"] == u["device"] and pending["status"] in ("executing", "confirmed"),
        "الطلب غير متاح",
        409,
    )
    source = Command.model_validate(pending["body"])
    require(
        (source.kind, source.branch, source.original) == (cmd.kind, cmd.branch, cmd.original)
        and len(source.lines) == len(cmd.lines),
        "إيصال مختلف",
        409,
    )
    for x, y in zip(source.lines, cmd.lines, strict=True):
        require(
            (x.product, x.qty, x.version, x.price_version)
            == (y.product, y.qty, y.version, y.price_version),
            "بنود مختلفة",
            409,
        )
        if cmd.kind in ("purchase", "price"):
            from .domain import cents

            require(cents(x.cost) == cents(y.cost), "سعر مختلف", 409)
    c.execute("update counter_requests set status='confirmed' where command=%s", (cmd.id,))
    return dict(u, id=pending["actor"])


def routes(api, user):
    @api.get("/v1/counter")
    def freshness(r: Request):
        with user(r) as (c, u):
            return (
                one(
                    c,
                    """select s.seen,d.active and d.expires>now() enabled,
              (select max(posted) from events) last_posted,
              (select count(*) from counter_requests where status in ('waiting','executing') and (actor=%s or %s)) pending
              from counter_binding b join devices d on (d.shop,d.id)=(b.shop,b.device)
              left join sync_status s on (s.shop,s.device)=(b.shop,b.device)""",
                    u["id"],
                    u["role"] == "owner",
                )
                or {}
            )

    @api.get("/v1/requests")
    def requests(r: Request, offset: int = 0):
        with user(r) as (c, u):
            require(offset >= 0)
            return c.execute(
                """select q.command,q.status,q.reason,q.created,q.body->>'kind' kind,e.seq,
            e.payload->>'total' total,q.actor from counter_requests q left join events e using(shop,command)
            where q.actor=%s or %s order by q.position desc limit 50 offset %s""",
                (u["id"], u["role"] == "owner", offset),
            ).fetchall()

    @api.post("/v1/requests/{cmd}/cancel")
    def cancel(r: Request, cmd: UUID):
        with user(r) as (c, u):
            lock(c, u)
            require(
                one(
                    c,
                    "update counter_requests set status='cancelled' where command=%s and status='waiting' and (actor=%s or %s) returning command",
                    cmd,
                    u["id"],
                    u["role"] == "owner",
                ),
                "لا يمكن إلغاء طلب قيد التنفيذ",
                409,
            )
            return {"status": "cancelled"}

    @api.post("/v1/sync/next")
    def claim(r: Request):
        with user(r, True) as (c, u):
            lock(c, u)
            check_device(c, u)
            q = one(
                c,
                "select * from counter_requests where device=%s and status in ('waiting','executing') order by position limit 1 for update",
                u["device"],
            )
            if not q:
                return {}
            actor = one(
                c,
                "select id,role from users where shop=%s and id=%s and active for share",
                u["shop"],
                q["actor"],
            )
            if not actor_can(actor, q["body"]["kind"]):
                if q["status"] == "waiting":
                    c.execute(
                        "update counter_requests set status='rejected',reason='الصلاحية ملغاة' where command=%s",
                        (q["command"],),
                    )
                    return {}
                return {"command": q["command"], "denied": True}
            c.execute(
                "update counter_requests set status='executing' where command=%s", (q["command"],)
            )
            return {
                "command": q["command"],
                "body": q["body"],
                "actor": q["actor"],
                "device": q["device"],
            }

    @api.post("/v1/sync/reject/{cmd}")
    def reject(r: Request, cmd: UUID, reason: str):
        with user(r, True) as (c, u):
            lock(c, u)
            check_device(c, u)
            reasons = {
                "stock": "غير متاح",
                "permission": "الصلاحية ملغاة",
                "stale": "تغير السعر أو الرصيد",
                "invalid": "راجع الحركة أو الإيصال الأصلي",
            }
            require(reason in reasons)
            require(
                one(
                    c,
                    "update counter_requests set status='rejected',reason=%s where command=%s and device=%s and status in ('executing','rejected') returning command",
                    reasons[reason],
                    cmd,
                    u["device"],
                ),
                "الطلب غير متاح",
                409,
            )
            return {"status": "rejected"}
