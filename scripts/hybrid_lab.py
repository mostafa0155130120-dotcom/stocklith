"""Bring up the Windows QA counter with an optional cloud test pair.

Run from a checkout, with an isolated setup_local staging directory. Never
accept a production install, inline tokens, a pre-existing shop or local secrets.
"""

from pathlib import Path
import argparse, sys, json, threading, logging

ROOT = Path(__file__).resolve().parents[1]


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--url", required=True)
    parser.add_argument("--pair", required=True, type=Path)
    args = parser.parse_args()
    stage = args.stage.resolve()
    if (
        not stage.is_relative_to(ROOT)
        or not stage.name.startswith("dist-lab-")
        or any((stage / v).exists() for v in ("issuer.pub", "opening.gz", "data", "recovery"))
    ):
        raise SystemExit("Use an isolated dist-lab-* checkout stage")
    if args.pair.resolve().is_relative_to(ROOT):
        raise SystemExit("Keep the private pairing file outside the repository")
    sys.path.insert(0, str(ROOT))
    from backend.edge.bridge import connect, sync, ReviewRequired

    pair = json.loads(args.pair.read_text(encoding="utf-8-sig"))
    http = connect(args.url, pair)
    remote = http.get("/v1/sync/snapshot").raise_for_status().json()
    if remote["shop"] != pair["shop"] or remote["branch"] != pair["branch"]:
        raise SystemExit("Pair mismatch")
    marker = stage / "testdata" / "lab-binding"
    if (stage / "testdata").exists() and not marker.is_file():
        raise SystemExit("Use a new blank test stage")
    identity = pair["shop"] + "/" + pair["branch"]
    if marker.is_file() and marker.read_text() != identity:
        raise SystemExit("Test stage belongs to another workspace")
    marker.parent.mkdir(exist_ok=True)
    marker.write_text(identity)
    sys.path.insert(0, str(stage))
    sys.argv[:] = [str(stage / "server.py"), "--test"]
    import server as s

    if Path(s.__file__).resolve() != stage / "server.py":
        raise SystemExit("Unexpected counter module")
    # Disallow another counter using the same QA database on the default port.
    import socket
    from contextlib import closing

    with closing(socket.socket()) as probe:
        probe.bind(("127.0.0.1", s.port))
    s.init()
    stop = threading.Event()

    def worker():
        import httpx

        delay = 10
        while not stop.is_set():
            try:
                state = sync(s, http, pair)
                print(
                    f"Replicated through cloud event {state['cursor']} and local log {state['local']}",
                    flush=True,
                )
                delay = 10
            except ReviewRequired:
                logging.error("Reconciliation required. Sync paused. Keep both journals.")
                return
            except httpx.HTTPStatusError as error:
                if error.response.status_code in (401, 403, 409, 422):
                    logging.error("Access or revision conflict. Sync paused.")
                    return
                delay = min(delay * 2, 120)
            except httpx.TransportError:
                delay = min(delay * 2, 120)
            stop.wait(delay)

    sync(s, http, pair)
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    try:
        s.uvicorn.run(s.app, host="127.0.0.1", port=s.port, access_log=False)
    finally:
        stop.set()
        thread.join(timeout=35)
        http.close()


if __name__ == "__main__":
    run()
