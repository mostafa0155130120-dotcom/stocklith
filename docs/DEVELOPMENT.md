# Developer setup

## Build and unit checks (no shop data)

Use a fresh Windows checkout outside any shop data directory. Install Python 3.14 and Node.js 22. Dependency setup may need the internet once on a development machine; the installed shop is designed to work offline.

```powershell
npm ci
python -m pip install -r requirements-dev.txt
npm run build
npm run lint
npm run typecheck
python -m ruff check backend scripts packaging tests/unit
python -m ruff format --check backend scripts packaging tests/unit
python -m mypy
npm test
```

Build assembles a flat development staging tree in `dist/`, which is ignored by Git. The checked-in code is under `backend/`, `frontend/`, `packaging/`, and `scripts/`.

## Run a disposable local installation

Provision a **new** developer staging directory (downloads free runtime components; does not copy or modify a shop):
```powershell
python -X utf8 scripts/setup_local.py --output dist-dev
Set-Location dist-dev
python -X utf8 server.py --test
```

The default QA HTTP/PG ports are 18643/28643 and data lives under `testdata/` within staging. Close any other QA instance before running. For tests that need a local model, supply a prepared Ollama runtime/model locally; model weights and signing keys are not provided in Git. The test-mode service is not the licensed customer installation.

## Tests and packaging

Unit tests use only synthetic data. Integration and browser scripts are separate because they can write to a disposable QA database. Read [TESTS.md](TESTS.md) and verify that HTTP and database point exclusively to a test folder before any run. Never point these scripts at port 18651 or a shop.

The distribution path is separate: the Windows installer and signature tooling live under `packaging/`; see [DISTRIBUTION.md](DISTRIBUTION.md). A clean source build is not a verified customer installer. Do not apply an unreviewed update to an installed shop.
