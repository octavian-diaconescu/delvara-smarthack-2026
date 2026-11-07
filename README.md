# Delvara

**Secure Networks, Simply Explained** (SmartHack 2026, R Systems track).

Delvara reads nmap scans of your own home or small-office network, lists every device, flags the 15 risks from the brief's catalog, gives the network a score out of 100 and explains each finding in plain Romanian or English with 1–5 fix steps.

- Brief (source of truth): [docs/brief.pdf](docs/brief.pdf)
- Plans: [docs/plans/](docs/plans/) (start with [00-contract.md](docs/plans/00-contract.md))
- Open questions and the defaults we assume: [docs/open-questions.md](docs/open-questions.md)
- Live-check order, commands and the Test Set procedure: [docs/demo.md](docs/demo.md)

## Requirements

| Tool | Why | Install |
|---|---|---|
| Docker Desktop (Compose ≥ v2.20) | runs the API and UI, same containers as CI | docker.com |
| nmap | live scan, **host only** | `brew install nmap` (macOS), `sudo apt install nmap` (WSL2) |
| uv | live scan on the host (the Docker path does not need it) | `brew install uv` or `curl -LsSf https://astral.sh/uv/install.sh \| sh` |

## Local development

| Task | Command |
|---|---|
| First run | `cp .env.example .env && docker compose up` → UI http://localhost:5173, API http://localhost:8000/api/health |
| Analyse a folder → CSVs (FR-15, offline, same container as CI) | `docker compose run --rm api uv run delvara analyze /app/tests/fixtures/validation/public_validation_set --out /data/out` (results in `./data/out/`) |
| Validation harness locally | `docker compose run --rm api uv run pytest backend/tests/validation -q` |
| Unit tests | `docker compose run --rm api uv run pytest backend/tests/unit -q` |
| Lint (backend) | `docker compose run --rm api uv run ruff check backend tests/fixtures/mocks` |
| Lint + build (frontend) | `docker compose run --rm --no-deps web sh -c "npm run lint && npm run build"` |
| Lab targets (explain/lab track) | `docker compose --profile lab up -d` … **stop afterwards**: `docker compose --profile lab down` |
| Wipe history and inbox | UI button, or `docker compose down -v && rm -rf data/` |
| WSL2 | keep the repo under `~/` (Linux FS). If it must live on `/mnt/c`, set the two `*POLLING=true` vars in `.env`. |

Both containers run as a non-root user (`UID`/`GID` from `.env`, default 1000). The API and the UI reload on save: `backend/` and `frontend/` are bind-mounted. After a dependency change (`backend/uv.lock` or `frontend/package-lock.json`), run `docker compose build` and `docker compose up`.

The API container runs from the repo root (`/app`) with `UV_PROJECT=/app/backend`, so every path above is relative to the repo root.

### Troubleshooting

| Problem | Fix |
|---|---|
| `include` not supported (Compose < v2.20) | `docker compose -f docker-compose.yml -f lab/docker-compose.lab.yml --profile lab up` |
| Permission errors on bind mounts (Linux/WSL) | set `UID=$(id -u)` and `GID=$(id -g)` in `.env`; run `mkdir -p data/inbox` before the first `docker compose up` |
| Stale Python deps after a lockfile change | `docker compose down -v` (drops the `api_venv` and `web_node_modules` volumes) then `docker compose up --build` |

### Without Docker (backend only)

```bash
cd backend
uv sync
uv run pytest tests/unit -q
uv run delvara --help
```

## Live scan (host only)

Docker Desktop on macOS and Windows runs containers in a VM: they cannot see the hotspot subnet, send raw SYN packets or do ARP discovery. So the scan runs on the host and the containerised API only reads its output.

```bash
cd backend && uv sync          # unprivileged venv on the host
uv run delvara net             # FR-01: prints interface, subnet, gateway
uv run delvara scan --confirm  # FR-02: refuses anything outside the connected subnet; sudo only for nmap (NFR-04)
```

The scan writes `data/inbox/scan_<timestamp>.xml`, which shows up in the UI under "Import scan". The analyser never runs as root: `sudo nmap ... -oX -` streams XML to the unprivileged process, which writes the file.

### Rules of engagement (brief p. 6)

- Only our own hotspot subnet (allowlist) or our own Docker lab network. Never a public IP, never the venue network.
- Host discovery, port scan and version detection only; `--script http-title` only (no vuln, brute-force or exploit scripts); `--max-rate 100`.
- Scanning anything else disqualifies the team and is a criminal offence in Romania (Criminal Code Art. 360). **When unsure, stop and ask a mentor.**

## Analysing scan files

Upload an nmap XML in the UI, or analyse a whole folder from the command line (table above). Folder mode writes:

- `findings.csv`: `file,ip,port,finding_code,severity` (lowercase severity, empty port for `UNKNOWN_DEVICE`)
- `scores.csv`: `file,network_score` (`ERROR` for a file that cannot be parsed)

The score is `max(0, 100 − Σ points)` per file. The catalog lives in [backend/delvara/catalog.py](backend/delvara/catalog.py).

## Privacy

Uploaded XML is analysed and then deleted. Stored records contain masked MACs only (`AA:BB:CC:XX:XX:XX`). Nothing leaves the machine except the optional LLM call, which carries no hostname and no MAC. No telemetry. One click (or `DELETE /api/history`) wipes the history and the inbox.

The optional LLM is configured only through the `DELVARA_LLM_*` variables in `.env`. Never commit a real key: `.env` is git-ignored and CI runs gitleaks (with [.gitleaks.toml](.gitleaks.toml)) on every PR.

### Secret scan before every commit (NFR-01)

Enable the pre-commit hook once per clone:

```bash
git config core.hooksPath .githooks
```

From then on every `git commit` runs [backend/scripts/check_secrets.py](backend/scripts/check_secrets.py) on the staged files (standard-library Python only, no install). It refuses the commit if it finds `.env` or key files, known key formats (Google/Gemini, OpenAI, Anthropic, GitHub, AWS, Slack, private keys), hard-coded `*_KEY=...` values, or **any value of a secret variable in your local `.env`**. It never prints the secret itself. To scan everything by hand: `python3 backend/scripts/check_secrets.py --all`. The unit test `backend/tests/unit/contract/test_secrets.py` runs the same scan in CI.

Full-history scan (live check 7): `docker run --rm -v "$PWD:/repo" ghcr.io/gitleaks/gitleaks:latest git /repo --config /repo/.gitleaks.toml -v`

## Repository layout

| Path | Owner |
|---|---|
| `backend/delvara/models.py`, `backend/delvara/catalog.py`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/Dockerfile` | contract (*frozen*: change only via a `contract/*` PR) |
| `backend/delvara/engine/`, `backend/delvara/scanner/`, `backend/delvara/cli.py` | engine |
| `backend/delvara/explain/`, `backend/delvara/ai/`, `lab/`, `tests/fixtures/lab/` | explain |
| `backend/delvara/history/`, `backend/delvara/api/`, `frontend/` | product |
| `tests/fixtures/validation/public_validation_set/` | read-only for everyone |
| `tests/fixtures/mocks/` | contract (mock `AnalysisResult` per validation file; regenerate with `uv run --project backend python tests/fixtures/mocks/generate_mocks.py`) |

Full ownership table: [docs/plans/00-contract.md §2](docs/plans/00-contract.md).
