"""Benchmark local GGUFs with a separate runner and synthetic domain prompts."""

import sys, time, json, statistics, subprocess as sp, os, urllib.request as u, pathlib, ctypes
from pathlib import Path

root = Path(sys.argv[1])
exe = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/lib/ollama/llama-server.exe"
url = "http://127.0.0.1:18478"
tests = [
    ("عندك رفرف يمين", "search"),
    ("طب استنى", "talk"),
    ("لو سمحت طلمبة نيسان", "search"),
    ("طب الياباني منه؟", "follow"),
    ("الزبون خد تلاتة", "sale"),
    ("لو بعت اتنين هيفضل كام", "simulate"),
    ("غير سعر الجلبة لـ٩٠", "price"),
    ("بقولك ايه", "talk"),
    ("جردت الفلاتر لقيتهم سبعة", "count"),
    ("عايز ارجع واحدة", "return"),
    ("وصلتني علبة بوجيهات", "buy"),
    ("طب الشمال بدل اليمين", "follow"),
]


def test(model, layers):
    start = time.monotonic()
    log = open(root / (model.stem + str(layers) + ".txt"), "w")
    p = sp.Popen(
        [
            exe,
            "-m",
            model,
            "--host",
            "127.0.0.1",
            "--port",
            "18478",
            "-ngl",
            str(layers),
            "-c",
            "2048",
            "-t",
            "5",
            "-np",
            "1",
            "--no-warmup",
        ],
        cwd=exe.parent,
        stdout=log,
        stderr=sp.STDOUT,
        creationflags=sp.CREATE_NO_WINDOW,
    )
    try:
        for _ in range(180):
            if p.poll() != None:
                print("unsupported", model.name, layers)
                return
            try:
                u.urlopen(url + "/health", timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        boot = round(time.monotonic() - start, 2)
        scores = []
        types = list(dict.fromkeys(y for x, y in tests))
        for x, y in tests:
            t = time.monotonic()
            body = dict(
                prompt="Classify Egyptian auto parts request. Only output intent. Choices: "
                + ", ".join(types)
                + "\nRequest: "
                + x
                + "\nIntent:",
                temperature=0,
                n_predict=10,
                grammar="root ::= " + " | ".join('"' + v + '"' for v in types),
            )
            answer = json.load(
                u.urlopen(
                    u.Request(
                        url + "/completion",
                        json.dumps(body).encode(),
                        headers={"Content-Type": "application/json"},
                    ),
                    timeout=40,
                )
            )
            scores.append([x, y, answer["content"].strip(), round(time.monotonic() - t, 3)])
        ram = (
            int(
                sp.check_output(
                    [
                        "powershell",
                        "-NoProfile",
                        "-Command",
                        f"(Get-Process -Id {p.pid}).WorkingSet64",
                    ]
                )
            )
            // 1048576
        )
        gpu = (
            sp.check_output(
                ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"]
            )
            .decode()
            .strip()
        )
        result = dict(
            model=model.name,
            layers=layers,
            boot=boot,
            ram=ram,
            device_used=gpu,
            score=sum(a == b for _, a, b, _ in scores),
            median=statistics.median(r[3] for r in scores),
            max=max(r[3] for r in scores),
        )
        print(result, flush=True)
        with open(root / "metrics.jsonl", "a", encoding="utf8") as f:
            f.write(json.dumps(dict(result, rows=scores), ensure_ascii=False) + "\n")
    finally:
        if p.poll() == None:
            p.terminate()
        p.wait()
        log.close()


for arg in sys.argv[2:]:
    model = Path(arg)
    for layers in (0, 10, 99) if model.stat().st_size < 3200000000 else (0, 9):
        try:
            test(model, layers)
        except Exception as exc:
            print(type(exc).__name__, str(exc)[:100], flush=True)
