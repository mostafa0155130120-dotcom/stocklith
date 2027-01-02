from pathlib import Path
import hmac
import sys, os, json, re, gzip, hashlib, secrets, subprocess, time, threading, io, datetime, webbrowser, urllib.request

root = Path(__file__).resolve().parent
os.chdir(root)
tools = root / "runtime"
sys.path[:0] = [str(tools / "main"), str(tools / "lib"), str(tools / "extra")]
import psycopg, uvicorn, openpyxl
from rapidfuzz import fuzz, process
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles

home = root / ("testdata" if "--test" in sys.argv else "data")
home.mkdir(exist_ok=True)
testing = "--test" in sys.argv
port = 18643 if testing else 18651
if testing and "--isolated-qa" in sys.argv:
    port = {"A": 18644, "B": 18645, "catalog": 18643}[os.getenv("STOCKLITH_LAB", "catalog")]
cookie_name = "malek31" if not testing else f"stocklith_qa_{port}"
url = f"http://127.0.0.1:{port}"


def pack(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False)


from postgres_store import connect


def database():
    return connect(
        home,
        tools,
        {18643: 18666, 18644: 18664, 18645: 18665}[port]
        if testing and "--isolated-qa" in sys.argv
        else port,
    )


from classification import norm, groups, classify
import validation as guard
import catalog_search as brain
import catalogue, retrieval, mobile, assistant as assistant_local, inventory as inventory_service
import supply
import tempfile, wave
import offline, asyncio
from fastapi import WebSocket
from contextvars import ContextVar

access = ContextVar("access", default="manager")
principal = ContextVar("principal", default="local")
actor = ContextVar("actor", default="الكمبيوتر")
pairing = mobile.Pairing(home)
license_info = offline.entitlement(home)
ram = offline.capacity()

semantic = None


def make(x, position=None):
    classify(x)
    catalogue.refine(x, position, norm)
    x["original"] = [x.get("qty"), x.pop("store", 0)]
    x["qty"] = sum(x["original"]) if None not in x["original"] else None
    x["origin"] = next(
        (
            w
            for w in "ياباني كوري صيني تايواني تايلاندي ماليزي هندي تركي الماني مصري".split()
            if norm(w) in norm(x["brand"])
        ),
        "",
    )
    x["vehicle"] = next(
        (
            w
            for w in "دبابة لاف ايسوزو شيفروليه نيسان تويوتا ميتسوبيشي مازدا سوزوكي هيونداي فيرنا داتسون جامبو".split()
            if norm(w) in norm(x["name"])
        ),
        "",
    )
    x["rev"] = 0
    return x


state = {"part": {}, "log": {}, "config": {}, "chat": {}}
state["bill"] = {}
parts, logs, config, chats, bills = state.values()
lock = threading.RLock()


def put(kind, x):
    db.execute(
        "INSERT INTO records VALUES (%s,%s,%s::jsonb) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body",
        (kind, x["id"], pack(x)),
    )


def reload():
    for table in state.values():
        table.clear()
    for k, i, x in db.execute("SELECT kind,id,body FROM records ORDER BY id"):
        state[k][i] = x
    rebuild()
    if semantic:
        semantic.rebuild(parts, home / "embeddings.npz")


keys = {}
vectors = {}


def grams(s):
    return {s[i : i + 2] for i in range(len(s) - 1)}


vocabulary = set()


def index(x):
    x.pop("suggestedCategory", None)
    if x.get("cat") == "غير مصنف":
        proposal = {"name": x["name"]}
        classify(proposal)
        if proposal["cat"] != "غير مصنف":
            x["suggestedCategory"] = proposal["cat"] + " • " + proposal["sub"]
    if x.get("cat") == "الإضاءة" and re.search(r"فواني\s+(?:ال)?رشاش", norm(x["name"])):
        x["suggestedCategory"] = "الموتور • رشاشات"
    vocabulary.update(norm(str(x.get("name", "")) + " " + str(x.get("alias", ""))).split())
    vectors[x["id"]] = grams(norm(x["name"]))
    keys[x["id"]] = norm(
        " ".join(
            str(x.get(k, ""))
            for k in "name code brand origin vehicle alias cat sub fits years model alternatives".split()
        )
    )
    brain.catalog.add(x)
    keys[x["id"]] += " " + " ".join(sorted(brain.catalog.docs[x["id"]]))
    inventory_service.lex.add(x["id"], keys[x["id"]])


