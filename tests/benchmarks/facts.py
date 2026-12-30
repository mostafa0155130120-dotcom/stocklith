"""Small oracle-context probe. No store records, retrieval or live transactions."""

import json, time, statistics, urllib.request as u, random

rng = random.Random(763)
base = "http://127.0.0.1:11497/api/"
models = [
    m["name"] for m in json.load(u.urlopen(base + "tags"))["models"] if "qwen3.5:4b" in m["name"]
]
assert models
lat = []
price = qty = both = 0
for i in range(32):
    rows = [
        dict(
            name="فانوس " + car + " " + side,
            price=rng.randint(90, 930),
            qty=rng.choice([None, 0, 2, 3, 7]),
        )
        for car in ("لانوس", "كورولا")
        for side in ("يمين", "شمال")
    ]
    x = rows[i % 4]
    prompt = (
        "رد JSON فقط بالمفتاحين price وqty للصنف المطلوب. المجهول null. "
        + json.dumps(rows, ensure_ascii=False)
        + "\n"
        + rng.choice(["معاك كام من", "محتاج أعرف سعر ورصيد", "متوفر بكام وعدد كام"])
        + " "
        + x["name"]
        + "؟"
    )
    data = dict(
        model=models[0],
        prompt=prompt,
        think=False,
        format="json",
        stream=False,
        options=dict(num_predict=60, num_ctx=2048, temperature=0),
    )
    t = time.monotonic()
    r = json.load(u.urlopen(base + "generate", json.dumps(data).encode(), timeout=100))
    lat.append(time.monotonic() - t)
    try:
        y = json.loads(r["response"])
    except ValueError:
        y = {}
    if not isinstance(y, dict):
        y = {}
    a = y.get("price") == x["price"]
    b = y.get("qty", "missing") == x["qty"]
    price += a
    qty += b
    both += a and b
print(
    models[0], price, qty, both, len(lat), lat[0], statistics.median(lat[1:]), sorted(lat[1:])[-2]
)
