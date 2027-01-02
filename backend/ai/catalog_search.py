"""Catalogue evidence and bounded conversational state. No writes via generated text."""

from collections import defaultdict, Counter
from contextvars import ContextVar
import re, time, secrets, threading, math
from decimal import Decimal

owner = ContextVar("owner", default="desktop")
thread = ContextVar("thread", default="main")
states = {}
mutex = threading.RLock()
countries = {
    "ياباني": "يابان ياباني يبانى يباني japan japanese jpn",
    "كوري": "كوري كوريا كورى korea korean kor",
    "صيني": "صين صيني صينى china chinese chn prc",
    "تايلاندي": "تايلند تايلاندي تايلندي تيلاندي تيلندي تايلاند thailand thai",
    "تايواني": "تيوان تايوان تايواني تيواني تايونى تيوانى taiwan taiwanese twn",
    "ألماني": "المانيا الماني المانى germany german",
    "تركي": "تركيا تركي تركى turkey turkish turkiye",
    "ماليزي": "ماليزيا ماليزي ماليزى malaysia malaysian",
    "مصري": "مصري مصر مصرى egypt egyptian",
    "هندي": "هند هندي هندي india indian",
    "إيطالي": "ايطالي ايطاليا italian italy",
    "فرنسي": "فرنسا فرنسي france french",
    "أمريكي": "امريكي امريكا usa american",
    "إندونيسي": "اندونيسيا اندونيسي indonesia",
    "إسباني": "اسباني اسبانيا spain spanish",
    "إنجليزي": "انجليزي انجلترا england uk english",
    "برازيلي": "برازيل برازيلي brazil",
    "روسي": "روسي روسيا russia",
}


def normalize_raw(t):
    return re.sub(
        "[^a-z0-9ء-ي#]+",
        " ",
        re.sub(
            "[ـ\u064b-\u065f]",
            "",
            str(t or "").lower().translate(str.maketrans("أإآىة٠١٢٣٤٥٦٧٨٩", "ااايه0123456789")),
        ),
    ).strip()


def normal(t):
    text = normalize_raw(t)
    text = re.sub(r"\b(?:هاي اس|هايس|هياس|هاى اس)\b", "هايس", text)
    return re.sub(r"\bهاي لوكس\b", "هايلوكس", text)


aliases = {
    v: k
    for k, words in countries.items()
    for w in normal(words).split()
    for v in (w, "ال" + w, w + "ه", "ال" + w + "ه")
}
aliases.update({"و" + k: v for k, v in list(aliases.items()) if k.startswith("ال") or len(k) > 2})


def origin(x):
    txt = normal(str(x.get("origin") or "") + " " + str(x.get("brand") or ""))
    found = {aliases[w] for w in re.findall("[a-z]+|[ء-ي]+", txt) if w in aliases}
    if len(found) == 1:
        return found.pop()
    return "متعارض" if found else "غير محدد"


cars = set(
    normal(
        "لانوس فيرنا كورولا تويوتا نيسان صني ياريس اوبترا افيو اكسنت النترا كيا هوندا دايو هيونداي مازدا شيفروليه سوزوكي اسبيرانزا مرسيدس هيونداي رينو بيجو كروز لاف دبابة ايسوزو داتسون ميتسوبيشي جامبو ماتريكس لانسر اوبل سكودا سيات جين  سيفيك تيجو شاهين فيات جيلي مرسيدس"
    ).split()
)
parts = (
    set(
        normal(
            "رفرف فانوس تيل فلتر دسك دبرياج طرمبة مياه زيت بنزين فرامل كشاف بوجيه ردياتير سير مقص باب مراية اكصدام كبوت بلي جوان كرسي مساعدين مساعد اسطوانة عوامة كوع وش سلندر علبة دركسيون بستم موتور كبالن كوبلن دبابة صوفة لمبة بطاحة طنبورة فتيس خرطوم جلدة جلبة دينامو مارش بامبر زجاج شنطة اكرة دلاية شبكة رومان بلف سلك حساس"
        ).split()
    )
    - cars
)
cars.update("هايس هايلوكس ديمكس فيجو يورفان ميكروباص مكروباص".split())
parts.update("ماستر واير رشاشات اسطوانه كاتينه خارجي داخلي".split())
# A vehicle name is lexical evidence, never an assertion about fitment.
makes = set(
    "تويوتا نيسان كيا هوندا دايو هيونداي مازدا شيفروليه سوزوكي اسبيرانزا مرسيدس رينو بيجو ايسوزو ميتسوبيشي اوبل سكودا سيات فيات جيلي".split()
)
cars.update(
    "ريو سيراتو لوجان سويفت سانديرو داستر سبورتاج بيكانتو ارمادا سيلفي جولف ميجان سبارك اكسيل اكسنت كابتيفا".split()
)
generations = set("بومه شارك كريستاله بطه".split())
fit_keys = ("car", "variant", "generation", "model", "year", "side", "end")
search_keys = ("part", *fit_keys, "description")
dirs = {"يمين": "side", "شمال": "side", "امامي": "end", "خلفي": "end"}
fix = {
    "بره": "خارجي",
    "برا": "خارجي",
    "خارجيه": "خارجي",
    "جوه": "داخلي",
    "جوا": "داخلي",
    "داخليه": "داخلي",
    "مرايات": "مرايه",
    "كاتينا": "كاتينه",
    "كبالن": "كوبلن",
    "سيراطو": "سيراتو",
    "هايلكس": "هايلوكس",
    "ديماكس": "ديمكس",
    "يميين": "يمين",
    "ايمن": "يمين",
    "الايمن": "يمين",
    "يمينى": "يمين",
    "يسار": "شمال",
    "ايسر": "شمال",
    "قدام": "امامي",
    "امام": "امامي",
    "قدامي": "امامي",
    "ورا": "خلفي",
    "وراء": "خلفي",
    "خلف": "خلفي",
    "تيوتا": "تويوتا",
    "تويوطه": "تويوتا",
    "تويتا": "تويوتا",
    "توي وتا": "تويوتا",
    "توتيوتا": "تويوتا",
    "هيونداى": "هيونداي",
    "فيرنه": "فيرنا",
    "لانص": "لانوس",
    "كلاتش": "دبرياج",
    "كلتش": "دبرياج",
    "دبرياش": "دبرياج",
    "ديسك": "دسك",
    "فوانيس": "فانوس",
    "فلاتر": "فلتر",
    "رفارف": "رفرف",
    "طلمبه": "طرمبه",
    "طلمبات": "طرمبه",
    "طرمبات": "طرمبه",
    "ميه": "مياه",
    "هوا": "هواء",
    "تيواني": "تايواني",
    "تايلندي": "تايلاندي",
    "بوجيهات": "بوجيه",
    "مرايه": "مرايه",
    "مرآة": "مرايه",
    "اكصدامات": "اكصدام",
    "بامبر": "اكصدام",
}