def rebuild():
    brain.catalog = brain.Catalogue()
    inventory_service.lex.clear()
    vocabulary.clear()
    keys.clear()
    vectors.clear()
    for x in parts.values():
        index(x)


def init():
    global db, semantic
    db = database()
    guard.initialize_identity(home)
    reload()
    items = json.loads(gzip.decompress(Path("catalog.gz").read_bytes()))
    if not parts:
        opening = Path("opening.gz")
        use_opening = port == 18651 and opening.is_file()
        if use_opening:
            saved = json.loads(gzip.decompress(opening.read_bytes()))
            require(
                saved and all("rev" in x and "id" in x and "qty" in x for x in saved),
                "راجع نسخة افتتاح المخزون",
            )
        with db.cursor().copy("COPY records FROM STDIN") as cp:
            if use_opening:
                for x in saved:
                    cp.write_row(("part", x["id"], pack(x)))
            else:
                for i, x in enumerate(items, 1):
                    cp.write_row(("part", i, pack(dict(make(x, i), id=i))))
        reload()
    if not (home / "classification-v2").exists():
        (home / "before-classification.gz").write_bytes(snapshot())
        with db.transaction():
            for i, x in parts.items():
                if x.get("method") or x["cat"] not in ("غير مصنف", "قطع متنوعة"):
                    continue
                position = (
                    i
                    if i <= len(items)
                    and x.get("source") == items[i - 1]["source"]
                    and x["name"] == items[i - 1]["name"]
                    else None
                )
                if x.get("rev") and x["cat"] != "غير مصنف":
                    continue
                catalogue.refine(x, position, norm)
                put("part", x)
        rebuild()
        (home / "classification-v2").touch()
    try:
        semantic = retrieval.Index()
        semantic.rebuild(parts, home / "embeddings.npz")
    except Exception:
        semantic = None
    backup = home / ("backup-" + str(datetime.date.today()) + ".gz")
    if not backup.exists():
        backup.write_bytes(snapshot())


def snapshot():
    return guard.snap(sys.modules[__name__])


def require(ok, msg):
    if not ok:
        raise HTTPException(400, msg)


def search(q, filters={}, limit=25, offset=0, scope=None):
    return brain.search(sys.modules[__name__], q, filters, limit, offset, scope)


def favorite_path():
    return home / ("favorites-" + hashlib.sha256(principal.get().encode()).hexdigest() + ".json")


def read_favorites():
    path = favorite_path()
    if path.exists():
        return set(json.loads(path.read_text()))
    # Legacy favourites belong to the original owner only.
    user = config.get(1)
    if user and principal.get() == (
        user.get("uid") or hashlib.sha256(user["salt"].encode()).hexdigest()
    ):
        return {x["id"] for x in parts.values() if x.get("fav")}
    return set()


