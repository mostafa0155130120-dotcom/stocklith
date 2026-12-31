"""Constrain catalogue retrieval by identity and explicit filters."""

from catalog_search import normal, ckey, recode, aliases, fit_keys


def review_match(catalog, row, quality):
    """Review missing fields without inferring compatibility from a display name."""
    if quality == "رصيد مجهول":
        return row["qty"] is None
    if quality == "سعر ناقص":
        return not row["price"]
    if quality == "كود مكرر":
        return len(catalog.codes.get(ckey(row["code"]), ())) > 1
    if quality == "كود متشابه":
        return len(catalog.canonical.get(recode(row["code"]), ())) > 1
    if quality == "كود ناقص":
        return not recode(row["code"])
    if quality == "متاح بلا سعر أو كود":
        return (row["qty"] or 0) > 0 and (not row["price"] or not recode(row["code"]))
    if quality == "منشأ للمراجعة":
        return catalog.origins[row["id"]] in ("متعارض", "غير محدد")
    if quality == "توافق غير موثق":
        return not row.get("fits") and not all(row.get(k) for k in ("vehicle", "model", "years"))
    return True


def search(catalog, s, q, filters, limit, offset, scope):
    s.require(
        isinstance(q, str)
        and len(q) <= 500
        and type(limit) == int
        and 0 < limit <= 1000000
        and type(offset) == int
        and offset >= 0,
        "راجع نص البحث أو الصفحة",
    )
    word = catalog.token
    ent = catalog.parse(q)
    code = (
        (
            catalog.codes.get(ckey(q), set())
            | catalog.names.get(normal(q), set())
            | catalog.full.get(normal(q), set())
        )
        if q.strip()
        else None
    )
    if recode(q):
        code = code | catalog.canonical.get(recode(q), set())
    if " " in q.strip() and not catalog.names.get(normal(q)):
        name, tail = q.strip().rsplit(None, 1)
        code = (
            catalog.names.get(normal(name), set()) & catalog.canonical.get(recode(tail), set())
        ) or code
    if code:
        scope = sorted(code if scope is None else code.intersection(scope))
        ent = {}
    if filters.get("origin"):
        ent["origin"] = filters["origin"]
    if (
        not q.strip()
        and filters.get("mode") != "ناقص"
        and not ent
        and not any(filters.get(k) for k in ("quality", "exclude", "include", "below", "minQty"))
    ):
        return dict(s.ranked(q, filters, limit, offset, scope), suggestions=[])
    pool = scope
    if not code:
        for key in (*fit_keys, "part"):
            for w in ent.get(key, "").split():
                ids = catalog.posts.get(w, set())
                pool = ids if pool is None else ids.intersection(pool)
    if pool is None:
        pool = s.parts
    valid = []
    excluded_words = normal(filters.get("exclude")).split()
    excluded_origins = {aliases[w] for w in excluded_words if w in aliases}
    exclude = {word(w) for w in excluded_words if w not in aliases}
    include = set(normal(filters.get("include")).split())
    for i in pool:
        if i not in s.parts or not catalog.valid(i, ent):
            continue
        x = s.parts[i]
        if filters.get("minQty") and (x["qty"] or 0) < int(filters["minQty"]):
            continue
        if (
            catalog.origins[i] in excluded_origins
            or exclude & catalog.docs[i]
            or not include <= catalog.docs[i]
        ):
            continue
        if filters.get("below") and not (x.get("price") and x["price"] < float(filters["below"])):
            continue
        if filters.get("quality") and not review_match(catalog, x, filters["quality"]):
            continue
        valid.append(i)
    stripped = " ".join(word(w) for w in normal(q).split() if w not in aliases)
    query = "" if code else q if q.startswith("#") else stripped
    if not valid:
        return dict(count=0, items=[], suggestions=[])
    # Match canonical spellings, then re-rank with lexical and semantic evidence.
    r = s.ranked(query, filters, len(valid), 0, valid)
    direct = []
    near = []
    tokens = set(stripped.split())
    for x in r["items"]:
        evidence = catalog.evidence(x["id"], ent)
        if evidence is None:
            if len(near) < 6:
                near.append(dict(x, similar=True, fitmentSource="بيانات ناقصة أو متعارضة"))
        elif code or not x["similar"] or tokens <= catalog.docs[x["id"]]:
            direct.append(dict(x, similar=False, fitmentSource=evidence))
        elif len(near) < 6:
            near.append(x)
    if code and len(direct) > 1:
        # Prefer literal identity while preserving ambiguous canonical siblings.
        direct.sort(
            key=lambda x: (
                (x["name"] + " " + str(x.get("code") or "")).strip() != q.strip(),
                normal(x["name"] + " " + str(x.get("code") or "")) != normal(q),
                str(x.get("code", "")).strip().casefold() != q.strip().casefold(),
            )
        )
    if code and len(direct) > 1:
        for x in direct:
            x["duplicateCode"] = len(catalog.canonical.get(recode(x["code"]), ())) > 1
    if filters.get("mode") == "ناقص":
        # Pick the best matching variant *after* origin, identity and rank, before paging.
        # Never recommend an order from a fuzzy suggestion.
        groups = {}
        for row in direct:
            need = row["need"]
            key = row["id"] if need["specific"] else need["family"] or row["id"]
            groups.setdefault(key, row)
        direct = list(groups.values())
        near = []
    if not direct and not near and query and s.semantic and not any(c.isdigit() for c in query):
        allowed = set(valid)
        for i, score in s.semantic.nearest(query, 20):
            if (
                score > 0.80
                and i in allowed
                and not s.parts[i].get("archived")
                and not any(
                    filters.get(k) for k in ("cat", "sub", "brand", "vehicle", "mode", "max")
                )
            ):
                near.append(dict(s.parts[i], similar=True, semantic=True))
            if len(near) == 5:
                break
    return dict(
        count=len(direct),
        items=direct[offset : offset + limit],
        suggestions=near if not offset else [],
    )