def word(w):
    for direction in ("امامي", "خلفي"):
        if re.fullmatch(r"و?(?:ال)?" + direction + "ه?", w):
            return direction
    for prefix in ("ولل", "وبال", "وال", "لل", "بال", "ل", "و"):
        if w.startswith(prefix):
            stem = fix.get(w[len(prefix) :], w[len(prefix) :])
            if stem in cars or stem in dirs or stem in parts or stem in generations:
                return stem
    if w.startswith("و") and fix.get(w[1:], w[1:]) in parts:
        w = w[1:]
    if w.startswith("وال") and w[3:] in dirs.keys() | cars | parts:
        w = w[1:]
    if w.startswith("ال") and w not in cars and w not in aliases and len(w) > 4:
        w = w[2:]
    w = fix.get(w, w)
    if w.endswith("ه") and w[:-1] in dirs:
        w = w[:-1]
    return w


def terms(t):
    return [word(w) for w in normal(t).split()]


def ckey(t):
    return re.sub(
        r"\s+",
        "",
        str(t or "").strip().casefold().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")),
    )


from followups import constraints, calculation
from contracts import canonical_code as recode, ChatRequest


class Catalogue:
    def __init__(self):
        self.full = defaultdict(set)
        self.names = defaultdict(set)
        self.canonical = defaultdict(set)
        self.docs = {}
        self.posts = defaultdict(set)
        self.codes = defaultdict(set)
        self.raw = {}
        self.origins = {}
        self.vehicles = Counter()
        self.written = {}
        self.declared = {}

    def add(self, x):
        i = x["id"]
        if i in self.raw:
            for w in self.docs[i]:
                self.posts[w].discard(i)
            self.codes[self.raw[i][0]].discard(i)
            self.names[self.raw[i][2]].discard(i)
            self.full[self.raw[i][3]].discard(i)
            self.canonical[recode(self.raw[i][0])].discard(i)
            self.vehicles.subtract(self.raw[i][1])
        code = ckey(x.get("code"))
        vehicles = terms(x.get("vehicle")) + [
            w for w in terms(x.get("model")) if w.isalpha() and len(w) > 2 and w not in generations
        ]
        name = normal(x["name"])
        full = normal(x["name"] + " " + str(x.get("code") or ""))
        self.full[full].add(i)
        self.raw[i] = (code, vehicles, name, full)
        self.names[name].add(i)
        if recode(code):
            self.canonical[recode(code)].add(i)
        self.vehicles.update(vehicles)
        self.origins[i] = origin(x)
        doc = set(
            terms(
                " ".join(
                    str(x.get(k) or "")
                    for k in ("name", "alias", "vehicle", "model", "years", "brand", "code", "fits")
                )
            )
        )
        self.written[i] = set(terms(x.get("name")))
        self.declared[i] = set(
            terms(" ".join(str(x.get(k) or "") for k in ("vehicle", "model", "years", "fits")))
        )
        for a, b in re.findall(
            r"(?<![\w-])((?:19|20)\d\d)\s*[-–—/]\s*((?:19|20)\d\d)(?![\w-])",
            str(x.get("years") or "") + " " + str(x.get("name") or ""),
        ):
            if 0 <= int(b) - int(a) < 50:
                target = (
                    self.declared[i]
                    if a in self.declared[i] and b in self.declared[i]
                    else self.written[i]
                )
                target.update(map(str, range(int(a), int(b) + 1)))
                doc.update(target)
        self.docs[i] = doc
        for w in doc:
            self.posts[w].add(i)
        if code:
            self.codes[code].add(i)

    def hascar(self, w):
        return w in cars or self.vehicles[w] > 0 and w not in parts

    def token(self, w):
        stem = word(w)
        if self.hascar(stem) or stem in parts or stem in dirs or stem in generations:
            return stem
        for prefix in ("ولل", "لل", "وال", "بال", "ل", "ال"):
            if w.startswith(prefix):
                candidate = word(w[len(prefix) :])
                if self.hascar(candidate) or (prefix in ("ولل", "لل") and candidate in self.posts):
                    return candidate
        return stem

    def parse(self, q):
        ent = {}
        piece = []
        for w in normal(q).split():
            if w in aliases:
                ent["origin"] = aliases[w]
                continue
            raw = w
            w = self.token(w)
            if w in generations:
                ent["generation"] = w
            elif w in dirs:
                ent[dirs[w]] = w
            elif self.hascar(w):
                if ent.get("car") in makes and w not in makes:
                    ent["variant"] = w
                elif w in makes and ent.get("car") and ent["car"] not in makes:
                    ent["variant"] = ent["car"]
                    ent["car"] = w
                else:
                    ent["car"] = w
            elif re.fullmatch("(19|20)[0-9]{2}", w):
                ent["year"] = w
            elif w in parts:
                piece.append(w)
            elif re.fullmatch("[a-z]+[0-9]+[a-z0-9]*|[0-9]+[a-z]+", w):
                ent["model"] = w
            elif (
                raw.startswith(("لل", "ولل"))
                and len(raw) >= 5
                and raw
                not in {
                    "للبيع",
                    "للعربيه",
                    "للزبون",
                    "للمحل",
                    "للموديل",
                    "للاتنين",
                    "للقطعه",
                    "للنوع",
                }
            ):
                # Unseen attached target. Never silently drop it and broaden the search.
                ent["variant"] = w if w != raw else raw.split("لل", 1)[1]
        if piece:
            ent["part"] = " ".join(dict.fromkeys(piece))
        return ent

    def valid(self, i, ent):
        if ent.get("origin") and self.origins[i] != ent["origin"]:
            return False
        doc = self.docs[i]
        for k in (*fit_keys, "part"):
            if k in ent and not set(ent[k].split()) <= doc:
                return False
        return True

    def evidence(self, i, ent):
        """Check explicit vehicle data first; a SKU/brand token cannot prove compatibility."""
        requested = {ent[k] for k in fit_keys if ent.get(k)}
        if not requested:
            return ""
        fields = self.declared[i]
        year_fields = {w for w in fields if re.fullmatch("(?:19|20)[0-9]{2}", w)}
        if ent.get("year") and year_fields and ent["year"] not in year_fields:
            return None
        title = self.written[i]
        if year_fields:
            title_years = {w for w in title if re.fullmatch("(?:19|20)[0-9]{2}", w)}
            if title_years and title_years.isdisjoint(year_fields):
                return None
        for category in (makes, cars - makes, generations, {"يمين", "شمال"}, {"امامي", "خلفي"}):
            declared = fields & category
            named = title & category
            if declared and named and declared.isdisjoint(named):
                return None
            if declared and not (requested & category) <= declared:
                return None
        if not requested <= self.written[i] | fields:
            return None
        return "حقول العربية" if requested <= fields else "اسم القطعة"


