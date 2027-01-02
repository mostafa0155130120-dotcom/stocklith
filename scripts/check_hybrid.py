"""Linux QA with a fresh disposable PostgreSQL cluster and optional real browser.
Never use a configured database, an existing server or local shop data.
"""

import argparse, os, secrets, socket, subprocess, sys, tempfile, time
from pathlib import Path

from urllib.request import urlopen

import psycopg
from psycopg import sql

root = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def verify_restore(env, directory):
    archive = directory / "qa.dump"
    subprocess.run(["pg_dump", "-Fc", "-f", archive, "postgres"], env=env, check=True)
    subprocess.run(["createdb", "restored"], env=env, check=True)
    subprocess.run(["pg_restore", "-e", "-d", "restored", archive], env=env, check=True)

    def snapshot(db):
        with psycopg.connect(
            dbname=db,
            host="127.0.0.1",
            user="postgres",
            password=env["PGPASSWORD"],
            port=env["PGPORT"],
        ) as c:
            tables = c.execute(
                "select tablename,rowsecurity from pg_tables where schemaname='stock'"
            ).fetchall()
            assert tables and ("products", True) in tables
            return {
                (name, rls): c.execute(
                    sql.SQL(
                        "select count(*),md5(string_agg(row_to_json(t)::text,',' order by row_to_json(t)::text)) from stock.{} t"
                    ).format(sql.Identifier(name))
                ).fetchone()
                for name, rls in tables
            }

    if snapshot("postgres") != snapshot("restored"):
        raise RuntimeError("Restore mismatch")
    print("PASS disposable dump/restore: all stock tables and RLS flags match")


def browser(env, demo=False):
    port = free_port()
    env = dict(env, STOCK_ORIGIN=f"http://127.0.0.1:{port}")
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.cloud.app:create_app",
        "--factory",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--no-access-log",
    ]
    with subprocess.Popen(cmd, cwd=root, env=env) as server:
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Test web server exited")
                try:
                    with urlopen(env["STOCK_ORIGIN"] + "/ready", timeout=1) as r:
                        if r.status == 200:
                            break
                except OSError:
                    pass
                time.sleep(0.1)
            else:
                raise RuntimeError("Test web server not ready")
            if demo:
                print("Disposable demo", env["STOCK_ORIGIN"], flush=True)
                input("Use synthetic data. Press Enter to stop and discard the demo. ")
                return
            subprocess.run(
                [sys.executable, "tests/cloud/browser.py"], cwd=root, env=env, check=True
            )
        finally:
            server.terminate()


def run(directory, web, demo, vision=None):
    safe = {
        k: v for k, v in os.environ.items() if not k.startswith(("PG", "STOCK_", "DATABASE_URL"))
    }
    env = dict(
        safe,
        PGHOST="127.0.0.1",
        PGPORT=str(free_port()),
        PGUSER="postgres",
        PGPASSWORD=secrets.token_hex(24),
        PGDATABASE="postgres",
    )
    pwfile = directory / "init"
    pwfile.write_text(env["PGPASSWORD"])
    cluster = directory / "data"
    subprocess.run(
        [
            "initdb",
            "-D",
            cluster,
            "-U",
            "postgres",
            "--pwfile",
            pwfile,
            "-A",
            "scram-sha-256",
            "--locale=C",
            "-E",
            "UTF8",
        ],
        check=True,
        env=env,
        stdout=subprocess.DEVNULL,
    )
    pwfile.unlink()
    ctl = ["pg_ctl", "-D", cluster, "-w"]
    subprocess.run(
        [*ctl, "-l", directory / "log", "-o", f"-h 127.0.0.1 -p {env['PGPORT']} -k ''", "start"],
        check=True,
        env=env,
    )
    try:
        secret = secrets.token_hex(24)
        with psycopg.connect(
            host=env["PGHOST"],
            port=env["PGPORT"],
            user="postgres",
            password=env["PGPASSWORD"],
            dbname="postgres",
        ) as c:
            c.execute(
                sql.SQL("CREATE ROLE stock_app LOGIN PASSWORD {}").format(sql.Literal(secret))
            )
            c.execute("CREATE SCHEMA stock")
            c.execute((root / "backend/cloud/schema.sql").read_text(encoding="utf8"))
            c.execute("GRANT USAGE ON SCHEMA stock TO stock_app")
            c.execute(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA stock TO stock_app"
            )
            c.execute("REVOKE UPDATE, DELETE ON stock.events FROM stock_app")
        url = f"postgresql://stock_app:{secret}@127.0.0.1:{env['PGPORT']}/postgres"
        child = dict(
            safe,
            DATABASE_URL=url,
            STOCK_TEST_DATABASE_URL=url,
            STOCK_SIGNUP="open",
            STOCK_COUNTER_VISION=str(vision.resolve()) if vision else "",
            NO_PROXY="127.0.0.1,localhost",
        )
        if demo:
            browser(child, demo=True)
            return
        subprocess.run(
            [sys.executable, "-m", "pytest", "-qs", "tests/cloud"], cwd=root, env=child, check=True
        )
        if web:
            browser(child)
        verify_restore(env, directory)
    finally:
        subprocess.run([*ctl, "-m", "fast", "stop"], check=True, env=env)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--browser", action="store_true")
    mode.add_argument(
        "--demo", action="store_true", help="Serve a blank temporary shop locally until Enter"
    )
    parser.add_argument(
        "--counter-vision",
        type=Path,
        help="Also exercise counter and offline field tests with this synthetic vision npm prefix",
    )
    args = parser.parse_args()
    if args.counter_vision and not args.browser:
        parser.error("--counter-vision requires --browser")
    with tempfile.TemporaryDirectory(prefix="stocklith-qa-") as tmp:
        run(Path(tmp), args.browser, args.demo, args.counter_vision)