def ranked(q, filters={}, limit=25, offset=0, scope=None):
    favorites = read_favorites()
    query = norm(q).replace("كلاتش", "دبرياج").replace("كلتش", "دبرياج")
    shortages = inventory_service.shortage_plan(parts) if filters.get("mode") == "ناقص" else {}
    query = " ".join(
        {
            "الزيت": "زيت",
            "الهوا": "هواء",
            "هوا": "هواء",
            "المياه": "مياه",
            "مصباح": "لمبه",
            "مصابيح": "لمبه",
            "انوار": "فانوس",
            "بلفلاتر": "فلتر",
            "دبرياجات": "دبرياج",
            "طاسات": "طاسات",
            "البنزين": "بنزين",
            "الفرامل": "فرامل",
            "الموتور": "موتور",
            "الدبرياج": "دبرياج",
        }.get(w, w)
        for w in query.split()
    )
    inferred = False
    if re.search("تنقي|تنضف|ينقي|تصف[يى]|تنظف|ينضف|ينظف|تنقيه", query):
        substance = next((v for v in ("زيت", "هواء", "بنزين", "جاز", "تكييف") if v in query), None)
        if substance:
            query = "فلتر " + substance
            inferred = True
    if re.search("تنور|ينور|اضاءه|ينورلي", query) and re.search("طريق|بالليل|قدام|ليل", query):
        query = "فانوس كشاف"
        inferred = True
    query = re.sub(r"\b(?:ديسكات|دسكات)\b", "دسك", query)
    query = re.sub(r"\b(?:تيوتا|تويتا)\b", "تويوتا", query)
    words = query.split()
    qvec = grams(query)
    mode = filters.get("mode")
    rows = []
    fuzzy = {}
    if query.startswith("#") and query[1:].isdigit() and scope is None:
        scope = [int(query[1:])]
    for i in scope if scope is not None else parts:
        if i not in parts:
            continue
        x = parts[i]
        if bool(x.get("archived")) != (mode == "أرشيف"):
            continue
        if filters.get("origin") and brain.catalog.origins[i] != filters["origin"]:
            continue
        if any(
            filters.get(k) and filters[k] != x.get(k) for k in ("cat", "sub", "brand", "vehicle")
        ):
            continue
        if filters.get("max") and (not x.get("price") or x["price"] > float(filters["max"])):
            continue
        qty = x["qty"]
        if (
            mode == "متاح"
            and not qty
            or mode == "ناقص"
            and i not in shortages
            or mode == "نفد"
            and qty != 0
            or mode == "مفضلة"
            and i not in favorites
            or mode == "مراجعة"
            and not x.get("review")
            or mode == "تصنيف تقديري"
            and not x.get("method", "").startswith("تقديري")
        ):
            continue
        text = keys[i]
        code = norm(x["code"]).replace(" ", "")
        if query.startswith("#"):
            if query != "#" + str(i):
                continue
            score = 200
        elif code and q.strip().casefold() == x["code"].strip().casefold():
            score = 220
        elif query and query == norm(x.get("alias")):
            score = 190
        elif query and query.replace(" ", "") == code:
            score = 180
        elif all(w in text for w in words):
            title = norm(x["name"])
            score = 135 if query and title.startswith(query) else 110
            if query and not all(w in text.split() for w in words) and not title.startswith(query):
                score = 76
        else:
            if len(query) >= 3 and not re.search("[0-9]", query):
                fuzzy[i] = text
            continue
        rows.append((score + bool(qty) * 4 + bool(x["price"]), i))
    if query and sum(s >= 100 for s, i in rows) < 25:
        for text, score, i in process.extract_iter(
            query, fuzzy, scorer=fuzz.WRatio, score_cutoff=42
        ):
            vec = vectors[i]
            cosine = len(vec & qvec) / max(1, (len(vec) * len(qvec)) ** 0.5)
            prefix = fuzz.ratio(query, " ".join(text.split()[: len(words)]))
            rank = score * 0.28 + prefix * 0.52 + cosine * 20
            if prefix >= 82 or rank >= 65:
                rows.append((min(99, max(prefix, rank + 12) + bool(parts[i]["qty"])), i))
    semantic_ids = set()
    if semantic and fuzzy and not scope and query and not any(c.isdigit() for c in query):
        scores = dict(semantic.nearest(query, 36))
        present = {i for score, i in rows}
        rows = [
            (
                score + min(3, max(0, (scores.get(i, 0) - 0.8) * 22))
                if score >= 100
                else min(99, score + (4 if i in scores else 0)),
                i,
            )
            for score, i in rows
        ]
        for i, similarity in scores.items():
            if i not in present and i in fuzzy and similarity >= 0.79:
                semantic_ids.add(i)
                rows.append((min(96, 68 + (similarity - 0.79) * 160), i))
    rows.sort(key=lambda r: (-r[0], r[1]))
    if rows and rows[0][0] >= 190:
        rows = [r for r in rows if r[0] >= 190]
    if inferred and any(score >= 100 for score, i in rows):
        rows = [(score, i) for score, i in rows if score >= 100]
    if query and not inferred:

        def rerank(pair):
            score, i = pair
            title = norm(parts[i]["name"])
            overlap = len(set(words) & set(title.split()))
            return (
                score >= 180,
                score >= 100,
                score
                + inventory_service.lex.score(i, words)
                + overlap * 4
                + 6 * (query == title)
                + 12 * (query in title)
                + 5 * int(query in norm(parts[i].get("alias")))
                + 8 * (query == norm(parts[i].get("sub")))
                + int(bool(parts[i]["qty"])),
            )

        rows.sort(key=rerank, reverse=True)
    if filters.get("sort"):
        rows.sort(key=lambda r: parts[r[1]].get("price") or 1e12)
    if query:
        rows = [r for r in rows if r[0] >= 100] + [r for r in rows if r[0] < 100][:12]
    return dict(
        count=len(rows),
        items=[
            dict(
                parts[i],
                fav=i in favorites,
                need=shortages.get(i),
                similar=inferred or score < 100,
                semantic=inferred or i in semantic_ids,
            )
            for score, i in rows[offset : offset + limit]
        ],
    )


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
sessions = guard.Sessions()