catalog = Catalogue()


def search(s, q, filters, limit, offset, scope):
    from matching import search as retrieve

    return retrieve(catalog, s, q, filters, limit, offset, scope)


filler = set(
    normal(
        "ومنه متاح يركب اللي عايز انا عندي عندك عندنا معاك محتاج عايز عاوز عاوزة عايزه حضرتك يا ملك الملك طيب طب ممكن لو سمحت لوحده معلش بقولك ايه طيب فيه في عندكم موجود موجوده متوفر متوفره بكام سعر اسعار اسعارهم سعرهم سعره سعرها تمنه رصيد الرصيد انواع نوع انواعه منه منها من بتاع بتاعت دول بين عند حضرتك هل ولا لا كام كده هات هاتلي وريني شوفلي شوف ابحث دور على القطعه قطعة عربيه عربية موديل سنة الجديد عندكو لوحدها اي قولي قوللي بكامهم مقارنة قارن بينهم فرق الفرق ارخص واحد هم ايه واسعارهم وبكام كميه الكمية المتاح المتاحه طبعا و يا ريس باشا معلش عندنا"
    ).split()
)


def action_words(norm):
    return re.search(r"\b(بيع|بعت|نقص|خصم|زود|جرد|رجع|اشتريت|استلمت|اخصم|خد|عدل|خلي)\b", norm)


