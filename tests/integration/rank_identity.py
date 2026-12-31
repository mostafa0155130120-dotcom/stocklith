"""Read-only ranks on a private full-size QA clone. Print aggregate metrics only."""

from collections import Counter
from random import Random
from statistics import median
from time import perf_counter
import re
from transactions import api

catalogue = [x for x in api("search", {"q": "", "limit": 20000})["items"] if x["id"] <= 11811]
assert len(catalogue) == 11811
coded = [x for x in catalogue if x["code"] and re.search(r"[a-zA-Z0-9]", x["code"])]


def identity(x):
    return (x["name"], x["code"])


counts = Counter(map(identity, coded))
ranks = []
delays = []
for x in Random(9153201).sample(coded, 200):
    query = x["name"] + " " + x["code"]
    start = perf_counter()
    rows = api("search", dict(q=query, limit=20))["items"]
    delays.append(1000 * (perf_counter() - start))
    ids = [row["id"] for row in rows]
    ranks.append(ids.index(x["id"]) + 1 if x["id"] in ids else 99)
    assert rows and identity(rows[0]) == identity(x), "Wrong first literal identity"
    if counts[identity(x)] > 1:
        assert all(i.get("duplicateCode") for i in rows if identity(i) == identity(x))
print(
    "top1/3/10",
    *[sum(r <= n for r in ranks) for n in (1, 3, 10)],
    "median/p95",
    median(delays),
    sorted(delays)[189],
)
assert max(ranks) <= 10