@app.middleware("http")
async def auth(req, call):
    brain.owner.set(
        hashlib.sha256(
            str(
                req.cookies.get(cookie_name)
                if req.scope["server"][1] == port
                else req.cookies.get("mobile")
            ).encode()
        ).hexdigest()
    )
    if int(req.headers.get("content-length") or 0) > 110000000:
        return JSONResponse({"detail": "الملف كبير"}, 413)
    local = req.scope["server"][1] == port
    if not local:
        if not config:
            return Response(status_code=403)
        if not license_info["active"]:
            return JSONResponse({"detail": "محتاج تفعيل"}, 403)
        access.set(pairing.role_for(req) or "viewer")
        device = pairing.devices.get(mobile.digest(req.cookies.get("mobile", "")), {})
        principal.set("mobile-" + brain.owner.get())
        actor.set(device.get("name", "موبايل") + " " + device.get("id", "")[:4])
        return await pairing.handle(req, call)
    access.set("manager")
    if (
        req.headers.get("host") != url[7:]
        or req.method == "POST"
        and req.headers.get("origin") != url
    ):
        return Response(status_code=403)
    if req.url.path == "/api/license" or (
        req.url.path == "/api/activate" and not license_info["active"]
    ):
        return await call(req)
    if not license_info["active"] and req.url.path.startswith("/api/"):
        return JSONResponse({"detail": "محتاج تفعيل"}, 403)
    user = sessions.get(req.cookies.get(cookie_name))
    if req.url.path.startswith("/api/") and req.url.path != "/api/login" and not user:
        return JSONResponse({"detail": "اكتب كلمة المرور"}, 401)
    if user:
        if req.headers.get("x-workspace", brain.owner.get()) != brain.owner.get():
            return JSONResponse({"detail": "الحساب اتغير، افتح الصفحة من جديد"}, 409)
        if user["id"] != 1 and (
            req.url.path.startswith("/api/upload/restore")
            or req.url.path
            in (
                "/api/staff",
                "/api/shop",
                "/api/backup",
                "/api/recovery",
                "/api/mobile",
                "/api/pair-status",
                "/api/activate",
            )
        ):
            return JSONResponse({"detail": "للصاحب فقط"}, 403)
        if req.method == "POST" and req.url.path != "/api/login":
            user["idle"] = time.monotonic() + 1800
        principal.set(user["uid"])
        access.set(user["role"])
        actor.set(user["name"] + " • الكمبيوتر")
        path = req.url.path
        if (
            user["role"] != "manager"
            and path.startswith("/api/")
            and path
            not in (
                "/api/info",
                "/api/search",
                "/api/related",
                "/api/logout",
                "/api/version",
                "/api/login",
                "/api/sync3",
                "/api/field-scope",
            )
            and not (
                user["role"] == "seller"
                and path in ("/api/change", "/api/prepare", "/api/commit", "/api/receipt")
            )
        ):
            return JSONResponse({"detail": "صلاحية المدير مطلوبة"}, 403)
    response = await call(req)
    if req.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/api/login")
def login(b: dict):
    with lock:
        return guard.login(sys.modules[__name__], b)


@app.post("/api/logout")
def logout(req: Request):
    if sessions.get(req.cookies.get(cookie_name), {}).get("id") == 1:
        pairing.stop(forget=False)
    sessions.discard(req.cookies.get(cookie_name))


def notebook_id():
    return hashlib.sha256(
        ((home / "shop-id").read_text() + ":" + principal.get()).encode()
    ).hexdigest()


@app.get("/api/field-scope")
def field_scope():
    return JSONResponse(dict(scope=notebook_id()), headers={"Cache-Control": "no-store"})


