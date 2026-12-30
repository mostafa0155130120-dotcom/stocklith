"""Connect to and verify the local PostgreSQL data directory."""

import subprocess, secrets, psycopg
from pathlib import Path


def connect(home: Path, tools: Path, port: int) -> psycopg.Connection:
    folder = home / "pg"
    bin = tools / "native/bin"
    key = home / "db.key"
    if not key.exists():
        key.write_text(secrets.token_hex(24))
    if not (folder / "PG_VERSION").exists():
        subprocess.run(
            [
                bin / "initdb.exe",
                "-D",
                folder,
                "-U",
                "malek",
                "-A",
                "scram-sha-256",
                "--pwfile",
                key,
                "--locale=C",
                "-E",
                "UTF8",
            ],
            check=True,
        )
    args = [bin / "pg_ctl.exe", "-D", folder]
    if subprocess.call(args + ["status"], stdout=subprocess.DEVNULL):
        subprocess.run(
            args
            + ["-o", f"-h 127.0.0.1 -p {port + 10000}", "-l", home / "database.log", "-w", "start"],
            check=True,
        )
    db = psycopg.connect(
        host="127.0.0.1",
        port=port + 10000,
        user="malek",
        password=key.read_text(),
        dbname="postgres",
        autocommit=True,
    )
    if Path(db.execute("show data_directory").fetchone()[0]).resolve() != folder.resolve():
        db.close()
        raise RuntimeError("قاعدة متصلة بمجلد آخر")
    db.execute(
        "CREATE TABLE IF NOT EXISTS records(kind text, id integer, body jsonb, primary key(kind,id))"
    )
    return db
