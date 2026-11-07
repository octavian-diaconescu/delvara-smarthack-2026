# 01 — Engine track (senior)

**Agent:** orchestrator Opus (writes parser, rules, guardrail, nmap wrapper, all PR descriptions); subagent S1 (Sonnet) for fixtures and CSV/test scaffolding; subagent S2 (Sonnet) for the network-detection platform code. Human: senior reviews and merges every PR, runs the live scans on the Mac.

**Goal:** turn any nmap XML into the exact 24 validation rows and the right scores, deterministically and safely; run a live scan on the hotspot with a guardrail; produce the CSVs for a whole folder in one command.

**Covers:** FR-01, FR-02, FR-03 (IP, masked MAC, vendor, hostname), FR-04, FR-05, FR-06, FR-09, FR-15; NFR-02 (masking), NFR-03, NFR-04, NFR-05, NFR-07. Live checks **1** (re-run), **4** (guardrail, CLI side), **5** (broken file, ERROR side). Also owns the hour-20 Test Set procedure.

**Owns:** `backend/delvara/engine/`, `backend/delvara/scanner/`, `backend/delvara/cli.py`, `backend/tests/unit/engine/`, `backend/tests/unit/scanner/`, `backend/tests/fixtures/engine/` (hand-written minimal XML cases), `docs/engine.md`. One-time edits allowed: `.github/workflows/ci.yml` (flip validation to required), `tests/fixtures/mocks/` (regenerate from real output, task E6).

**Consumes:** `models`, `catalog`, `explain.device_type.guess_device_type` (stub → real; engine never asserts on `device_type`). **Provides:** `analyze_file`, `analyze_folder`, `parse_nmap_xml`, `apply_rules`, `detect_network`, `check_scope`, `run_live_scan`, the `delvara` CLI.

---

## 1. Rules, exactly as written (and the traps)

Decide by **nmap's `service@name`**, never by port number. Only `state="open"` counts (`filtered`, `closed`, `open|filtered` do not).

| Trap (from the Validation Set) | Rule the code must follow |
|---|---|
| V1 router HTTPS admin on 443; V5 `.8:8443` | `http` with `tunnel="ssl"`, or service `https`/`ssl/http` → **not** HTTP_ADMIN_CLEARTEXT, nothing else either |
| V2 TV ports 8008/8009; V3 printer 631 (ipp) | Services not in the catalog → no finding. There is no "other open port" finding |
| V5 `.9:3306` filtered | `is_open` only for `state == "open"` |
| V5 telnet on 2323, redis on 6380, http on 8081 | match on service name; port is only reported |
| V3 `.20` SMB on 445 and 139 | **one** SMB_EXPOSED per device: port 445 if 445 is open with an SMB service, else 139, else lowest SMB port (Q6 default) |
| V4 `.60:21` vsftpd 2.3.4 | two rows on the same port: FTP_CLEARTEXT (medium) **and** OUTDATED_SERVICE (high) |
| V4 `.99` (has a MAC `02:1A:…` but no `vendor` attribute, empty `<hostnames/>`, open 8888 `sun-answerbook`) | UNKNOWN_DEVICE iff no vendor attribute **and** no hostname **and** ≥ 1 open port (tcp or udp, Q4 default); row has empty port; a MAC may exist |
| V2 `.50:8008` http with **no** `http-title` script; `.50:8009` ajp13; V1 `.1:53` domain | no title → no HTTP_ADMIN_CLEARTEXT; non-catalog service → nothing |
| V3 OpenSSH `8.4p1 Debian 5+deb11u3`, `8.9p1`; Samba `4.15` | version parser strips `pN` and suffixes; none of these are outdated |
| V6a → V6b | engine just analyses each file; history diff (product) shows 3 resolved |
| V7 truncated | `analyze_file` returns `ok=False, error=...`; `analyze_folder` writes `V7_broken.xml,ERROR` and continues |
| UDP results | UPNP_EXPOSED / SNMP_EXPOSED only when `protocol="udp"` **and** state exactly `open` |
| Outdated versions (Q2 default: report whenever matched) | `vsftpd` == `2.3.4`; `OpenSSH` parsed `major.minor` < 7.4 (strip `p2`, distro suffixes); `Apache httpd` major < 2 or `2.x` with x ≤ 2; `Microsoft IIS` ≤ 7.5; `Samba` major ≤ 3 only when definite (Q5: `3.X - 4.X` is not) |
| Admin title words | case-insensitive substring on `script[@id="http-title"]/@output`: login, admin, config, setup, router, settings |