@app.get("/api/info")
def info(req: Request):
    with lock:
        facets = {
            k: sorted({x[k] for x in parts.values() if x.get(k)})
            for k in ["cat", "origin", "vehicle"]
        }
        facets["cat"] = sorted(set(facets["cat"]))
        facets["origin"] = sorted(set(brain.catalog.origins.values()))
        facets["subs"] = {
            c: sorted({x["sub"] for x in parts.values() if x["cat"] == c}) for c in facets["cat"]
        }
        admin = access.get() == "manager"
        store = home / "sync-store"
        if not store.exists():
            store.write_text(secrets.token_hex(16))
        draft_id = hashlib.sha256((store.read_text() + ":" + principal.get()).encode()).hexdigest()
        return dict(
            **facets,
            lastRecovery=(home / "recovery-verified").read_text("ascii")
            if admin and (home / "recovery-verified").is_file()
            else None,
            draftId=draft_id,
            draftKey=hmac.new(
                (home / "db.key").read_bytes(), ("order-draft:" + draft_id).encode(), "sha256"
            ).hexdigest(),
            workspace=brain.owner.get(),
            owner=sessions.get(req.cookies.get(cookie_name), {}).get("id") == 1,
            user=actor.get(),
            role=access.get(),
            shop=offline.profile(home),
            ram=ram,
            licenseKind=license_info.get("kind", ""),
            embeddings=len(parts),
            semanticReady=semantic is not None,
            locked=bool(config),
            history=list(logs.values())[-120:][::-1] if admin else [],
            chats=[x for x in chats.values() if x.get("account") == notebook_id()][-250:]
            if admin
            else [],
            ai=model_ready(),
            counts={
                c: sum(x["cat"] == c and not x.get("archived") for x in parts.values())
                for c in facets["cat"]
            },
        )


@app.post("/api/search")
def lookup(b: dict):
    with lock:
        result = search(b.get("q", ""), b, b.get("limit", 25), b.get("offset", 0))
        if access.get() != "manager":
            result["suggestions"] = [public_part(x) for x in result.get("suggestions", [])]
            result["items"] = [public_part(x) for x in result["items"]]
        return result


def public_part(x):
    return {
        k: v
        for k, v in x.items()
        if k not in ("cost", "note", "original", "source", "lastCost", "supplier")
    }


@app.post("/api/change")
def change(b: dict):
    if b.get("op") == "مفضلة":
        with lock:
            x = parts.get(b.get("id"))
            require(x and not x.get("archived"), "اختار صنف موجود")
            values = read_favorites() ^ {x["id"]}
            path = favorite_path()
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(sorted(values)))
            tmp.replace(path)
            return dict(
                op="مفضلة",
                after=dict(
                    x if access.get() == "manager" else public_part(x), fav=x["id"] in values
                ),
            )
    if access.get() != "manager":
        require(access.get() == "seller" and b.get("op") == "خصم", "العملية دي للمدير")
        b = {k: b[k] for k in ("op", "id", "rev", "n") if k in b}
    with lock:
        with db.transaction():
            e = write_change(b)
        x = e["after"]
        parts[x["id"]] = x
        logs[e["id"]] = e
        index(x)
        if semantic:
            semantic.update(x)
        return (
            e
            if access.get() == "manager"
            else dict(id=e["id"], op=e["op"], after=public_part(e["after"]))
        )