def route(s, b: ChatRequest):
    msg = b.get("text")
    s.require(isinstance(msg, str) and 0 < len(msg.strip()) <= 500, "اكتب الطلب")
    key = (owner.get(), thread.get())
    with mutex:
        now = time.monotonic()
        for k in list(states):
            if states[k]["at"] < now - 3600:
                states.pop(k)
        previous = states.get(key, {})
        prev = previous.get("filters", {})
    ctx = b.get("context", [])[:12]
    ctx = [i for i in ctx if type(i) == int and i in s.parts and not s.parts[i].get("archived")]
    # An explicit selection can restrict a total. The last page of chat results
    # is only a sample and must not become an inventory-wide denominator.
    selection = set(ctx) if b.get("context") and b.get("contextIsSelection", True) is True else None
    if not ctx and b.get("continue", True):
        ctx = [
            i for i in previous.get("ids", []) if i in s.parts and not s.parts[i].get("archived")
        ]
    a = s.assistant
    norm = normal(msg)
    clean, social = s.assistant_local.conversation.route(norm)
    clean = clean or norm
    ent = catalog.parse(clean)
    token = b.get("token")
    if token:
        pend = a.pending.get(token)
        if not pend or pend[1].get("_owner") != key:
            return a.record(msg, "الطلب مش تابع للمحادثة دي أو انتهت صلاحيته.", op="توضيح", ids=ctx)
        if norm in (
            "ايوه",
            "ايوا",
            "اه",
            "ماشي",
            "تمام",
            "اوك",
            "ايوه اكد",
            "اكد",
            "اكد العمليه",
            "موافق",
            "نفذ",
            "الغاء",
            "الغي",
            "لا",
        ) or re.match(r"^(لا )?(قصدي|خليها) ", norm):
            return s.inventory_service.route(s, b)
        a.pending.pop(token, None)
    if norm in ("موضوع جديد", "نبدا من جديد", "انسي اللي فات"):
        states.pop(key, None)
        return a.record(msg, "تمام، نبدأ من جديد.", op="دردشة")
    if re.search(
        r"\b(?:متبعش|ماتبعش|متخصمش|متزودش|بلاش بيع|ما تبيعش|مش عايز ابيع|متعملش|متغيرش|مش هبيع|الغاء العمليه)\b",
        norm,
    ):
        return a.record(msg, "تمام، مفيش تعديل.", ids=ctx, op="إلغاء")
    if re.search(r"\b(?:نص|ونص|نصف|ربع)\b", norm) and re.search("بيع|بعت|خصم|زود", norm):
        return a.record(msg, "البيع بعدد قطع صحيح بس. مفيش تغيير.", ids=ctx, op="توضيح")
    amount = calculation(norm, msg)
    if amount is not None:
        return a.record(msg, f"الحساب {amount} جنيه، من غير أي تغيير.", ids=ctx, op="حساب")
    from followups import (
        requested_quantity,
        split_exclusions,
        priced_quantity,
        opposite_side,
        available_only,
        COUNTS,
    )

    if re.search(r"\b(?:يركب|بيركب|ينفع|متوافق)\b", norm) and re.search(
        "بدل|ثانيه|تانيه|تاني|بديل|من غير|للاتنين|للاثنين|للعربيتين|للموديلين|لكل|الاتنين", norm
    ):
        return a.record(
            msg,
            "حدد العربية والموديل والسنة والكود. نتيجة البحث لوحدها مش تأكيد توافق.",
            op="توضيح",
            ids=ctx,
        )
    if "مش محدد" in norm:
        return a.record(msg, "حدد العربية والسنة الأول عشان أراجع التوافق.", op="توضيح", ids=ctx)
    remaining_only = available_only(norm)
    if (
        remaining_only
        and ctx
        and not ent
        and not action_words(norm)
        and not re.search(r"[a-z0-9#]", norm)
    ):
        available = [s.parts[i] for i in ctx if (s.parts[i].get("qty") or 0) > 0]
        states[key] = dict(
            at=now,
            filters=prev,
            ids=[x["id"] for x in available],
            intent="بحث",
            limits=constraints("متاح", previous.get("limits")),
        )
        return a.record(
            msg,
            "\n".join(
                x["name"] + " • " + s.assistant_local.money(x.get("price")) for x in available
            )
            or "مفيش متاح مؤكد بين الاختيارات دي.",
            available,
            op="بحث",
        )
    if not action_words(norm) and opposite_side(norm):
        if not prev.get("side") and len(ctx) == 1:
            prev = {**catalog.parse(s.parts[ctx[0]]["name"]), **prev}
        if not prev.get("side") or "side" in ent:
            return a.record(msg, "تقصد يمين ولا شمال؟", ids=ctx, op="توضيح")
        ent["side"] = "يمين" if prev["side"] == "شمال" else "شمال"
        clean = ent["side"]
        social = None
    negative = ""
    if not action_words(norm):
        positive, negative = split_exclusions(clean)
        if negative:
            clean = positive
            ent = catalog.parse(clean)
            social = None
        clauses = re.split(r"\s+و(?=\S)", clean)
        entities = [catalog.parse(c) for c in clauses]
        if (
            len(clauses) > 1
            and all(e.get("part") and e.get("car") for e in entities)
            and not negative
        ):
            if any(
                len({d[k] for d in (catalog.parse(w) for w in c.split()) if k in d}) > 1
                for c in clauses
                for k in ("side", "end", "year", "car", "origin")
            ):
                return a.record(msg, "حدد كل عربية واتجاه في طلب لوحده.", op="توضيح")
            combined = []
            messages = []
            for spec in entities:
                query = " ".join(value for k, value in spec.items() if k != "origin")
                result = s.search(query, dict(origin=spec.get("origin", "")), limit=6)
                combined.extend(result["items"])
                messages.append(f"{query} • {result['count']} تطابق")
            states.pop(key, None)
            return a.record(msg, "\n".join(messages), combined, op="بحث")
    if (
        not action_words(norm)
        and not negative
        and not remaining_only
        and not re.search(r"\b(?:بعت|خدت|اخدت|خصمت|زودت|نقصت|اشتريت|هيفضل|هيتبقي)\b", norm)
    ):
        requested = requested_quantity(norm)
        pricing = priced_quantity(norm)
        refers_to_last = (
            not ent
            or set(ent) == {"part"}
            and set(ent["part"].split()) <= set(prev.get("part", "").split())
            and re.search(r"\b(?:منه|منها|منهم|ده|دي)\b", norm)
        )
        query_code = any(
            recode(w) in catalog.canonical
            and (
                w.isascii()
                and any(c.isalpha() for c in w)
                or "كود" in norm
                or len(w) >= 5
                and w.isdigit()
            )
            for w in msg.strip(" ؟?").split()
        )
        if refers_to_last and not query_code and (requested is not None or pricing is not None):
            if len(ctx) != 1:
                return a.record(msg, "حدد صنف واحد عشان أراجع السعر والرصيد.", ids=ctx, op="توضيح")
            x = s.parts[ctx[0]]
            qty = x["qty"]
            if pricing is not None:
                price = x["price"]
                answer = (
                    "السعر مش مسجل"
                    if not price
                    else f"{pricing} × {price} = {Decimal(str(price)) * pricing} جنيه"
                )
                if qty is None:
                    answer += " • الرصيد مش مسجل"
                elif qty < pricing:
                    answer += f" • المتاح {qty} بس"
                return a.record(msg, answer + " • حساب بس، مفيش تغيير.", [x], op="حساب")
            answer = (
                "الرصيد مش مسجل"
                if qty is None
                else f"المتاح {qty} • المطلوب {requested} • "
                + ("يكفي" if qty >= requested else "مش كفاية")
            )
            return a.record(msg, answer, [x], op="رصيد")
    if not ent and ctx and not action_words(norm) and not negative and not remaining_only:
        if (
            len(ctx) == 1
            and re.search(r"سعره|سعرها|تمنها|تمنه|وريني السعر|^(?:بكام|بكم|السعر)$", norm)
            and not re.search("زاد|ليه|امبارح|مبارح", norm)
        ):
            x = s.parts[ctx[0]]
            return a.record(
                msg, x["name"] + " • " + s.assistant_local.money(x["price"]), [x], op="سعر مسجل"
            )
        if len(ctx) == 2 and "فرق" in norm and "سعر" in norm:
            pair = [s.parts[i] for i in ctx]
            if all(x.get("price") for x in pair):
                return a.record(
                    msg,
                    "فرق السعر "
                    + s.assistant_local.money(round(abs(pair[0]["price"] - pair[1]["price"]), 2)),
                    pair,
                    op="مقارنة",
                )
            return a.record(msg, "في سعر مش مسجل.", pair, op="مقارنة")
    if "تصنيف" in norm or "رشاشات" in norm and "فانوس" in norm:
        return a.record(
            msg,
            "افتح القطعة من النتائج واختار تعديل القسم. فواني الرشاشات تتبع الموتور، راجع الاسم قبل الحفظ.",
            [s.parts[i] for i in ctx[:5]],
            ids=ctx,
            op="مراجعة",
        )
    if "فرق" in norm and ("جاز" in norm or "بنزين" in norm):
        return a.record(
            msg,
            "البنزين والجاز نوعين محركات مختلفين. راجع كود الموتور والتوافق قبل اختيار القطعة.",
            ids=ctx,
            op="توضيح",
        )
    if "ليه" in norm and "سعر" in norm:
        return a.record(
            msg, "ده سعر البيع المسجل. سبب التسعير مش موجود في بيانات الصنف.", ids=ctx, op="توضيح"
        )
    if "فرق" in norm and not ent and len(ctx) != 2:
        return a.record(msg, "حدد نوعين للمقارنة عشان أوضح السعر والرصيد.", ids=ctx, op="توضيح")
    from followups import stock_totals

    aggregate = bool(
        re.search(
            r"\b(?:(?:كم|كام) (?:قطعه|صنف|وحده|حبه)|(?:مجموع|اجمالي|عدد) (?:القطع|الاصناف|الرصيد|الوحدات|المخزون))\b",
            norm,
        )
    ) and not action_words(norm)
    if aggregate and re.search(r"\b(?:مبيعات|بعت|قيمه|بكام|امبارح|النهارده|تكلفه|سعر)\b", norm):
        return a.record(
            msg, "تقصد عدد الوحدات في المخزون حاليًا ولا قيمة البيع؟", ids=ctx, op="توضيح"
        )
    if aggregate:
        if re.search(r"\b(?:عندي|عندنا|المحل|المخزون)\b", norm):
            prev = {}
        clean = " ".join(
            w
            for w in norm.split()
            if w not in filler
            and w
            not in {
                "من",
                "النوع",
                "نوع",
                "تصنيع",
                "المنشا",
                "اللي",
                "الوحدات",
                "صنف",
                "الاصناف",
                "القطع",
                "كم",
                "عدد",
                "وحده",
                "حبه",
                "مجموع",
                "اجمالي",
                "المخزون",
                "قطعه",
                "دلوقتي",
                "تقولي",
                "تقوللي",
                "حاليا",
                "عندي",
                "عندنا",
                "عندك",
                "المحل",
            }
        )
        ent = catalog.parse(clean)
        social = None
        if not ent and clean:
            return a.record(msg, "حدد القطعة أو بلد المنشأ عشان أحسب الرصيد.", op="توضيح", ids=ctx)
    modifier = bool(
        prev
        and re.search(
            r"مش عايز|مش عاوز|بلاش|ماعدا|باستثناء|بدون|من غير|اقل من|تحت |متاح|ارخص|قطعتين|نفس القطعه|هات .*بس",
            norm,
        )
        and not action_words(norm)
        and not aggregate
        and not ent.get("part")
        and not ent.get("car")
    )
    if (modifier or remaining_only) and prev and not ent:
        clean = ""
        ent = {k: v for k, v in ent.items() if k == "origin"}
        social = None
    if "كود" in norm and re.search("مش معايا|مش عارف|من غير", norm):
        return a.record(
            msg, "اكتب اسم القطعة والعربية والاتجاه أو السنة لو تعرفها، مش لازم الكود.", op="مساعدة"
        )
    if re.search("سعره زاد|سعرها زاد|امبارح|مبارح", norm):
        if len(ctx) != 1:
            return a.record(msg, "حدد قطعة واحدة عشان أراجع سجل سعرها.", op="توضيح", ids=ctx)
        x = s.parts[ctx[0]]
        changes = [
            e
            for e in s.logs.values()
            if e["after"]["id"] == x["id"]
            and e.get("before")
            and e["before"]["price"] != e["after"]["price"]
        ]
        last = changes[-1] if changes else None
        return a.record(
            msg,
            (
                "آخر تغيير مسجل "
                + last["time"][:10]
                + " من "
                + str(last["before"]["price"])
                + " إلى "
                + str(last["after"]["price"])
            )
            if last
            else "مفيش تغيير سعر مسجل للصنف ده.",
            [x],
            op="سجل السعر",
        )
    if (
        prev
        and not modifier
        and not aggregate
        and re.search("بكام|منه كام|ارخص|انواع|اسعارهم|قطع", norm)
        and not ent
    ):
        clean = norm
        social = None
    if social and not ent and not action_words(norm) and not negative:
        return a.record(msg, social, op="دردشة", ids=ctx)
    if (
        re.search(r"\b(?:بقولك|استني|لحظه|ثانيه بس|انتظر|اسالك|هسالك|استنا|اتكلم معاك)\b", norm)
        and not ent
        and not any(w in catalog.posts for w in terms(norm) if len(w) >= 4 and w not in filler)
    ):
        return a.record(msg, "معاك، خد وقتك.", op="دردشة", ids=ctx)
    hypot = re.search(r"\b(?:لو|فرضنا|افترض) (?:اني )?(بعت|خدت|اخدت|خصمت|نقصت|زودت|اشتريت)", norm)
    slots = [catalog.parse(w) for w in clean.split()]
    if ent.get("variant") and ent.get("car") in makes:
        # A make plus its model is not a choice of two vehicles.
        for d in slots:
            if d.get("car") == ent["variant"]:
                d["variant"] = d.pop("car")
    origins = list(dict.fromkeys(d["origin"] for d in slots if "origin" in d))
    if len(origins) > 1 and not action_words(norm):
        filters = {**(prev if not ent.get("part") else {}), **ent}
        query = " ".join(filters[k] for k in search_keys if k in filters)
        if not query:
            return a.record(msg, "حدد اسم القطعة للمقارنة الأول.", op="توضيح")
        with s.lock:
            groups = [s.search(query, dict(origin=o), limit=5) for o in origins[:4]]
        items = [x for group in groups for x in group["items"]]
        states[key] = dict(
            at=now,
            filters={k: v for k, v in filters.items() if k != "origin"},
            ids=[x["id"] for x in items],
            intent="مقارنة",
        )
        return a.record(
            msg,
            " • ".join(o + " " + str(r["count"]) + " تطابق" for o, r in zip(origins, groups)),
            items,
            op="مقارنة",
        )
    action = re.search(r"\b(بيع|بعت|نقص|خصم|زود|جرد|رجع|اشتريت|استلمت|اخصم|خد)\b", norm)
    if (
        action
        and not hypot
        and action[0] in ("بعت", "بيع")
        and re.search(r"\s+و(?:\s|\d|واحد|اتنين|تلات|اربع|خمس)", norm)
    ):
        chunks = re.split(r"\s+و\s*", msg[action.end() :].strip(" ؟?"))
        planned = []
        for chunk in chunks:
            m = re.fullmatch(r"(\d+|واحد|واحده|اتنين|تلاته|اربعه|خمسه)\s+(?:من\s+)?(\S+)", chunk)
            if not m or not catalog.canonical.get(recode(m[2])):
                break
            n = (
                int(m[1])
                if m[1].isdigit()
                else {"واحد": 1, "واحده": 1, "اتنين": 2, "تلاته": 3, "اربعه": 4, "خمسه": 5}[m[1]]
            )
            choices = s.search(m[2], limit=12)["items"]
            planned.append(
                dict(
                    code=m[2],
                    qty=n,
                    item=choices[0] if len(choices) == 1 else None,
                    choices=choices,
                )
            )
        if len(planned) == len(chunks) > 1:
            return a.record(
                msg,
                "راجع الأنواع المكررة وإجمالي البيع قبل التأكيد.",
                batch=planned,
                kind="بيع",
                op="بيع",
            )
        return a.record(msg, "اكتب العدد وكود كل بند على حدة. مفيش خصم.", op="توضيح")
    # An alphanumeric SKU is also a possible engine/model token. Resolve explicit
    # multi-line sales first, then check single-part fitment for contradictory slots.
    if any(
        len({d[k] for d in slots if k in d}) > 1
        for k in ("car", "variant", "generation", "model", "side", "end", "origin", "year")
    ):
        return a.record(msg, "في أكتر من اختيار. حدد عربية واتجاه ونوع واحد لكل بحث.", op="توضيح")
    if hypot or action:
        codes = [
            w
            for w in msg.strip(" ؟?").split()
            if (not w.isdecimal() or len(w) >= 5)
            and recode(w) in catalog.canonical
            and (any(c.isdigit() for c in w) or (w.isascii() and len(recode(w)) >= 3))
        ]
        nums = [str(COUNTS[w]) if w in COUNTS and w not in ("قطعه",) else w for w in norm.split()]
        numbers = [
            w
            for w in nums
            if w.isdigit()
            and not re.fullmatch(r"(19|20)\d{2}", w)
            and not any(w in normal(c).split() for c in codes)
        ]
        if ent.get("part") or codes:
            query = codes[0] if codes else " ".join(ent.values())
            results = s.search(query, limit=12)
            ctx = [x["id"] for x in results["items"]]
            if len(codes) > 1:
                options = [s.search(c, limit=12)["items"] for c in codes]
                return a.record(
                    msg,
                    "راجع كل بند واختار النوع عند تكرار الكود. مفيش خصم.",
                    [x for group in options for x in group],
                    op="توضيح",
                )
            if len(ctx) != 1:
                return a.record(
                    msg, "حدد صنف واحد الأول. مفيش تغيير.", results["items"], ids=ctx, op="توضيح"
                )
        if len(ctx) == 1:
            # A stale selection must not override explicit identity in a write or quote.
            described = catalog.parse(
                " ".join(w for w in msg.strip(" ؟?").split() if w not in codes)
            )
            if not catalog.valid(ctx[0], described) or catalog.evidence(ctx[0], described) is None:
                return a.record(
                    msg,
                    "بيانات الصنف المختار مش مطابقة للطلب. حدد الكود والعربية. مفيش تغيير.",
                    op="توضيح",
                )
        if len(numbers) > 1 or ((codes or "year" in ent) and not numbers):
            return a.record(
                msg, "حدد العدد لوحده بعد اختيار الصنف. السنة والكود مش كمية.", ids=ctx, op="توضيح"
            )
        if (
            len(ctx) == 1
            and len(numbers) == 1
            and not re.search(r"جنيه|بسعر|بكام|سعر|\d[.,٫]\d", msg)
        ):
            x = s.parts[ctx[0]]
            n = int(numbers[0])
            plus = (hypot or action)[0].split()[-1] in ("زود", "زودت", "اشتريت", "استلمت")
            if hypot:
                if x["qty"] == None:
                    return a.record(msg, "الرصيد مش مسجل.", [x], op="حساب")
                after = x["qty"] + (n if plus else -n)
                return a.record(
                    msg,
                    (f"هيفضل {after}" if after >= 0 else "الرصيد مش كفاية")
                    + " • حساب بس، مفيش تغيير.",
                    [x],
                    op="حساب",
                )
            if action[0] in ("بيع", "بعت", "خد"):
                return a.proposal(msg, x, "خصم", n, None, sale=True)
            if action[0] in ("اشتريت", "استلمت"):
                return a.record(
                    msg,
                    "راجع المورد ورقم الفاتورة وتكلفة الشراء قبل الحفظ.",
                    ids=ctx,
                    op="توريد",
                    batch=[dict(item=x, qty=n)],
                    kind="توريد",
                )
            if action[0] not in ("جرد", "رجع") and (codes or "year" in ent):
                return a.proposal(msg, x, "زيادة" if plus else "خصم", n, None)
        if not hypot and ("year" in ent or codes):
            return a.record(msg, "راجع الكمية والسعر كل واحد لوحده.", ids=ctx, op="توضيح")
    if hypot:
        if len(ctx) != 1:
            return a.record(msg, "حدد صنف واحد عشان أحسب من غير تعديل.", ids=ctx, op="توضيح")
        return a.ask(dict(b, text=norm, context=ctx))
    write = re.search(
        r"\b(?:بيع|بعت|خصم|اخصم|نقص|نقصلي|زود|زودلي|زودنا|استلمت|ورد|خد|عدل|خلي|غير|رجع|اضف|ضيف|سميها|سجل|جرد|جردت|وصلني|اشتريت|ارفع|اضافه|تراجع|اكد|الغي|الغاء)\b",
        clean,
    )
    if write and write[0] == "غير" and "من غير" in norm:
        write = None
    if write or (not remaining_only and re.search("نواقص|اللي خلص|قربت تخلص", clean)):
        if write and write[0] in ("جرد", "جردت", "رجع") and "اخر" not in norm:
            if len(ctx) == 1 and re.search(r"\d+", clean):
                x = s.parts[ctx[0]]
                n = int(re.findall(r"\d+", clean)[0])
                op = "جرد" if write[0] != "رجع" else "مرتجع"
                return a.record(
                    msg,
                    "راجع الصنف والعدد في شاشة " + op + " قبل الحفظ.",
                    ids=ctx,
                    op=op,
                    batch=[dict(item=x, qty=n)],
                    kind=op,
                )
            return a.record(msg, "حدد القطعة والعدد بالأرقام الأول.", op="توضيح", ids=ctx)
        return s.inventory_service.route(s, dict(b, context=ctx))
    if ctx and re.search(r"\b(?:التاني|الثاني|الاول|التالت|اتنين|تلاته)\b", norm) and not ent:
        return a.ask(dict(b, context=ctx))
    needed = re.search(r"\b(\d+) (?:قطع|قطعه|حبات)\b", norm)
    if needed and prev:
        clean = ""
        ent = {}
    code = (
        None
        if modifier
        else next(
            (
                w
                for w in msg.strip(" ؟?").split()
                if recode(w) in catalog.canonical
                and (
                    (norm == normal(w) and not ent and (w.isascii() or any(c.isdigit() for c in w)))
                    or "كود" in norm.split()
                    or (
                        w.isascii()
                        and not w.isdecimal()
                        and len(recode(w)) >= 3
                        and not ent.get("part")
                    )
                    or (
                        not w.isdecimal()
                        and any(c.isdigit() for c in w)
                        and len(w) >= 4
                        and not ent.get("part")
                    )
                )
            ),
            None,
        )
    )
    if code or "#" in msg:
        q = code or next((w for w in clean.split() if w.startswith("#")), "")
        ent = {"code": q}
    else:
        leftover = [
            catalog.token(w)
            for w in clean.split()
            if w not in filler
            and w not in aliases
            and word(w) not in dirs
            and not catalog.hascar(catalog.token(w))
            and catalog.token(w) not in generations
            and word(w) not in parts
            and w not in ent.values()
        ]
        if (
            prev
            and ent.get("part")
            and set(ent["part"].split()) < set(prev.get("part", "").split())
            and ent.get("origin")
            and not ent.get("car")
        ):
            ent.pop("part")
        follow = bool(prev and not ent.get("part") and (ent or not leftover))
        if follow:
            merged = dict(prev)
            if "car" in ent and ent["car"] != prev.get("car"):
                for k in (
                    "model",
                    "variant",
                    "generation",
                    "year",
                    "code",
                    "origin",
                    "description",
                ):
                    merged.pop(k, None)
            if any(
                k in ent and ent[k] != prev.get(k)
                for k in ("side", "end", "year", "model", "variant", "generation")
            ):
                merged.pop("origin", None)
            merged.update(ent)
            ent = merged
        if (
            not ent
            and not aggregate
            and ctx
            and (not leftover or re.search(r"التاني|الاول|التالت|اتنين|تلاته", norm))
        ):
            return a.ask(dict(b, context=ctx))
        if not aggregate and not ent and not any(w in catalog.posts for w in leftover):
            return s.inventory_service.route(s, b)
        if not ent.get("part") and not follow and leftover:
            ent["description"] = " ".join(leftover)
        if (
            ent.get("part")
            and prev.get("car")
            and "car" not in ent
            and re.search(r"\b(?:قصدي|اقصد|لنفس|نفس العربيه)\b", norm)
        ):
            for k in ("car", "variant", "generation", "model", "year"):
                if k in prev:
                    ent.setdefault(k, prev[k])
        if norm.startswith("و") and ent.get("part") and prev.get("car") and "car" not in ent:
            ent["car"] = prev["car"]
            if "model" in prev:
                ent["model"] = prev["model"]
        if ent.get("part") and not follow:
            extra = [
                w
                for w in leftover
                if w in catalog.posts
                and w not in ("ايه", "تاني", "عربيه", "الف", "صباح", "خير", "سلام", "عليكم", "اهلا")
            ]
            if extra:
                ent["description"] = " ".join([ent.get("description", ""), *extra]).strip()
        q = ent.get("code") or " ".join(ent[k] for k in search_keys if k in ent)
    keep = bool(
        prev
        and not code
        and (modifier or not catalog.parse(clean).get("part"))
        and ent.get("car") == prev.get("car")
    )
    if ent.get("origin") != prev.get("origin") and re.search("بكام|سعر", norm):
        keep = False
    limits = constraints(norm if not negative else clean, previous.get("limits") if keep else None)
    if remaining_only:
        from dataclasses import replace

        limits = replace(limits, available=True)
    if negative and not remaining_only:
        from dataclasses import replace

        limits = replace(limits, excluded=negative)
        if ent.get("origin") and ent["origin"] in {aliases.get(w) for w in negative.split()}:
            ent.pop("origin", None)
    filters = limits.as_filters()
    filters["origin"] = ent.get("origin", "")
    if ent.get("variant") and not catalog.hascar(ent["variant"]):
        filters["include"] = " ".join(filter(None, [limits.include, ent["variant"]]))
    intent = (
        "أرخص"
        if "ارخص" in norm and not limits.below and "ابدا" not in norm
        else "مقارنة"
        if re.search("قارن|فرق", norm)
        else "بحث"
    )
    with s.lock:
        r = s.search(
            q,
            filters,
            limit=max(1, len(s.parts)) if aggregate else 12,
            scope=selection if aggregate else None,
        )
        insufficient = (
            not r["count"]
            and limits.minimum
            and s.search(q, dict(filters, minQty=0, mode=""), limit=1)["count"]
        )
    items = r["items"]
    if aggregate:
        stats = stock_totals([x["qty"] for x in items])
        answer = (
            f"{stats['units']} قطعة برصيد مسجل • {stats['available']} صنف متاح من {stats['matched']} صنف"
            if stats["matched"]
            else "مفيش أصناف مطابقة للطلب."
        )
        if stats["unknown"]:
            answer += f" • {stats['unknown']} صنف رصيده مجهول خارج المجموع"
        if selection is not None:
            answer = "في الاختيارات المحددة • " + answer
        sample = items[:12]
        states[key] = dict(
            at=now, filters=ent, ids=[x["id"] for x in sample], intent="إحصاء", limits=limits
        )
        return a.record(
            msg,
            answer,
            sample,
            op="إحصاء",
            summary=stats,
            entities=ent,
            lookup=dict(q=q, **filters),
            count=r["count"],
        )
    if intent == "أرخص":
        items = [x for x in items if x["price"] is not None and x["price"] > 0][:1]
    ids = [x["id"] for x in items]
    states[key] = dict(at=now, filters=ent, ids=ids, intent=intent, limits=limits)
    lines = []
    for x in items[:5]:
        stock = (
            "الرصيد غير مسجل"
            if x["qty"] == None
            else "نفد"
            if x["qty"] == 0
            else "متاح " + str(x["qty"])
        )
        lines.append(
            " • ".join(
                filter(
                    None,
                    [
                        x["name"],
                        x.get("brand"),
                        s.assistant_local.money(x["price"]),
                        "" if limits.hide_stock else stock,
                    ],
                )
            )
        )
    answer = (
        "\n".join(lines)
        if lines
        else "مفيش تطابق مؤكد مع " + (q or ent.get("origin", "")) + "، راجع العربية أو الكود."
    )
    if any(x.get("fitmentSource") == "اسم القطعة" for x in items):
        answer += "\nالعربية أو الموديل من وصف القطعة. راجع التوافق قبل البيع."
    if insufficient:
        answer = f"الصنف موجود، بس مفيش نوع برصيد مسجل يكفي {limits.minimum} قطع."
    return a.record(
        msg,
        answer,
        items,
        ids=ids,
        op=intent,
        entities=ent,
        lookup=dict(q=q, **filters),
        count=r["count"],
        suggestions=r.get("suggestions", []),
    )