Implement the rules from the brief text, not from the 24 answers: the Test Set adds new traps under the same rules.

Deterministic ordering everywhere: devices by IP (numeric), ports by (protocol, number), findings by (file natural order, IP numeric, port ascending with `None` last, and on a shared port the service's own finding before OUTDATED_SERVICE) — this reproduces the released `expected_findings.csv` line for line.

---

## 2. Tasks (one PR each)

| # | Branch | What | Agent | Acceptance / tests | Target |
|---|---|---|---|---|---|
| E1 | `engine/parser` | `parser.py`: `defusedxml.ElementTree.fromstring(data, forbid_dtd=False, forbid_entities=True, forbid_external=True)` — **every standard file starts with `<!DOCTYPE nmaprun>`, so `forbid_dtd` must stay False**; size cap (`max_bytes`, default 50 MB → `ScanParseError`), map `host[status/@state="up"]` → `Device`; `address@addrtype=ipv4/mac` (+`@vendor`), **mask MAC at parse time** (`AA:BB:CC:XX:XX:XX`; the full MAC never leaves this function), `hostnames/hostname/@name` (first), `ports/port` → `Port` with `@protocol`, `@portid`, `state/@state`, `service/@name|@product|@version|@tunnel|@extrainfo`, `script/@id → @output` (truncate outputs to 500 chars, strip control chars). `nmaprun/@startstr`, `@args` kept. Truncated/malformed XML → `ScanParseError` with a plain message. | orchestrator; S1 writes `tests/fixtures/engine/*.xml` (8 minimal hand-written cases: ssl-tunnel, filtered, udp open\|filtered, no-vendor-no-hostname, two services same port, entity injection `<!ENTITY>`, 60 MB sparse file, truncated) | unit tests for every fixture; a DOCTYPE'd file parses; XXE fixture raises, never reads `/etc/passwd`; masking test asserts no full MAC in any model dump; `analyze_file(V7) .ok is False`; V1–V6 parse with the device/port counts from contract §9 | Sat 15:00 (h3) |
| E2 | `engine/rules` | `rules.py` + `score` wiring; `analyze_file` = parse → rules → score → `guess_device_type` per device; **flip CI `validation` job to required** in the same PR | orchestrator | all 24 rows, no extras, scores exact, harness green locally **and** in CI; unit test per catalog code with positive + negative case; outdated-version parser table test (`7.2p2`, `7.4`, `8.9p1 Ubuntu`, `2.2.15`, `2.4.6`, `7.5`, `10.0`, `3.6.25`, `3.X - 4.X`, `4.13`) | Sat 17:00 (h5) |
| E3 | `engine/folder-csv` | `folder.py` + `delvara analyze <folder> --out <dir>`: iterates `*.xml` sorted naturally, writes `findings.csv` and `scores.csv` with the exact headers, `ERROR` row for unreadable files, continues, exit code 0 even with ERROR rows, prints a summary table; `--json` also dumps each `AnalysisResult` | S1 under orchestrator review | harness uses this command; test: folder with one broken file still yields rows for the rest; byte-identical output on two runs (NFR-05); each file < 30 s (NFR-07, test with the 60 MB fixture under the cap) | Sat 18:00 (h6) |
| E4 | `engine/netdetect` | `netdetect.py`: FR-01 without manual input. macOS: `route -n get default` → interface + gateway, `ifconfig <if>` → ip/netmask; Linux/WSL: `ip -j route show default`, `ip -j addr show <if>`. Returns `NetworkInfo(interface, ip, cidr, gateway)`. `delvara net` prints it. Never hard-code a subnet: iPhone hotspots usually hand out `172.20.10.0/28`, Android varies by model, setup D uses the Docker `lab` network. | S2 under orchestrator review | tests parse recorded command outputs for both OSes (fixtures, no real commands); live manual check on Mac and WSL logged in `docs/engine.md` | Sat 19:00 (h7) |
| E5 | `engine/guardrail` | `guard.py`: `check_scope(target, allowlist)`. Allowlist defaults to the connected subnet from E4 (`--allow` may add **private** ranges only). Refuse: any public IP/range, any target not fully inside the allowlist, hostnames (resolve only to check, then refuse if outside), ranges > /22. Bilingual reason strings. `delvara scan` requires `--confirm`, otherwise prints what it *would* scan and exits 2. | orchestrator | tests: `8.8.8.8` refused, `1.1.1.0/24` refused, venue-like `10.0.0.0/8` refused when allowlist is `172.20.10.0/28`, in-subnet host allowed, no `--confirm` → exit 2, `--confirm` + out of scope → exit 3 | Sat 20:00 (h8) |
| E6 | `engine/nmap-runner` | `nmap_runner.py`: builds `sudo nmap -sS -sU -sV --script http-title -p T:<top1000 ∪ catalog ports>,U:53,123,161,1900,5353 --max-rate 100 -oX - <target>` (catalog ports always added: 21,22,23,80,139,445,554,1883,2121,2323,3306,3389,5432,5900,6379,6380,8080,8081,8443,9100,27017 — FR-04 says *at least* the top 1000, and the lab's non-standard ports must be visible); **Rules of engagement in code:** the only NSE script ever passed is `http-title` (no `-sC`, no `vuln`/`brute`/`exploit` categories, no `--script-args`), `--max-rate 100` is fixed and cannot be raised by a flag, host discovery is ARP/ping only; the unprivileged process streams stdout into `DELVARA_INBOX_DIR/scan_<ts>.xml` (root never writes the file); fails clearly if `nmap` missing; `delvara scan [--target] --confirm [--label]` = detect → guard → run → `analyze_file` → print summary. Inbox default: `<repo>/data/inbox` (overridable by `DELVARA_INBOX_DIR` from `.env`), i.e. the same folder the `api` container mounts at `/data/inbox`. Regenerate `tests/fixtures/mocks/*.json` from real `analyze_file` output on V1–V7. | orchestrator; S2 for the top-1000 list file | runner tests use a fake `nmap` shim on `PATH` (no real packets in CI); manual: live scan of the lab subnet on the Mac finishes < 5 min and the XML analyses with ≥ 5 finding types; mocks regenerated and committed | Sat 22:00 (h10) |
| E7 | `engine/hardening` | Perf test (30 s cap), fuzz-ish test (random byte flips of V1 must never raise anything but `ScanParseError`), evidence string capped at 200 chars and control chars stripped; `docs/engine.md`: re-run procedure, Test Set procedure, WSL notes | S1 | CI green; docs reviewed by the junior (can they run the re-run from the doc alone?) | Sun 00:00 (h12) |
| E8 | `engine/testset-dryrun` | Dry run of the hour-20 procedure on the Validation Set folder copied to a fresh path; script `scripts/run_testset.sh <folder>` that runs the container command, prints row/score counts, and copies the CSVs to `out/` | orchestrator | the junior runs it from the doc in < 5 min without help | Sun 02:00 (h14) |

**Assumption:** the top-1000 TCP list is generated once with `nmap -sT -v --top-ports 1000 -oG - -n 127.0.0.1 --max-retries 0` (first `# Ports scanned:` line) and committed as `scanner/top1000_tcp.txt`; if that proves awkward, fall back to `--top-ports 1000` for both protocols (slower UDP, still under 5 min on a /28).

---

## 3. Milestones

| Clock | Milestone |
|---|---|
| Sat 15:00 (h3) | parser merged; V1–V6 parse, V7 → ERROR |
| **Sat 17:00 (h5)** | **harness green, CI validation job required** |
| Sat 18:00 | `delvara analyze` writes the two CSVs |
| Sat 20:00 | guardrail refuses public IP and venue range (live check 4 ready) |
| Sat 22:00 | live scan of the lab works on the Mac; lab XMLs analysed |
| Sun 00:00 | engine frozen except bug fixes; senior sleeps 01:00–04:00 |
| Sun 04:00 (h16) | mentor check: run harness + `delvara analyze` in front of the mentor |
| Sun 07:30 | tag `rc`; no engine change after this without a failing harness test proving the bug |
| Sun 08:00–09:00 | Test Set run (§5) |

---

## 4. Integration points

| When | What |
|---|---|
| E2 merged (h5) | product swaps mocks for `analyze_file` in `POST /api/scans`; explain track's `rank` and `explain` get real `Finding` objects |
| E6 merged (h10) | mocks regenerated from real output: UI re-checked against them; `guess_device_type` real implementation (explain) is picked up automatically inside `analyze_file` |
| explain merges `device_type` (h7) | engine runs the harness again (device type must not affect CSVs) |
| lab XMLs land (h3–h5) | engine adds `tests/unit/engine/test_lab_fixtures.py`: each lab file parses, before/after pair differs by ≥ 2 findings |

Tested by: the harness on every PR (folder `tests/fixtures/validation/public_validation_set`), plus `docker compose run --rm api uv run delvara analyze /app/tests/fixtures/lab --out /data/out`.

---

## 5. Hour-20 Test Set procedure (`docs/engine.md`, rehearsed in E8)

1. Sun 07:30: `git tag rc`, `docker compose build api` on the demo Mac; confirm `docker compose run --rm api uv run pytest backend/tests/validation -q` green. Pull the same image on a second laptop as backup.
2. 08:00: copy the Test Set folder to `./data/testset/` (USB or link). Do not rename files.
3. `scripts/run_testset.sh data/testset` → `out/findings.csv`, `out/scores.csv`. Check: one score row per file, exactly one `ERROR`, row count plausible, no severity uppercase, no empty `file`.
4. Open the UI, upload every Test Set file (`POST /api/scans`), take the UI screenshot of the Test Set dashboard.
5. Upload CSVs + screenshot via the form **by 08:45**. Commit `out/` under `tests/fixtures/testset-results/` and tag `final` **immediately after the upload** (the brief says "tagged final at upload time"; hard stop 10:00; nothing after the tag is considered).
6. Live check 1 rehearsal: jury picks a file → `docker compose run --rm api uv run delvara analyze /app/data/testset/<file-only-folder> --out /data/out-live` → `diff` against the uploaded CSV rows for that file → identical.

---

## 6. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Parser rejects the standard files (DOCTYPE, encoding) | E1 test on all seven real files; never set `forbid_dtd=True`; read bytes and let the XML declaration pick the encoding |
| nmap `-sV` names a service differently than the catalog expects on lab targets (e.g. fake telnet not recognised as `telnet`) | lab track fixes banners (IAC bytes); engine never adds port-number heuristics (would create extra rows on the Test Set) |
| WSL2 cannot SYN/ARP scan | the Mac is the only scanner; WSL laptop does analysis only (decided by lab test at h2) |
| `sudo` prompt breaks the demo | run `sudo -v` before the jury session; `delvara scan` prints the exact nmap command it will run |
| Test Set file is huge or odd encoding | size cap 50 MB → ERROR row rather than crash; parser reads bytes, lets the XML declaration decide encoding |
| A new trap at hour 20 that the rules handle wrongly | no code changes after upload; only the harness + rules-as-written protect us, so review E2 line by line against brief pp. 8–10 before h16 |

---

## 7. Demo slice

- Live check 1: re-run one Test Set file in the container and diff against the upload (script from E8).
- Live check 4: `uv run delvara scan --target 8.8.8.8 --confirm` → refused (public); `--target <venue subnet>` → refused (outside allowlist); then UI `/api/scope/check` shows the same refusal.
- Live check 5: `delvara analyze` on a folder containing `V7_broken.xml` → ERROR row, run continues; the UI error view is product's part.
- Security yes/no "masked MACs": `delvara analyze --json` output shows `XX:XX:XX` for every device; grep the output for a full MAC pattern and get nothing.
- Live check 7: `gitleaks detect --source . -v` on the demo Mac (command in contract §16) exits 0.
- Pitch numbers: 24/24 validation rows, scan time of the lab, analysis time per file.