def write_change(b, event_id=None, *, purchase=False):
    guard.change(sys.modules[__name__], b)
    op = b["op"]
    old = parts.get(b.get("id"))
    require(old or op == "إضافة", "اختار الصنف")
    if old:
        require(op != "إضافة" and old["rev"] == b.get("rev"), "البيانات اتغيرت، افتح الصنف من جديد")
    x = dict(old) if old else dict(id=max(parts, default=0) + 1, rev=0, source="يدوي")
    if op == "تراجع" and not event_id:
        require(not logs[b["event"]].get("group"), "ارجع العملية المجمعة بالكامل من السجل")
    if old and old.get("archived"):
        require(op in ("أرشفة", "تراجع", "مفضلة"), "الصنف مؤرشف")
    if op in ("تعديل", "إضافة"):
        for (
            k
        ) in "name code cat sub brand alias origin vehicle note place years model family".split():
            x[k] = str(b["item"].get(k, x.get(k, "")) or "").strip()
        for k in ("qty", "price", "cost"):
            x[k] = b["item"].get(k, x.get(k))
        require(
            x.get("cost") is None or type(x["cost"]) in (int, float) and 0 <= x["cost"] < 1e10,
            "راجع الشراء",
        )
        x["cat"] = x["cat"] or "غير مصنف"
        x["specific"] = bool(b["item"].get("specific", x.get("specific")))
        require(bool(x["name"]), "اكتب اسم القطعة")
        if op == "إضافة":
            if x["code"]:
                require(
                    not any(
                        y["code"].casefold() == x["code"].casefold() and not y.get("archived")
                        for y in parts.values()
                    ),
                    "الكود مسجل، راجع القطعة قبل الإضافة",
                )
            identity = lambda item: tuple(
                norm(item.get(k, ""))
                for k in ("name", "code", "brand", "origin", "vehicle", "model", "years")
            )
            require(
                not any(
                    identity(item) == identity(x) and not item.get("archived")
                    for item in parts.values()
                ),
                "الصنف بنفس الاسم والكود والنوع موجود بالفعل",
            )
        if "minimum" in b["item"]:
            x["minimum"] = int(b["item"]["minimum"] or 0)
            require(0 <= x["minimum"] < 100000, "راجع حد التنبيه")
        for k in ("alternatives", "fits"):
            if k in b["item"]:
                x[k] = b["item"][k]
        x["sub"] = x["sub"] or "أخرى"
        x["review"] = "" if x["price"] and x["qty"] != None else "راجع الرصيد أو السعر"
    elif op == "تراجع":
        event = logs[b["event"]]
        require(not event.get("undoOf"), "الحركة دي تراجع بالفعل")
        if event["after"] != old:
            require(
                event_id
                and event.get("kind") == "بيع"
                and dict(event["after"], rev=old["rev"]) == old,
                "في تعديل أحدث على الصنف",
            )
            tail = [
                r for r in logs.values() if r["id"] > event["id"] and r["after"]["id"] == old["id"]
            ]
            require(
                tail
                and len(tail) % 2 == 0
                and all(
                    r.get("saleGroup") == event["group"]
                    and r.get("reversed")
                    and u.get("undoOf") == r["id"]
                    for r, u in zip(tail[::2], tail[1::2])
                ),
                "في حركة مستقلة بعد البيع، راجع السجل",
            )
        x = dict(event["before"]) if event["before"] else dict(old, archived=True)
    elif op == "جرد":
        x["qty"] = b["n"]
    elif op == "أرشفة":
        x["archived"] = not old.get("archived")
    elif op == "مفضلة":
        x["fav"] = not old.get("fav")
    elif op == "سعر":
        require(type(b.get("price")) in (int, float) and b["price"] > 0, "اكتب السعر الجديد")
        x["price"] = b["price"]
    else:
        require(op in ("زيادة", "خصم") and type(b["n"]) == int and b["n"] > 0, "راجع العدد")
        require(x["qty"] != None, "حدد الرصيد من تعديل الأول")
        x["qty"] += b["n"] * (1 if op == "زيادة" else -1)
        if b.get("price"):
            x["price"] = b["price"]
    if purchase and op == "زيادة" and b.get("unit"):
        x["cost"] = b["unit"]
    require(
        x["qty"] == None or type(x["qty"]) == int and 0 <= x["qty"] < 1e9,
        "الرصيد مش كفاية أو العدد غلط",
    )
    require(
        x["price"] == None or type(x["price"]) in (float, int) and 0 <= x["price"] < 1e10,
        "السعر غير صالح",
    )
    if op in ("تعديل", "إضافة") and not old:
        x.setdefault("minimum", 0)
    x["rev"] = (old or {}).get("rev", 0) + 1
    e = dict(
        device=actor.get(),
        id=event_id or max(logs, default=0) + 1,
        op=op,
        before=old,
        after=x,
        time=datetime.datetime.now(guard.cairo).isoformat(timespec="seconds"),
    )
    if op == "تراجع":
        e["undoOf"] = b["event"]
    put("part", x)
    put("log", e)
    return e


@app.post("/api/recovery")
def protected_backup(b: dict):
    import recovery

    try:
        data = recovery.export_kit(sys.modules[__name__], b.get("phrase"))
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return Response(
        data, media_type="application/octet-stream", headers={"Cache-Control": "no-store"}
    )


@app.get("/api/backup")
def backup():
    with lock:
        return Response(snapshot(), media_type="application/octet-stream")


