"""Request-local SQL transactions. No Windows imports or shared catalogue state."""

from contextlib import contextmanager
import os, hashlib, secrets
from uuid import uuid4
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from .domain import require, cents
from backend.inventory.classification import classify, norm


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password(value, salt=None):
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + ":"
        + hashlib.scrypt(
            value.encode(), salt=salt.encode(), n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024
        ).hex()
    )


@contextmanager
def db():
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5) as c:
        c.execute("SET LOCAL search_path=stock")
        require(
            not c.execute(
                "select rolsuper or rolbypassrls as unsafe from pg_roles where rolname=current_user"
            ).fetchone()["unsafe"],
            "Unsafe DB role",
            503,
        )
        yield c


def scope(c, shop):
    c.execute("select set_config('stock.tenant',%s,true)", (str(shop),))


def one(c, sql, *args):
    return c.execute(sql, args).fetchone()


def lock(c, u):
    return one(c, "select seq from shops where id=%s for update", u["shop"])["seq"]


def permit(u, *roles):
    require(u["role"] in roles, "الصلاحية غير كافية", 403)


def branch(c, b):
    require(one(c, "select id from branches where id=%s", b), "الفرع غير موجود", 404)


def recorded(c, u, cmd, h):
    existing = one(c, "select * from events where command=%s", cmd)
    if existing:
        require(existing["actor"] == u["id"] and existing["digest"] == h, "رقم الحركة مستخدم", 409)
    return existing


def event(c, u, cmd, h, kind, body):
    seq = one(c, "update shops set seq=seq+1 where id=%s returning seq", u["shop"])["seq"]
    return one(
        c,
        "insert into events(shop,seq,command,actor,kind,digest,payload) values(%s,%s,%s,%s,%s,%s,%s) returning *",
        u["shop"],
        seq,
        cmd,
        u["id"],
        kind,
        h,
        Jsonb(body),
    )


def remember_category(c, u, name, category):
    if norm(name):
        c.execute(
            "insert into category_feedback(shop,label,category) values(%s,%s,%s) on conflict(shop,label) do update set category=excluded.category",
            (u["shop"], norm(name), category),
        )


def product(c, u, b, p):
    category = p.category
    if not category:
        x = dict(name=p.name)
        classify(x)
        category = x["cat"]
    from backend.domain.contracts import canonical_code

    if p.code:
        code = canonical_code(p.code)
        require(
            code
            and not any(
                canonical_code(row["code"]) == code
                for row in c.execute("select code from products where code<>''")
            ),
            "راجع كود الصنف",
            409,
        )
    pid = uuid4()
    price, cost = cents(p.price), cents(p.cost)
    c.execute(
        "insert into products(shop,id,name,code,category,brand,price,cost,attrs) values(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (u["shop"], pid, p.name, p.code, category, p.brand, price, cost, Jsonb(p.attrs)),
    )
    c.execute(
        "insert into balances(shop,branch,product,qty) select shop,id,%s,case when id=%s then %s::integer else 0 end from branches",
        (pid, b, p.qty),
    )
    return dict(product=str(pid), qty=p.qty, after=p.qty, price=price, cost=cost, name=p.name)


