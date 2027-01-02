"""Stocklith web workspace. Serve UI and API on the same origin."""

from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4, UUID
from collections import defaultdict, deque
import re, shutil, os, time, secrets, hmac, threading
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.errors import UniqueViolation
from .store import db, one, digest, password, scope, permit, post, branch, lock, event
from . import authority
from .domain import require, Login, Signup, Command, Member


def create_app():
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    origin = os.environ["STOCK_ORIGIN"].rstrip("/")
    secure = origin.startswith("https://")
    if not secure and not origin.startswith(("http://127.0.0.1:", "http://localhost:")):
        raise ValueError("Use HTTPS")
    attempts = defaultdict(deque)
    mutex = threading.Lock()

    @api.middleware("http")
    async def protect(r: Request, call):
        if (
            r.method not in ("GET", "HEAD")
            and r.headers.get("origin") != origin
            and not (
                r.url.path.startswith("/v1/sync/")
                and r.headers.get("authorization", "").startswith("Bearer ")
            )
        ):
            return JSONResponse({"detail": "مصدر غير مسموح"}, 403)
        if r.method == "POST":
            size = r.headers.get("content-length", "")
            if not size.isdigit() or int(size) > (
                8000000 if r.url.path in ["/v1/preview", "/v1/ocr"] else 1000000
            ):
                return JSONResponse({"detail": "حجم الطلب غير صالح"}, 413)
        if r.url.path in ("/v1/signup", "/v1/login", "/v1/ask", "/v1/preview", "/v1/ocr"):
            with mutex:
                now = time.monotonic()
                q = attempts[(r.client.host, r.url.path)]
                while q and now - q[0] > 60:
                    q.popleft()
                if len(q) >= 20:
                    return JSONResponse({"detail": "حاول بعد دقيقة"}, 429)
                q.append(now)
        result = await call(r)
        result.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
            }
        )
        return result

    from fastapi.exceptions import RequestValidationError

    @api.exception_handler(RequestValidationError)
    async def invalid(r, e):
        return JSONResponse({"detail": "راجع المدخلات المطلوبة"}, 422)

    @api.exception_handler(UniqueViolation)
    async def duplicate(r, e):
        return JSONResponse({"detail": "الكود أو الاسم مستخدم بالفعل"}, 409)

    @contextmanager
    def user(r, device=False):
        with db() as c:
            auth = r.headers.get("authorization", "")
            if device and auth.startswith("Bearer "):
                try:
                    shop = UUID(r.headers["x-shop"])
                except (KeyError, ValueError):
                    raise HTTPException(401)
                scope(c, shop)
                u = one(
                    c,
                    "select u.id,u.shop,u.role,d.branch,d.id as device from devices d join users u on u.id=d.uid and u.shop=d.shop where d.token=%s and d.active and d.expires>now() and u.active for share",
                    digest(auth[7:]),
                )
            else:
                u = one(
                    c,
                    "select u.id,u.shop,u.role,coalesce(u.staff_login,u.login) login from users u join sessions s on s.uid=u.id where s.token=%s and s.expires>now() and u.active for share",
                    digest(r.cookies.get("stock", "")),
                )
            require(u, "سجّل الدخول", 401)
            # A second tab may have replaced the shared session cookie.
            require(
                r.headers.get("x-stock-account", str(u["id"])) == str(u["id"]), "الحساب اتغير", 401
            )
            scope(c, u["shop"])
            yield c, u

    def session(c, res, uid):
        token = secrets.token_urlsafe(32)
        c.execute(
            "insert into sessions values(%s,%s,now()+interval '8 hours')", (digest(token), uid)
        )
        res.set_cookie(
            "stock", token, secure=secure, httponly=True, samesite="strict", max_age=28800
        )
        return {"ok": True}

    @api.get("/ready")
    def ready():
        with db() as c:
            require(
                one(
                    c,
                    """select to_regclass('stock.products') is not null
                    and to_regclass('stock.sync_conflicts') is not null
                    and to_regclass('stock.counter_binding') is not null
                    and to_regclass('stock.counter_requests') is not null
                    and exists(select 1 from information_schema.columns where table_schema='stock'
                                and table_name='users' and column_name='staff_login')
                    and exists (select 1 from information_schema.columns where table_schema='stock'
                                and table_name='imports' and column_name='review') as ready""",
                )["ready"],
                "Database schema unavailable",
                503,
            )
            return {"ready": True}

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/v1/config")
    def config():
        return dict(
            signup=os.getenv("STOCK_SIGNUP", "closed"),
            ocr=bool(shutil.which("tesseract")),
            max_mb=4 if os.getenv("STOCK_API_ONLY") else 8,
        )

    @api.post("/v1/signup")
    def signup(x: Signup, res: Response):
        mode = os.getenv("STOCK_SIGNUP")
        require(mode in ("invite", "open"), "التسجيل مقفول حاليًا", 403)
        key = digest(x.invitation.strip())
        if mode == "invite":
            require(
                x.invitation.strip()
                and any(
                    hmac.compare_digest(key, h) for h in os.getenv("STOCK_INVITES", "").split(",")
                ),
                "راجع دعوة التجربة",
                403,
            )
            require(re.fullmatch(r"[^@\s]+@[^@\s]+[.][^@\s]+", x.login), "اكتب بريد المالك", 422)
        with db() as c:
            require(x.shop.strip())
            s, i = uuid4(), uuid4()
            scope(c, s)
            c.execute("insert into shops(id,name) values(%s,%s)", (s, x.shop))
            if mode == "invite":
                require(
                    one(
                        c,
                        "insert into redeemed(digest,shop) values(%s,%s) on conflict do nothing returning shop",
                        key,
                        s,
                    ),
                    "الدعوة مستخدمة",
                    409,
                )
            c.execute(
                "insert into users values(%s,%s,%s,%s,'owner',true)",
                (i, s, x.login.casefold(), password(x.password)),
            )
            c.execute("insert into branches values(%s,%s,'الرئيسي')", (s, uuid4()))
            return session(c, res, i)

    @api.post("/v1/login")
    def login(x: Login, res: Response):
        with db() as c:
            if x.shop_id is not None:
                u = one(
                    c,
                    "select id,password from users where shop=%s and staff_login=%s and active and role<>'owner'",
                    x.shop_id,
                    x.login.casefold(),
                )
            else:
                u = one(
                    c,
                    "select id,password from users where login=%s and staff_login is null and active",
                    x.login.casefold(),
                )
            stored = u["password"] if u else "0" * 32 + ":" + "0" * 128
            require(
                hmac.compare_digest(password(x.password, stored.split(":")[0]), stored) and u,
                "راجع بيانات الدخول",
                401,
            )
            return session(c, res, u["id"])

    @api.post("/v1/logout")
    def logout(r: Request, res: Response):
        with db() as c:
            removed = c.execute(
                "delete from sessions where token=%s and uid::text=coalesce(%s,uid::text)",
                (digest(r.cookies.get("stock", "")), r.headers.get("x-stock-account")),
            )
            require(removed.rowcount or not r.headers.get("x-stock-account"), "الحساب اتغير", 401)
        res.delete_cookie("stock")
        return {"ok": True}

    @api.get("/v1/me")
    def me(r: Request):
        with user(r) as (c, u):
            return dict(
                **u,
                counter=bool(authority.binding(c)),
                **one(c, "select name,seq from shops where id=%s", u["shop"]),
                branches=c.execute("select id,name from branches order by name").fetchall(),
            )

    @api.post("/v1/staff")
    def staff(r: Request, x: Member):
        with user(r) as (c, u):
            permit(u, "owner")
            uid = uuid4()
            scoped = os.getenv("STOCK_SIGNUP") == "invite" or bool(authority.binding(c))
            label = x.login.casefold()
            c.execute(
                "insert into users(id,shop,login,password,role,active,staff_login) values(%s,%s,%s,%s,%s,true,%s)",
                (
                    uid,
                    u["shop"],
                    str(uid) if scoped else label,
                    password(x.password),
                    x.role,
                    label if scoped else None,
                ),
            )
            return {"id": uid}

    @api.get("/v1/team")
    def team(r: Request):
        with user(r) as (c, u):
            permit(u, "owner")
            return dict(
                sequence=one(c, "select seq from shops where id=%s", u["shop"])["seq"],
                users=c.execute(
                    "select id,coalesce(staff_login,login) login,role,active,staff_login is not null scoped from users where shop=%s",
                    (u["shop"],),
                ).fetchall(),
                conflicts=c.execute("""select device,command,kind,reason,seen,count(*) over() as total
                    from sync_conflicts order by seen desc,device,command limit 25""").fetchall(),
                devices=c.execute(
                    "select d.id,d.name,d.branch,d.active,d.expires,s.seen,s.cursor,s.last_conflicts from devices d left join sync_status s on (d.shop,d.id)=(s.shop,s.device)"
                ).fetchall(),
            )

    @api.post("/v1/revoke/{uid}")
    def revoke(r: Request, uid: UUID):
        with user(r) as (c, u):
            permit(u, "owner")
            c.execute(
                "update users set active=false where id=%s and shop=%s and role!='owner'",
                (uid, u["shop"]),
            )
            c.execute("update devices set active=false where id=%s or uid=%s", (uid, uid))
            return {"ok": True}

    @api.post("/v1/branches")
    def new_branch(r: Request, name: str):
        with user(r) as (c, u):
            permit(u, "owner")
            require(0 < len(name.strip()) <= 80)
            lock(c, u)
            authority.unlinked(c)
            require(os.getenv("STOCK_SIGNUP") != "invite", "محل واحد في التجربة", 409)
            b = uuid4()
            c.execute("insert into branches values(%s,%s,%s)", (u["shop"], b, name.strip()))
            c.execute(
                "insert into balances(shop,branch,product,qty) select shop,%s,id,0 from products",
                (b,),
            )
            event(c, u, uuid4(), "", "branch", dict(branch=str(b), name=name))
            return {"id": b}

    @api.get("/v1/products")
    def products(r: Request, b: UUID, q: str = "", offset: int = 0):
        with user(r) as (c, u):
            branch(c, b)
            require(0 <= offset and len(q) <= 200)
            q = q.strip()
            # A full SKU is unique per tenant. Avoid scanning descriptions for a barcode.
            query = """select p.*,a.qty,a.version as rev,count(*) over() as matches
                from products p join balances a on (a.shop,a.product)=(p.shop,p.id)
                where p.shop=%s and a.branch=%s """
            rows = []
            if q:
                # Prefer a plain equality index. The existing folded unique index
                # still defines identity, including codes stored in mixed case.
                rows = c.execute(
                    query + "and p.code<>'' and p.code=%s", (u["shop"], b, q)
                ).fetchall()
                if not rows:
                    rows = c.execute(
                        query + "and p.code<>'' and lower(p.code)=lower(%s)", (u["shop"], b, q)
                    ).fetchall()
            if rows:
                rows = rows[offset:]
            else:
                values = [u["shop"], b]
                if q:
                    query += "and strpos(lower(concat_ws(' ',p.name,p.code,p.brand,p.category,p.attrs::text)),lower(%s))>0 "
                    values.append(q)
                rows = c.execute(
                    query + "order by p.name,p.id limit 60 offset %s", [*values, offset]
                ).fetchall()
            if u["role"] not in ("owner", "manager"):
                for x in rows:
                    x.pop("cost")
                    x.pop("attrs")
            return rows

    @api.get("/v1/products/{pid}")
    def product_by_id(r: Request, pid: UUID, b: UUID):
        with user(r) as (c, u):
            permit(u, "owner", "manager")
            branch(c, b)
            row = one(
                c,
                """select p.*,a.qty,a.version as rev from products p join balances a
                       on (a.shop,a.product)=(p.shop,p.id) where a.branch=%s and p.id=%s""",
                b,
                pid,
            )
            require(row, "الصنف غير موجود", 404)
            return row

    @api.post("/v1/commands")
    def command(r: Request, x: Command, res: Response):
        with user(r) as (c, u):
            lock(c, u)
            if link := authority.binding(c):
                res.status_code = 202
                return authority.queue(c, u, x, link)
            result = post(c, u, x)
            if u["role"] == "seller":
                for line in result["payload"]["lines"]:
                    line.pop("cost", None)
            return result

    @api.get("/v1/events")
    def events(r: Request, b: UUID):
        with user(r) as (c, u):
            permit(u, "owner", "manager")
            branch(c, b)
            return c.execute(
                "select command,kind,payload,seq,posted from events where payload->>'branch'=%s or payload->>'destination'=%s order by seq desc limit 100",
                (str(b), str(b)),
            ).fetchall()

    @api.get("/v1/export")
    def export(r: Request):
        with user(r) as (c, u):
            permit(u, "owner")
            lock(c, u)
            return {
                t: c.execute("select * from " + t).fetchall()
                for t in ("branches", "products", "balances", "events")
            }

    from .imports import routes as imports
    from .sync import routes as sync
    from .intelligence import routes as intelligence

    imports(api, user)
    sync(api, user)
    authority.routes(api, user)
    intelligence(api, user)
    if os.getenv("STOCK_API_ONLY"):
        return api
    api.mount(
        "/", StaticFiles(directory=Path(__file__).resolve().parents[2] / "apps/web", html=True)
    )
    return api