@app.get("/api/excel")
def excel():
    wb = openpyxl.Workbook(write_only=True)
    wb.properties.title = offline.profile(home)["name"]
    ws = wb.create_sheet("المخزون")
    ws.append(
        "الصنف الكود النوع السعر الرصيد القسم الفرعي المنشأ العربية المسميات المكان الملاحظات".split()
    )
    for x in list(parts.values()):
        if x.get("archived"):
            continue
        row = []
        for k in "name code brand price qty cat sub origin vehicle alias place note".split():
            v = x.get(k)
            cell = openpyxl.cell.WriteOnlyCell(ws, value=v)
            if isinstance(v, str):
                cell.data_type = "s"
            row.append(cell)
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/octet-stream")


pending = {}


@app.post("/api/upload/{mode}")
async def upload(mode: str, req: Request):
    raw = await req.body()
    require(len(raw) < 100_000_000, "الملف كبير")
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(inventory_service.stage, sys.modules[__name__], mode, raw)


@app.post("/api/import")
def commit(b: dict):
    return inventory_service.accept(sys.modules[__name__], b)


engine_port = 11497 if (offline.engine / "ollama.exe").exists() else 11434
ollama = f"http://127.0.0.1:{engine_port}/api/"
model = "qwen3.5:4b"


def model_ready():
    try:
        return model in urllib.request.urlopen(ollama + "tags", timeout=1).read().decode()
    except OSError:
        return False


def generate(prompt, schema, photo=None):
    params = dict(
        model=model,
        prompt=prompt,
        stream=False,
        think=False,
        format=schema,
        options=dict(num_ctx=2048, temperature=0, num_predict=150),
    )
    if photo:
        params["images"] = [photo.split(",")[-1]]
    reply = json.load(urllib.request.urlopen(ollama + "generate", pack(params).encode(), timeout=5))
    return json.loads(reply["response"])


import orders, paper

orders_api = orders.Orders(sys.modules[__name__])

from invoice_api import register_invoice_routes

register_invoice_routes(app, sys.modules[__name__])


@app.get("/api/version")
def version():
    return [len(parts), max(logs, default=0)]


@app.post("/api/related")
def related(b: dict):
    x = parts[b["id"]]

    def linked(a, z):
        return bool(norm(z.get("code"))) and norm(z["code"]) in [
            norm(t) for t in re.split("[,،;]", a.get("alternatives", ""))
        ]

    def family(t):
        return norm(t["name"]).split("(")[0].strip()

    result = []
    for y in list(parts.values()):
        if y["id"] == x["id"] or y.get("archived"):
            continue
        if x.get("family") and x["family"] == y.get("family"):
            reason = "بديل مؤكد"
        elif linked(x, y) or linked(y, x):
            reason = "بديل مسجل"
        elif x["code"] and norm(x["code"]).replace(" ", "") == norm(y["code"]).replace(" ", ""):
            reason = "نفس الكود"
        elif x["name"] and family(x) == family(y):
            reason = "نفس الاسم"
        else:
            continue
        result.append(dict(y, reason=reason))
    if access.get() != "manager":
        result = [public_part(y) for y in result]
    return sorted(result, key=lambda v: v["reason"])[:40]


assistant = assistant_local.Assistant(sys.modules[__name__])


@app.post("/api/chat/delete")
def delete_conversation(b: dict):
    topic = str(b.get("thread") or "")
    require(topic and b.get("confirm") is True, "أكد حذف المحادثة")
    with lock:
        ids = [
            i
            for i, x in chats.items()
            if x.get("account") == notebook_id() and x.get("thread") == topic
        ]
        require(ids, "مفيش محادثة بالحساب ده")
        db.execute("DELETE FROM records WHERE kind='chat' AND id=ANY(%s)", (ids,))
        for i in ids:
            chats.pop(i)
        brain.states.pop((brain.owner.get(), topic), None)
        for token, (_, data) in list(assistant.pending.items()):
            if data.get("_owner") == (brain.owner.get(), topic):
                assistant.pending.pop(token, None)
    return True


@app.post("/api/chat")
def chat(b: dict):
    brain.thread.set(str(b.get("thread") or "main")[:64])
    return brain.route(sys.modules[__name__], b)


@app.post("/api/mobile")
def mobile_mode(b: dict):
    if b.get("decision"):
        return pairing.decision(b)
    if b.get("revoke"):
        return pairing.revoke(b["revoke"])
    if b.get("start"):
        return pairing.start(app, testing, b)
    pairing.stop()
    return True