def post(c, u, cmd):
    from datetime import datetime

    permit(u, "owner", "manager", "seller") if cmd.kind == "sale" else permit(u, "owner", "manager")
    lock(c, u)
    branch(c, cmd.branch)
    h = digest(cmd.model_dump_json())
    old = recorded(c, u, cmd.id, h)
    if old:
        return old
    kind = cmd.kind
    if cmd.occurred_at:
        try:
            stamp = datetime.fromisoformat(cmd.occurred_at)
            require(stamp.tzinfo and 2000 <= stamp.year <= 2100)
        except ValueError:
            require(False, "توقيت غير صالح")
    body = dict(branch=str(cmd.branch), occurred_at=cmd.occurred_at, lines=[], total=0)
    if kind == "add":
        require(cmd.item and not cmd.lines)
        body["lines"] = [product(c, u, cmd.branch, cmd.item)]
        return event(c, u, cmd.id, h, kind, body)
    require(cmd.lines and len({x.product for x in cmd.lines}) == len(cmd.lines) and not cmd.item)
    if kind == "transfer":
        require(cmd.destination and cmd.branch != cmd.destination)
        branch(c, cmd.destination)
        body["destination"] = str(cmd.destination)
    if kind == "purchase":
        require(cmd.supplier and cmd.reference, "حدد المورد ورقم الفاتورة")
        require(
            not one(
                c,
                "select 1 from events where kind='purchase' and lower(payload->>'supplier')=lower(%s) and lower(payload->>'reference')=lower(%s)",
                cmd.supplier,
                cmd.reference,
            ),
            "فاتورة مكررة",
            409,
        )
        body.update(supplier=cmd.supplier, reference=cmd.reference)
    if kind == "return":
        sale = one(c, "select payload from events where command=%s and kind='sale'", cmd.original)
        require(sale and sale["payload"]["branch"] == str(cmd.branch), "راجع إيصال البيع", 409)
        body["original"] = str(cmd.original)
    for line in cmd.lines:
        pid = line.product
        row = one(
            c,
            "select p.name,p.category,p.price,p.cost,p.version as pv,b.qty,b.version from balances b join products p on (p.shop,p.id)=(b.shop,b.product) where branch=%s and product=%s for update",
            cmd.branch,
            pid,
        )
        require(row, "الصنف غير موجود", 404)
        require(
            (line.version, line.price_version) == (row["version"], row["pv"]),
            "اتغيرت البيانات، راجع الحركة",
            409,
        )
        before = row["qty"]
        n = line.qty
        require(kind in ["count", "price", "alias", "category"] or n > 0)
        price, cost = row["price"], row["cost"]
        after = before
        if kind in ("sale", "purchase", "return", "transfer"):
            require(before is not None, "الرصيد محتاج جرد", 409)
            after = before + (-n if kind in ("sale", "transfer") else n)
            require(0 <= after <= 100000000, "راجع الرصيد المتاح", 409)
        if kind == "sale":
            require(price and price > 0, "سعر البيع مش مسجل")
        if kind == "purchase":
            cost = cents(line.cost)
            require(cost is not None)
            c.execute("update products set cost=%s,version=version+1 where id=%s", (cost, pid))
        if kind == "return":
            sold = next((x for x in sale["payload"]["lines"] if x["product"] == str(pid)), None)
            returned = one(
                c,
                "select coalesce(sum((x->>'qty')::bigint),0) as n from events, jsonb_array_elements(payload->'lines') x where kind='return' and payload->>'original'=%s and x->>'product'=%s",
                str(cmd.original),
                str(pid),
            )["n"]
            require(sold and n + returned <= sold["qty"], "المرتجع أكبر من المتبقي", 409)
            price, cost = sold["price"], sold["cost"]
        if kind == "transfer":
            require(
                one(
                    c,
                    "update balances set qty=qty+%s,version=version+1 where branch=%s and product=%s and qty is not null and qty<=100000000-%s returning qty",
                    n,
                    cmd.destination,
                    pid,
                    n,
                ),
                "راجع رصيد الفرع الآخر",
                409,
            )
        if kind == "count":
            after = n
        if kind == "price":
            price = cents(line.cost)
            require(price and price > 0)
            c.execute("update products set price=%s,version=version+1 where id=%s", (price, pid))
        if kind == "alias":
            require(cmd.reference)
            c.execute(
                "update products set attrs=attrs||jsonb_build_object('alias',%s::text),version=version+1 where id=%s",
                (cmd.reference, pid),
            )
            body["alias"] = cmd.reference
        if kind == "category":
            require(len(cmd.lines) == 1 and n == 0 and 0 < len(cmd.reference) <= 80, "راجع القسم")
            body.update(old_category=row["category"], category=cmd.reference)
            c.execute(
                "update products set category=%s,version=version+1 where id=%s",
                (cmd.reference, pid),
            )
            remember_category(c, u, row["name"], cmd.reference)
        if kind not in ("price", "alias", "category"):
            c.execute(
                "update balances set qty=%s,version=version+1 where branch=%s and product=%s",
                (after, cmd.branch, pid),
            )
        body["lines"].append(
            dict(
                product=str(pid),
                name=row["name"],
                qty=n,
                price=price,
                cost=cost,
                before=before,
                after=after,
                old_price=row["price"],
            )
        )
        if kind in ("sale", "purchase", "return"):
            body["total"] += n * (cost if kind == "purchase" else price)
    return event(c, u, cmd.id, h, kind, body)