@app.get("/api/pair-status")
def pair_status():
    return pairing.status()


@app.get("/api/license")
def license_status():
    return dict(license_info, setup=not config, profileExists=(home / "shop.json").exists())


@app.post("/api/activate")
def activate(b: dict):
    global license_info
    license_info = offline.entitlement(home, b)
    return license_info


@app.post("/api/shop")
def shop_config(b: dict):
    return offline.set_profile(home, b)


@app.post("/api/handoff")
def handoff(b: dict):
    import base64

    raw = base64.b64decode(b["photo"].split(",")[-1], validate=True)
    require(len(raw) < 6000000, "الصورة كبيرة")
    with pairing.lock:
        pairing.latest = paper.render(raw)[0]
        pairing.counter += 1
    return True


@app.get("/api/inbox")
def inbox():
    with pairing.lock:
        return dict(photo=pairing.latest, counter=pairing.counter)


@app.websocket("/live")
async def live(ws: WebSocket):
    local = ws.scope["server"][1] == port

    def allowed():
        origin = url if local else pairing.origin
        return (
            license_info["active"]
            and ws.headers.get("origin") == origin
            and ws.headers.get("host") == origin.split("://")[-1]
            and (ws.cookies.get(cookie_name) in sessions if local else bool(pairing.role_for(ws)))
        )

    if not allowed():
        await ws.close(code=1008)
        return
    await ws.accept()
    prev = None
    try:
        while allowed():
            value = [len(parts), max(logs, default=0), pairing.counter if local else 0]
            if value != prev:
                await ws.send_json(value)
                prev = value
            try:
                incoming = await asyncio.wait_for(ws.receive(), timeout=0.65)
                if incoming["type"] == "websocket.disconnect":
                    return
            except asyncio.TimeoutError:
                pass
        await ws.close(code=1008)
    except (OSError, RuntimeError):
        pass


guard.routes(sys.modules[__name__])
inventory_service.routes(app, sys.modules[__name__])
supply.register(app, sys.modules[__name__])


@app.get("/reader/{asset}")
def phone_reader(asset: str):
    dist = tools / "vision/node_modules/tesseract.js/dist"
    files = {n: dist / n for n in ("worker.min.js", "tesseract.min.js")}
    files["core.js"] = tools / "vision/node_modules/tesseract.js-core/tesseract-core-lstm.wasm.js"
    for lang in ("eng", "ara"):
        key = lang + ".traineddata.gz"
        files[key] = tools / "languages" / key
    if asset not in files:
        raise HTTPException(404)
    return FileResponse(
        files[asset],
        media_type="application/javascript"
        if asset.endswith(".js")
        else "application/octet-stream",
    )


app.mount("/", StaticFiles(directory="web", html=True))
if __name__ == "__main__":
    if (root / "recovery" / "pending").exists():
        raise SystemExit("Incomplete update. Run the trusted updater first.")
    try:
        if urllib.request.urlopen(url, timeout=0.4).status == 200:
            webbrowser.open(url)
            sys.exit()
    except OSError:
        pass
    init()
    child = None
    if port not in (18644, 18645) and not model_ready() and engine_port == 11497:
        child = offline.launch(home, engine_port)
    if "--test" not in sys.argv and "--quiet" not in sys.argv:
        if engine_port == 11434 and not model_ready():
            exe = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/ollama.exe"
            if exe.exists():
                subprocess.Popen([exe, "serve"], creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Timer(1.3, lambda: webbrowser.open(url)).start()

    def periodic_backup():
        while True:
            time.sleep(60)
            license_info.update(offline.entitlement(home))
            if not license_info["active"] and pairing.server:
                pairing.stop()
            if time.localtime().tm_min != 0:
                continue
            try:
                with lock:
                    raw = snapshot()
                dest = home / ("backup-" + str(datetime.date.today()) + ".gz")
                tmp = dest.with_suffix(".tmp")
                tmp.write_bytes(raw)
                tmp.replace(dest)
                for old in sorted(home.glob("backup-????-??-??.gz"))[:-30]:
                    old.unlink()
            except OSError:
                continue

    threading.Thread(target=periodic_backup, daemon=True).start()
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, access_log=False)
    finally:
        if child:
            child.terminate()
