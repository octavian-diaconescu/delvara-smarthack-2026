# 00 — Shared contract (hour 0–1.5, one PR: `contract/bootstrap`)

**Owner:** senior (orchestrator agent: Opus; up to 2 Sonnet subagents for scaffolding). **Merged before any track starts.** After merge, the files marked *frozen* change only through a `contract/*` PR opened by the senior with all three humans pinged.

**Source of truth:** [docs/brief.pdf](../brief.pdf). Nothing in this document adds a rule, code, severity or point that is not in the brief. Where the brief is ambiguous the default is marked **Assumption:** and listed under *Open questions*.

> **Validation Set location:** a teammate committed it at `tests/fixtures/validation/public_validation_set/` (V1–V7 XML, `expected_findings.csv`, `expected_scores.csv`; the original zip sits one level up). **Do not move or rename these files.** The CSVs were checked against the brief's answer table: same 24 rows, same scores. The zip's CSVs use CRLF line endings; the committed copies are LF. The harness compares rows, not bytes.

---

## 1. Clock

Kickoff Sat 12:00 (UTC+2). Hour N = 12:00 + N h.

| Hour | Clock | Event |
|---|---|---|
| 0 | Sat 12:00 | Kickoff, Validation Set released |
| 1.5 | Sat 13:30 | **Contract PR merged**, tracks start |
| 3 | Sat 15:00 | Lab ready, first 3 lab scans saved |
| 5 | Sat 17:00 | Validation harness green (engine) |
| 10 | Sat 22:00 | Live scan + guardrail working on the Mac |
| 12 | Sun 00:00 | All 15 codes have RO+EN text; UI shows findings |
| 16 | Sun 04:00 | **Mentor check**: Validation Set reproduced, CSVs written, UI shows them |
| 16–20 | Sun 04:00–08:00 | Brief: improve explanations and UI, prepare the pitch, rehearse the live checks |
| 17 | Sun 05:00 | **Full rehearsal of the 7 live checks** in order, on the demo Mac, timed to 8 minutes (all three) |
| 18 | Sun 06:00 | 1-page technical summary and README final pass (senior, §16) |
| 19.5 | Sun 07:30 | Code freeze; tag `rc` |
| 20 | Sun 08:00 | Secret Test Set released |
| 21 | Sun 09:00 | Results + UI screenshot uploaded; tag `final` **at upload time**; **no code changes after** |
| 22 | Sun 10:00 | Hard deadline for the `final` tag (brief) |
| 21–24 | Sun 09:00–12:00 | Jury sessions |

Sleep plan: one person asleep at a time between hour 13 and hour 19 (Sun 01:00–07:00). Engine senior sleeps first (hour 13–16) because the engine must be frozen earliest.

---

## 2. Repository layout and ownership

Two agents never edit the same file. Each path has exactly one owner; everything else is read-only for that track.

| Path | Owner | Notes |
|---|---|---|
| `backend/pyproject.toml`, `backend/uv.lock`, `backend/Dockerfile` | contract (*frozen*; dependency additions via `contract/deps-*` PRs, senior, < 5 min) | uv project |
| `backend/delvara/models.py` | contract (*frozen*) | pydantic data models |
| `backend/delvara/catalog.py` | contract (*frozen*) | 15 codes, severity, points, outdated list |
| `backend/delvara/engine/` | **engine** | parser, rules, score, folder CSV |
| `backend/delvara/scanner/` | **engine** | net detect, guardrail, nmap wrapper, CLI |
| `backend/delvara/cli.py` | **engine** | `delvara` console entry point |
| `backend/delvara/explain/` | **explain** | templates RO/EN, device type, ranking, references, HTML report |
| `backend/delvara/ai/` | **explain** | provider interface, grounding, Q&A |
| `backend/delvara/history/` | **product** | SQLite store, diff |
| `backend/delvara/api/` | **product** | FastAPI app and routes |
| `backend/tests/unit/<module>/` | the module's track | pytest |
| `backend/tests/validation/` | contract (engine may edit `test_validation_set.py` once, see §7) | harness |
| `tests/fixtures/validation/public_validation_set/` | contract (already committed; read-only for everyone) | V1–V7 + expected CSVs |
| `tests/fixtures/mocks/` | contract | mock `AnalysisResult` JSON per validation file |
| `tests/fixtures/lab/` | **explain** (lab) | team hotspot scans |
| `frontend/` | **product** | React + TS + Vite |
| `lab/` | **explain** (lab) | `docker-compose.lab.yml` (contract ships `services: {}` placeholder), nginx page, fake banner listeners, lab README |
| `docker-compose.yml`, `.env.example`, `.gitattributes`, `.gitignore`, `.dockerignore` | contract | |
| `.github/workflows/ci.yml` | contract (engine edits once to make harness required) | |
| `scripts/run_testset.sh` | **engine** | hour-20 procedure |
| `scripts/seed_demo.sh` | **product** | demo seed |
| `README.md` | contract bootstrap, then the senior's final pass (§16 F3) | **No track edits README directly**; what a track would document goes in its PR descriptions |
| `docs/demo.md` | engine (senior) | live-check order and commands, hour-20 procedure, laptop checklist |
| `tests/fixtures/lab/README.md` | explain (lab) | subnet, phone model, WSL result, what was fixed between before and after |
| `docs/plans/`, `docs/open-questions.md`, `docs/technical-summary.md` | contract / senior | |

Cross-track imports allowed (read-only use): everyone imports `models`, `catalog`. `engine` imports `explain.device_type.guess_device_type` (stub provided by the contract). `api` imports `engine`, `explain`, `ai`, `history`. `explain`/`ai` import nothing from `engine` or `api`.

---

## 3. Packaging: uv

**Decision: [uv](https://docs.astral.sh/uv/)** with `pyproject.toml` + committed `uv.lock`.

Why: one command (`uv sync`) creates the venv, pins Python 3.12 (`.python-version`) and installs from the lockfile identically on macOS arm64/amd64, WSL2 and in the `ghcr.io/astral-sh/uv:python3.12-bookworm-slim` image; it is already on the team's Mac; no activation needed (`uv run delvara ...`). Poetry would also work but is slower in Docker and not installed. Plain pip has no lockfile.

Dependencies (contract PR): `fastapi`, `uvicorn[standard]`, `pydantic>=2`, `defusedxml`, `jinja2`, `httpx`, `python-multipart`, `typer` (CLI). Dev: `pytest`, `pytest-cov`, `ruff`. Nothing else without a `contract/deps-*` PR.

Console scripts in `pyproject.toml`: `delvara = "delvara.cli:app"` (engine), `delvara-api = "delvara.api.app:main"` (product).

---

## 4. Data models (`backend/delvara/models.py`, pydantic v2, *frozen*)

```python
class Severity(str, Enum): high="high"; medium="medium"; low="low"; info="info"

class FindingCode(str, Enum):  # exactly the 15 catalog codes
    TELNET_OPEN, RDP_EXPOSED, VNC_EXPOSED, DB_EXPOSED, CAMERA_STREAM_EXPOSED,
    OUTDATED_SERVICE, FTP_CLEARTEXT, HTTP_ADMIN_CLEARTEXT, SMB_EXPOSED, MQTT_EXPOSED,
    UPNP_EXPOSED, SNMP_EXPOSED, PRINTER_RAW_EXPOSED, UNKNOWN_DEVICE, SSH_OPEN

class DeviceType(str, Enum):
    router, camera, printer, nas, windows_pc, laptop, phone, smart_tv, smart_hub,
    iot_device, server, single_board, unknown

class Port(BaseModel):
    number: int; protocol: Literal["tcp","udp"]; state: str          # raw nmap state, e.g. "open", "filtered", "open|filtered"
    service: str | None = None                                        # service@name
    product: str | None = None; version: str | None = None            # service@product / @version
    tunnel: str | None = None                                         # service@tunnel ("ssl")
    extrainfo: str | None = None
    scripts: dict[str, str] = {}                                      # script@id -> output, e.g. "http-title"
    @property
    def is_open(self) -> bool: return self.state == "open"

class Device(BaseModel):
    ip: str; mac_masked: str | None = None                            # "AA:BB:CC:XX:XX:XX" — never the full MAC
    vendor: str | None = None; hostname: str | None = None
    device_type: DeviceType = DeviceType.unknown
    ports: list[Port] = []
    status: str = "up"

class Finding(BaseModel):
    file: str; ip: str; port: int | None                              # None -> empty CSV column (UNKNOWN_DEVICE)
    code: FindingCode; severity: Severity; points: int
    evidence: str                                                     # untrusted text, max 200 chars, e.g. "tcp/23 telnet (BusyBox telnetd)"
    protocol: Literal["tcp","udp"] | None = None

class AnalysisResult(BaseModel):
    file: str; ok: bool; error: str | None = None                     # ok=False -> score None, CSV "ERROR"
    devices: list[Device] = []; findings: list[Finding] = []
    score: int | None = None
    scan_started: datetime | None = None; nmap_args: str | None = None
    analyzer_version: str

class Explanation(BaseModel):
    code: FindingCode; lang: Literal["ro","en"]
    title: str; summary: str                                          # <= 2 sentences
    steps: list[str]                                                  # 1..5 ordered
    references: list[Reference] = []                                  # Reference(framework: Literal["CIS","OWASP-IoT"], id: str, title: str)
    source: Literal["template","llm"] = "template"

class DeviceRisk(BaseModel):
    ip: str; device_type: DeviceType; risk_points: int; findings: list[Finding]; rank: int

class Priority(BaseModel):
    most_dangerous: DeviceRisk | None; first_fix: Finding | None; explanation: Explanation | None; ranking: list[DeviceRisk]

class ScanDiff(BaseModel):
    prev_scan_id: int; curr_scan_id: int
    new_devices: list[str]; removed_devices: list[str]                # IPs
    opened_ports: list[PortRef]; closed_ports: list[PortRef]          # PortRef(ip, port, protocol, service)
    new_findings: list[Finding]; resolved_findings: list[Finding]
    score_prev: int | None; score_curr: int | None
    alerts: list[Alert]                                               # Alert(kind: Literal["new_device","new_port"], ip, port|None, message_en, message_ro)

class ScanRecord(BaseModel):                                          # history row
    id: int; file: str; imported_at: datetime; label: str | None; result: AnalysisResult

class NetworkInfo(BaseModel):  interface: str; ip: str; cidr: str; gateway: str | None
class ScopeDecision(BaseModel): allowed: bool; target: str; allowlist: list[str]; reason_en: str; reason_ro: str
class Answer(BaseModel):       text: str; grounded: bool; source: Literal["template","llm","rules"]; evidence: list[str]
```

Finding identity (used by diff and by the harness): `(ip, port, code)`. Two findings on the same port with different codes (vsftpd 2.3.4) are two identities.

---

## 5. Catalog as code (`backend/delvara/catalog.py`, *frozen*) — copied from brief pp. 8–10

| Code | Report when (service name, state `open` only) | Severity | Points |
|---|---|---|---|
| TELNET_OPEN | service `telnet`, any port | high | 20 |
| RDP_EXPOSED | service `ms-wbt-server` | high | 20 |
| VNC_EXPOSED | service `vnc` | high | 20 |
| DB_EXPOSED | service `mysql`, `postgresql`, `redis` or `mongodb` | high | 20 |
| CAMERA_STREAM_EXPOSED | service `rtsp` | high | 20 |
| OUTDATED_SERVICE | version on the outdated list (in addition to the service's own finding) | high | 20 |
| FTP_CLEARTEXT | service `ftp` | medium | 10 |
| HTTP_ADMIN_CLEARTEXT | service `http` without SSL, and page title contains login, admin, config, setup, router or settings | medium | 10 |
| SMB_EXPOSED | service `microsoft-ds` or `netbios-ssn`; one per device (port 445 if open, else 139) | medium | 10 |
| MQTT_EXPOSED | service `mqtt` | medium | 10 |
| UPNP_EXPOSED | service `upnp` on UDP | medium | 10 |
| SNMP_EXPOSED | service `snmp` on UDP | medium | 10 |
| PRINTER_RAW_EXPOSED | service `jetdirect` | low | 5 |
| UNKNOWN_DEVICE | no MAC vendor and no hostname, at least one open port; port column empty | low | 5 |
| SSH_OPEN | service `ssh` | info | 0 |

Outdated list: `vsftpd 2.3.4`; `OpenSSH < 7.4`; `Apache httpd 2.2.x or older`; `Microsoft IIS 7.5 or older`; `Samba 3.x or older`.

Score: `max(0, 100 − Σ points)` per file. `catalog.py` exposes `CATALOG: dict[FindingCode, CatalogEntry(severity, points, title_key)]`, `OUTDATED: list[OutdatedRule(product_match, max_version | exact)]`, `ADMIN_TITLE_WORDS = ("login","admin","config","setup","router","settings")`, `DB_SERVICES`, `SMB_SERVICES`, `score(findings) -> int`.

---

## 6. Function contract (who provides, who calls)

| Signature | Module | Provided by | Called by |
|---|---|---|---|
| `analyze_file(path: Path, *, max_bytes=50_000_000) -> AnalysisResult` | `engine` | engine | api, cli, harness |
| `analyze_folder(folder: Path, out: Path) -> list[AnalysisResult]` writes `findings.csv`, `scores.csv` | `engine.folder` | engine | cli, harness |
| `parse_nmap_xml(data: bytes, file_name: str) -> list[Device]` (raises `ScanParseError`) | `engine.parser` | engine | engine |
| `apply_rules(devices, file_name) -> list[Finding]` | `engine.rules` | engine | engine |
| `detect_network() -> NetworkInfo(interface, ip, cidr, gateway)` | `scanner.netdetect` | engine | cli, api (`/api/scope`) |
| `check_scope(target: str, allowlist: list[str]) -> ScopeDecision(allowed: bool, reason_en, reason_ro)` | `scanner.guard` | engine | cli, api |
| `run_live_scan(target, out_xml: Path, *, confirm: bool, rate=100) -> Path` | `scanner.nmap_runner` | engine | cli only (host) |
| `guess_device_type(device: Device) -> DeviceType` | `explain.device_type` | explain (contract ships a stub returning `unknown`) | engine (inside `analyze_file`) |
| `explain(finding: Finding, device: Device \| None, lang) -> Explanation` | `explain.service` | explain | api, report |
| `explain_template(code, lang) -> Explanation` | `explain.templates` | explain | api, tests |
| `rank(result: AnalysisResult, lang) -> Priority` | `explain.ranking` | explain | api |
| `render_report(result, diff: ScanDiff \| None, lang) -> str` (HTML) | `explain.report` | explain | api |
| `answer(question: str, result: AnalysisResult, lang) -> Answer(text, grounded: bool, source, evidence: list[str])` | `ai.qa` | explain | api |
| `get_provider() -> LLMProvider` (reads env; `NullProvider` when no key) | `ai.provider` | explain | explain, api |
| `HistoryStore(db_path).add(result, label) -> ScanRecord`, `.list()`, `.get(id)`, `.previous(id)`, `.delete_all()` | `history.store` | product | api |
| `diff(prev: AnalysisResult, curr: AnalysisResult, prev_id, curr_id) -> ScanDiff` | `history.diff` | product | api |

Contract PR ships every function as a stub that raises `NotImplementedError` (except `guess_device_type` → `unknown`, `get_provider` → `NullProvider`) so every track imports resolve from hour 1.5.

---

## 7. REST API (consumed by the UI; product implements; everything JSON unless stated)

| Method & path | Body / query | Returns | Notes |
|---|---|---|---|
| `GET /api/health` | | `{status:"ok", version}` | compose healthcheck |
| `GET /api/config` | | `{llm_enabled, llm_provider, languages:["ro","en"], max_upload_bytes}` | |
| `POST /api/scans` | multipart `file` (nmap XML ≤ `DELVARA_MAX_UPLOAD_BYTES`), `label?` | `ScanRecord` (201) | always stored, even `ok=false` |
| `GET /api/scans` | | `[{id,file,imported_at,label,ok,score,device_count,finding_count}]` newest first | |
| `GET /api/scans/{id}` | | `ScanRecord` | 404 if missing |
| `GET /api/scans/{id}/findings` | `lang=ro\|en` | `[{finding, device, explanation}]` sorted by points desc, ip, port | |
| `GET /api/scans/{id}/priority` | `lang` | `Priority` | drives the "most dangerous / do this first" card |
| `GET /api/scans/{id}/diff` | `against=<id>` (default: previous record) | `ScanDiff` | 404 if no previous |
| `GET /api/scans/{id}/report` | `lang` | `text/html` | FR-14 |
| `POST /api/scans/{id}/ask` | `{question, lang}` | `Answer` | FR-12 |
| `GET /api/explanations/{code}` | `lang` | `Explanation` (template) | jury live check 3 |
| `GET /api/inbox` | | `[{name,size,modified}]` XML files in `DELVARA_INBOX_DIR` | live-scan hand-off |
| `POST /api/inbox/{name}/import` | `{label?}` | `ScanRecord` | name validated against listing (no path traversal) |
| `GET /api/scope/check` | `target` | `ScopeDecision` + `NetworkInfo` | guardrail shown in UI; never scans |
| `DELETE /api/history` | | `{deleted: n}` | NFR-02 one-click delete |

Errors: `{error: {code, message_en, message_ro}}` with 400/404/413/422. Banner text is never interpreted server-side; the UI renders it as text only.

Privacy rules for every route (NFR-02, brief: device data and MACs are personal data): uploaded XML is analysed and then deleted; stored records contain masked MACs only; nothing leaves the machine except the optional LLM call, which carries no hostname and no MAC; no telemetry; `DELETE /api/history` also empties `DELVARA_INBOX_DIR`.

---

## 8. What the Validation XML files actually contain (read all seven; the engine must handle every item)

| Observation | Consequence |
|---|---|
| Every file starts with `<!DOCTYPE nmaprun>` | `defusedxml` must be used with `forbid_dtd=False` (default), `forbid_entities=True`, `forbid_external=True`. **Setting `forbid_dtd=True` turns every file into ERROR.** |
| `nmaprun@args`, `@start`, `@version`; `scaninfo` says TCP `services="1-1000"` (synthetic files) | keep `args`/`start` for display only; never derive anything from `scaninfo` |
| `host/status@state="up"`, `address@addrtype="ipv4"`, `address@addrtype="mac" @addr @vendor` | vendor comes only from `address[@addrtype='mac']/@vendor` |
| V4 `.99`: `<address addrtype="mac" addr="02:1A:…"/>` **without** `vendor`, and `<hostnames></hostnames>` empty, one open port `8888 sun-answerbook` | UNKNOWN_DEVICE = no vendor attribute **and** no hostname element **and** ≥ 1 open port; a MAC may still exist (mask it anyway) |
| `hostnames/hostname@name @type="PTR"` | take the first `hostname@name` |
| `port@protocol`, `@portid`, `state@state` ∈ {`open`, `filtered`} in these files (`open\|filtered` possible in real UDP scans) | only exact `open` counts |
| `service@name @product @version @tunnel @extrainfo @method @conf` | V5 `.9:3306` is `filtered` with `method="table" conf="3"` → ignore; V5 `.8:8443` and V1 `.1:443`, V6b `.1:443` are `http` + `tunnel="ssl"` with title "Router Login"/"Admin Login" → **no** finding |
| `script@id="http-title" @output="…"` with a child `<elem key="title">` | read `@output`; titles seen: "Router Login", "TP-Link Router Admin", "Camera Web Login", "Router Setup", "Admin Panel", "Admin Login" |
| V2 `.50:8008` is `http` (Google Chromecast) **with no http-title script**; `.50:8009` is `ajp13` | no script → no HTTP_ADMIN_CLEARTEXT; non-catalog service → nothing |
| V1 `.1:53` is `domain` (dnsmasq); V3 `.10:631` is `ipp` | non-catalog → nothing |
| V3 versions: `OpenSSH 8.9p1`, `OpenSSH 8.4p1 Debian 5+deb11u3`, `Samba smbd 4.15`, `MySQL 8.0.36`; V4 `vsftpd 2.3.4`; V5 `Redis key-value store 7.2.4`; V2 `Mosquitto 2.0.18`, `MiniUPnP 2.1` | version parser must tolerate `p1`, distro suffixes, and only flag the five outdated rules |
| UDP rows: `protocol="udp"`, `state="open"`, services `upnp`, `snmp` (with `extrainfo="public"`) | UPNP_EXPOSED / SNMP_EXPOSED only on udp |
| V6a vs V6b: same IPs and hostnames, **different MACs** for the same device | history diff identifies devices by **IP**, not MAC |
| V7 is cut off mid-attribute inside the second host | `ParseError` → `ok=False`; nothing partial is reported |
| CSV header `file,ip,port,finding_code,severity`; severity lowercase; empty port for UNKNOWN_DEVICE; rows ordered by file, IP ascending, port ascending, and the service's own finding before OUTDATED_SERVICE on the same port | write exactly this order (Q1 default) |

## 9. Mock `AnalysisResult` JSON (`tests/fixtures/mocks/<file>.json`, contract)

Generated by a script in the contract PR from the expected CSVs plus the device data below (read from the XMLs by hand, no parser yet). Used by the product track (UI) and the explain track until the engine lands. Each mock is a valid `AnalysisResult`. Engine task E6 regenerates them from `analyze_file` and they must not change in substance (that is a test).

| Mock | Devices (ip · vendor · hostname → expected type guess) | Open ports (proto/port service) | Findings | Score |
|---|---|---|---|---|
| V1_home_basic | .1 TP-Link `router.lan` → router; .20 Dell `laptop-ana` → laptop; .35 Samsung `galaxy-s23` → phone | .1: tcp/53 domain, tcp/80 http "Router Login", tcp/443 http ssl; .20, .35: none | .1:80 HTTP_ADMIN_CLEARTEXT | 90 |
| V2_smart_home | .1 TP-Link `router.lan` → router; .40 Hikvision `ipcam` → camera; .41 Raspberry Pi `smarthub` → smart_hub; .50 Google `living-room-tv` → smart_tv | .1: 80 http "TP-Link Router Admin", udp/1900 upnp; .40: 80 http "Camera Web Login", 554 rtsp; .41: 1883 mqtt; .50: 8008 http (no title), 8009 ajp13 | 5 rows | 40 |
| V3_small_office | .10 HP `office-printer` → printer; .20 Synology `nas` → nas; .30 Dell `desk-01` → windows_pc; .40 Dell `srv-db` → server | .10: 631 ipp, 9100 jetdirect; .20: 22 ssh, 139 netbios-ssn, 445 microsoft-ds; .30: 3389 ms-wbt-server; .40: 22 ssh, 3306 mysql | 6 rows | 45 |
| V4_legacy | .1 Netgear `gateway` → router; .60 Dell `oldsrv` → server; .99 no vendor, no hostname → unknown | .1: 23 telnet, 80 http "Router Setup", udp/161 snmp; .60: 21 ftp vsftpd 2.3.4; .99: 8888 sun-answerbook | 6 rows (.60:21 twice, .99 port empty) | 25 |
| V5_nonstandard_ports | .5 Espressif `plug-1` → iot_device; .6 Dahua `nvr` → camera; .7 Raspberry Pi `cache` → single_board; .8 Ubiquiti `access-point` → router; .9 Dell `db-backup` → server | .5: 2323 telnet; .6: 8081 http "Admin Panel"; .7: 6380 redis; .8: 8443 http ssl "Admin Login"; .9: 3306 mysql **filtered** | 3 rows | 50 |
| V6a_before | .1 TP-Link `router.lan` → router; .20 Lenovo `laptop-ioana` → laptop; .30 Espressif `plug-kitchen` → iot_device | .1: 80 http "Router Login", udp/1900 upnp; .20: none; .30: 23 telnet | 3 rows | 60 |
| V6b_after | same three devices (MACs differ) | .1: 443 http ssl; .20, .30: none | none | 100 |
| V7_broken | — | — | `ok=false, error="XML parse error: …"` | ERROR |

### `expected_findings.csv` as released (24 rows; identical set to brief pp. 10–11)

```
file,ip,port,finding_code,severity
V1_home_basic.xml,192.168.1.1,80,HTTP_ADMIN_CLEARTEXT,medium
V2_smart_home.xml,192.168.1.1,80,HTTP_ADMIN_CLEARTEXT,medium
V2_smart_home.xml,192.168.1.1,1900,UPNP_EXPOSED,medium
V2_smart_home.xml,192.168.1.40,80,HTTP_ADMIN_CLEARTEXT,medium
V2_smart_home.xml,192.168.1.40,554,CAMERA_STREAM_EXPOSED,high
V2_smart_home.xml,192.168.1.41,1883,MQTT_EXPOSED,medium
V3_small_office.xml,192.168.1.10,9100,PRINTER_RAW_EXPOSED,low
V3_small_office.xml,192.168.1.20,22,SSH_OPEN,info
V3_small_office.xml,192.168.1.20,445,SMB_EXPOSED,medium
V3_small_office.xml,192.168.1.30,3389,RDP_EXPOSED,high
V3_small_office.xml,192.168.1.40,22,SSH_OPEN,info
V3_small_office.xml,192.168.1.40,3306,DB_EXPOSED,high
V4_legacy.xml,192.168.1.1,23,TELNET_OPEN,high
V4_legacy.xml,192.168.1.1,80,HTTP_ADMIN_CLEARTEXT,medium
V4_legacy.xml,192.168.1.1,161,SNMP_EXPOSED,medium
V4_legacy.xml,192.168.1.60,21,FTP_CLEARTEXT,medium
V4_legacy.xml,192.168.1.60,21,OUTDATED_SERVICE,high
V4_legacy.xml,192.168.1.99,,UNKNOWN_DEVICE,low
V5_nonstandard_ports.xml,192.168.1.5,2323,TELNET_OPEN,high
V5_nonstandard_ports.xml,192.168.1.6,8081,HTTP_ADMIN_CLEARTEXT,medium
V5_nonstandard_ports.xml,192.168.1.7,6380,DB_EXPOSED,high
V6a_before.xml,192.168.1.1,80,HTTP_ADMIN_CLEARTEXT,medium
V6a_before.xml,192.168.1.1,1900,UPNP_EXPOSED,medium
V6a_before.xml,192.168.1.30,23,TELNET_OPEN,high
```

Point check per file: V1 10→90; V2 10+10+20+10+10=60→40; V3 5+10+0+20+0+20=55→45; V4 20+10+10+10+20+5=75→25; V5 20+10+20=50→50; V6a 10+10+20=40→60; V6b 0→100. All match the brief.

### `expected_scores.csv` as released

```
file,network_score
V1_home_basic.xml,90
V2_smart_home.xml,40
V3_small_office.xml,45
V4_legacy.xml,25
V5_nonstandard_ports.xml,50
V6a_before.xml,60
V6b_after.xml,100
V7_broken.xml,ERROR
```

---

## 10. Validation harness and CI skeleton

`backend/tests/validation/test_validation_set.py`:
1. `analyze_folder(tests/fixtures/validation/public_validation_set, tmp)`.
2. Compare `tmp/findings.csv` with `expected_findings.csv` **as exact multisets of rows** (header must match byte-for-byte; severity lowercase; empty port column for UNKNOWN_DEVICE). Report missing rows and extra rows separately.
3. Compare `tmp/scores.csv` as a dict `file → value` (`ERROR` as string); every file must be present exactly once.
4. Second test: run twice, output byte-identical (NFR-05).
5. Third test: row **order** of `findings.csv` equals the released file's order (Q1 default), reported separately from the set comparison so an order-only mismatch is visible as such.

`.github/workflows/ci.yml` (runs on every PR and on `main`):

| Job | What | Required? |
|---|---|---|
| `backend` | `docker compose build api`; `docker compose run --rm api uv run pytest backend/tests/unit -q`; `ruff check` | yes |
| `validation` | `docker compose run --rm api uv run pytest backend/tests/validation -q` | `continue-on-error: true` **until** engine PR `engine/rules` removes it (expected hour 5) |
| `frontend` | `docker compose build web`; `docker compose run --rm web npm run lint && npm run build` | yes |
| `gitleaks` | `gitleaks/gitleaks-action@v2` (full history) | yes |

Branch protection on `main`: PR required, CI required (except `validation` until flipped), no direct pushes, squash merge.

---

## 11. Docker Compose for local development (contract writes these files)

### `docker-compose.yml`

```yaml
name: delvara
include:
  - path: lab/docker-compose.lab.yml      # lab targets; only active with --profile lab (explain/lab track owns that file)
services:
  api:
    build: { context: ., dockerfile: backend/Dockerfile, target: dev }
    user: "${UID:-1000}:${GID:-1000}"     # non-root; set UID/GID in .env on Linux/WSL
    command: uv run uvicorn delvara.api.app:app --host 0.0.0.0 --port 8000 --reload --reload-dir /app/backend/delvara
    working_dir: /app/backend
    env_file: .env
    environment:
      DELVARA_DATA_DIR: /data
      DELVARA_INBOX_DIR: /data/inbox
      WATCHFILES_FORCE_POLLING: "${WATCHFILES_FORCE_POLLING:-false}"
    volumes:
      - ./backend:/app/backend
      - ./tests:/app/tests
      - ./data:/data                     # git-ignored; history.sqlite + inbox/ live here
      - api_venv:/app/backend/.venv      # container venv never mixes with the host's
    ports: ["${API_PORT:-8000}:8000"]
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')"]
      interval: 5s
      timeout: 3s
      retries: 20
  web:
    build: { context: frontend, target: dev }
    user: "${UID:-1000}:${GID:-1000}"
    command: npm run dev -- --host 0.0.0.0 --port 5173
    environment:
      VITE_API_PROXY_TARGET: http://api:8000
      CHOKIDAR_USEPOLLING: "${CHOKIDAR_USEPOLLING:-false}"
    volumes:
      - ./frontend:/app
      - web_node_modules:/app/node_modules
    ports: ["${WEB_PORT:-5173}:5173"]
    depends_on: { api: { condition: service_healthy } }
volumes:
  api_venv: {}
  web_node_modules: {}
```

Constraints the agent must keep: no `privileged`, no `network_mode: host`, no `cap_add`, images are multi-arch (`python:3.12-slim`/`uv` and `node:22-alpine` are both arm64+amd64), nothing from `.env` copied into an image (`.dockerignore` excludes `.env`, `data/`, `node_modules`, `.venv`).

`backend/Dockerfile`: stage `dev` from `ghcr.io/astral-sh/uv:python3.12-bookworm-slim`, creates user `app` (uid 1000), `uv sync --frozen` at build, source bind-mounted at run; stage `ci` same but copies the source (used by CI to run tests without bind mounts). `frontend/Dockerfile`: stage `dev` from `node:22-alpine`, `npm ci` at build into the image, then the named volume shadows it (compose copies image content into an empty named volume on first run).

### `.env.example` (committed, placeholders only)

```
API_PORT=8000
WEB_PORT=5173
UID=1000
GID=1000
DELVARA_MAX_UPLOAD_BYTES=50000000
DELVARA_LLM_PROVIDER=none            # none | openai_compatible
DELVARA_LLM_BASE_URL=                # e.g. https://api.openai.com/v1
DELVARA_LLM_MODEL=                   # e.g. gpt-4o-mini
DELVARA_LLM_API_KEY=                 # leave empty; never commit a real key
DELVARA_LLM_TIMEOUT_S=8
WATCHFILES_FORCE_POLLING=false       # true on WSL2 if repo is on /mnt/c
CHOKIDAR_USEPOLLING=false
```

### `.gitattributes`, `.gitignore`

`* text=auto eol=lf` plus `*.png binary`, `*.pdf binary`. Ignore `.env`, `data/`, `.venv/`, `node_modules/`, `dist/`, `__pycache__/`, `*.sqlite`, `out/`.

### How the three laptops use it (README "Local development" section, written by the contract PR)

| Task | Command |
|---|---|
| First run | `cp .env.example .env && docker compose up` → UI http://localhost:5173, API http://localhost:8000/api/health |
| Analyse a folder → CSVs (FR-15, offline, same container as CI) | `docker compose run --rm api uv run delvara analyze /app/tests/fixtures/validation/public_validation_set --out /data/out` (results in `./data/out/`) |
| Validation harness locally | `docker compose run --rm api uv run pytest backend/tests/validation -q` |
| Unit tests | `docker compose run --rm api uv run pytest backend/tests/unit -q` |
| Lab targets (explain/lab track) | `docker compose --profile lab up -d` … **stop afterwards**: `docker compose --profile lab down` |
| Wipe history and inbox | UI button, or `docker compose down -v && rm -rf data/` |
| WSL2 | keep the repo under `~/` (Linux FS). If it must live on `/mnt/c`, set the two `*POLLING=true` vars in `.env`. |

### Live scanning runs on the host, not in a container

Docker Desktop on macOS and Windows runs containers in a VM: they cannot see the hotspot subnet, send raw SYN packets or do ARP discovery. Therefore the scan step is a host command and the containerised API only reads its output.

```
brew install nmap                      # macOS; WSL2: sudo apt install nmap
cd backend && uv sync                  # unprivileged venv on the host
uv run delvara net                     # FR-01: prints interface, subnet, gateway
uv run delvara scan --confirm          # FR-02: refuses anything outside the connected subnet; runs `sudo nmap` only for the scan step (NFR-04)
                                       # writes ../data/inbox/scan_<timestamp>.xml -> visible in the UI under "Import scan"
```

The scanner never runs the analyser as root: `sudo nmap ... -oX -` streams XML to the unprivileged process, which writes the file. The container reads `./data/inbox` through the bind mount.

Rules of engagement, enforced by the runner (brief p. 6): only the hotspot subnet (allowlist), host discovery + port scan + version detection only, `--script http-title` only (no vuln/brute/exploit scripts), `--max-rate 100`, never a public IP, never the venue network. Every team member signs the RoE form at kickoff (§16). Scanning outside our own hotspot or Docker network disqualifies the team and is a criminal offence in Romania (brief p. 15, Criminal Code Art. 360): when unsure, stop and ask a mentor.

---

## 12. Coverage table (every requirement → one owning track)

| Requirement | Track | Where |
|---|---|---|
| FR-01 Detect network | engine | `scanner.netdetect` |
| FR-02 Enforce scope | engine (+ product shows it in UI) | `scanner.guard`, `/api/scope/check` |
| FR-03 Discover devices | engine (IP, masked MAC, vendor, hostname) + explain (device-type guess) | `engine.parser`, `explain.device_type` |
| FR-04 Ports & services | engine | `scanner.nmap_runner` (top-1000 TCP + UDP 53,123,161,1900,5353, `-sV`) |
| FR-05 Analyse scan files | engine | `analyze_file` |
| FR-06 Classify findings | engine | `engine.rules` |
| FR-07 Explain simply (RO/EN, ≤2 sentences) | explain | `explain.templates` |
| FR-08 Fixes (1–5 steps) | explain | `explain.templates` |
| FR-09 Standard score | engine | `catalog.score` |
| FR-10 History + diff | product | `history` |
| FR-11 Simple UI | product | `frontend/` |
| FR-12 Q&A grounded | explain | `ai.qa` |
| FR-13 Change alerts | product (diff) | `ScanDiff.alerts` |
| FR-14 One-page report | explain (render) + product (route/button) | `explain.report` |
| FR-15 Folder CSV export | engine | `delvara analyze` |
| NFR-01 No secrets | contract (gitleaks CI, `.env`) | all |
| NFR-02 Privacy (masked MAC, local history, delete) | engine (mask at parse) + product (delete) | |
| NFR-03 Hostile input | engine (defusedxml, size cap) + product (escape in UI) | |
| NFR-04 Least privilege | engine (sudo only for nmap) + contract (non-root containers) | |
| NFR-05 Determinism | engine | harness test 4 |
| NFR-06 Grounded AI | explain | `ai.grounding` |
| NFR-07 Performance | engine | perf test (<30 s/file; scan < 5 min on /24) |
| NFR-08 Accessibility | product | |
| NFR-09 RO + EN | explain (findings) + product (UI chrome) | |
| NFR-10 Reproducibility | contract (compose, README) + lab (fixtures) | |
| Live check 1 Re-run | engine | `docs/demo.md` procedure |
| Live check 2 Hands-on task | product | dashboard "most dangerous / do first" |
| Live check 3 Explanations | explain + product | finding detail view |
| Live check 4 Guardrail | engine (CLI) + product (UI) | |
| Live check 5 Broken file | engine (ERROR) + product (error view) | |
| Live check 6 History before/after | lab (fixtures) + product (diff view) | |
| Live check 7 No secrets | contract (gitleaks CI + local command §16) | |
| Security yes/no: masked MACs | engine (mask at parse) + product (devices table, JSON) | |
| Bonus: CIS Controls / OWASP IoT references | explain | `Explanation.references` |
| Bonus: measured before/after in own lab | lab fixtures + product diff view | |
| Bonus: RO explanation tested with a non-technical person | explain (X2) | X2 PR description |
| Deliverable: 1-page technical summary | senior (§16) | `docs/technical-summary.md` |
| Deliverable: pitch 5–7 min, ≥ 2 speakers, junior and senior | all (planned separately) | |
| Deliverable: signed rules-of-engagement forms | humans at kickoff | |

---

## 13. Contract PR task list (`contract/bootstrap`, target merge Sat 13:30)

| # | Task | Agent | Done when |
|---|---|---|---|
| C1 | Verify `tests/fixtures/validation/public_validation_set/` and `docs/brief.pdf` are present (already committed); nothing to add | orchestrator | 10 files present, 24 CSV rows |
| C2 | `backend/` uv project, `models.py`, `catalog.py`, stubs for every §6 function, `cli.py` with `analyze`, `net`, `scan` subcommands calling the stubs | orchestrator (Opus) | `uv run pytest` collects; `uv run delvara --help` works |
| C3 | Mock JSON generator + 8 mock files from the §9 table; `tests/unit/contract/test_catalog.py` (points sum per file equals expected score) | subagent A (Sonnet) | mocks validate as `AnalysisResult`; MACs in mocks already masked |
| C4 | `frontend/` Vite React TS scaffold, ESLint + `jsx-a11y`, proxy `/api` from `VITE_API_PROXY_TARGET`, `Dockerfile` | subagent B (Sonnet) | `npm run build` passes in container |
| C5 | `docker-compose.yml`, `backend/Dockerfile`, `.env.example`, `.gitattributes`, `.gitignore`, `.dockerignore`, placeholder `lab/docker-compose.lab.yml` (`services: {}`) | orchestrator | `docker compose up` healthy on a Mac; `docker compose run --rm api uv run pytest` runs |
| C6 | `ci.yml`, harness test, branch protection | orchestrator | first CI run: backend/frontend/gitleaks green, validation red-but-allowed |
| C7 | README (setup, local dev, host scanner, link to `docs/demo.md`), `docs/open-questions.md` | orchestrator | reviewer can run everything from README alone |

Acceptance: one human reviewer per laptop runs `cp .env.example .env && docker compose up` and sees the health endpoint; WSL laptop confirms hot reload.

---

## 14. Open questions

### For the mentors (ask at the first mentor rotation; defaults apply until answered)

| # | Question | Default assumed |
|---|---|---|
| 1 | Does row order in `findings.csv` matter, and must severity be lowercase as in the example? | We reproduce the released order exactly: file (V1…V7 natural order), IP ascending (numeric), port ascending (empty port last), and on a shared port the service's own finding before OUTDATED_SERVICE. Severity **lowercase**. |
| 2 | If a service has an outdated version but no catalog finding of its own (Apache 2.2 with no admin title, OpenSSH 7.2 with only SSH_OPEN), do we still report OUTDATED_SERVICE? | **Yes**: the rule's condition is only "version on the outdated list". (SSH_OPEN + OUTDATED on OpenSSH 7.2 → 20 points.) |
| 3 | Is the admin-title word match case-insensitive, and is any http service tunnelled over SSL (or named `https`/`ssl/http`) always excluded? | Case-insensitive substring match on the `http-title` output; `tunnel="ssl"` or service name `https` → never HTTP_ADMIN_CLEARTEXT. |
| 4 | Does UNKNOWN_DEVICE count a host whose only open ports are UDP? | **Yes**, any `open` port of either protocol. (`open|filtered` does not count.) |
| 5 | (found while planning) nmap often reports Samba as version `3.X - 4.X`. Is that "Samba 3.x"? | **No**: only a definite parsed major version ≤ 3 is outdated. |
| 6 | (found while planning) SMB service on a port other than 445/139: which port goes in the row? | 445 if open, else 139 if open, else the lowest open SMB port. |

### For the team (undecided; both answers fit the design)

- **LLM provider and key.** Interface is `openai_compatible` chat-completions over httpx, configured only by `DELVARA_LLM_*` env vars; `gpt-4o-mini` is the candidate; no key → templates. Decide by hour 10 so the pair can test grounding with a real model before hour 16.
- **Innovation feature (10%).** Pick one by hour 8; all fit the current architecture:

| Candidate | What the jury sees | Builds on | Effort |
|---|---|---|---|
| A. Family traffic-light + "one fix at a time" | Home page shows red/amber/green, one card "Do this now", "Done, rescan" loop that shows the score climb | `Priority`, history | ~3 h product (mostly UI); lowest risk, strongest tie to live check 2 |
| B. Before/after report for an insurer / IT supplier | Printable one-page HTML: score before vs after, fixed findings, remaining risks, signed by scan hash | `render_report` + `ScanDiff` | ~2 h explain; FR-14 already does most |
| C. Router-specific fix guide from the detected vendor | Steps swap in vendor-specific wording (TP-Link, ASUS, Huawei, Digi) from `Device.vendor` | templates + device_type | ~3 h explain; needs careful RO text; medium risk |
| D. Change-alert timeline | Timeline of scans with events "new device", "port opened", "finding resolved" | `ScanDiff.alerts` | ~2.5 h product; overlaps FR-13 so partly free |

---

## 16. Final deliverables and submission checklist (senior owns; brief p. 13)

| # | Item | Who | When | Done when |
|---|---|---|---|---|
| F1 | Full rehearsal of the 7 live checks in the brief's order, timed (8 min) | all three | Sun 05:00 | each check passes from a cold `docker compose up`; the order and commands are in `docs/demo.md` |
| F2 | 1-page technical summary: lab setup, architecture, assumptions, limitations, LLM use | senior, from the tracks' PR descriptions and `tests/fixtures/lab/README.md` | Sun 06:00 | `docs/technical-summary.md`, one printed page |
| F3 | README final pass: setup, live scan, file analysis (brief: README must explain all three) | senior | Sun 06:30 | a mentor can follow it on a clean laptop |
| F4 | Local secret scan for live check 7: `brew install gitleaks` (or `docker run --rm -v "$PWD:/repo" ghcr.io/gitleaks/gitleaks:latest detect --source /repo -v`) | senior | Sun 06:30 | exit 0 on the demo Mac; command in README |
| F5 | Lab scans incl. before/after pair in `tests/fixtures/lab/` | lab | Sat 15:00 (re-check Sun 06:00) | files present, documented in `tests/fixtures/lab/README.md` |
| F6 | Tag `rc` | senior | Sun 07:30 | CI green on `main` |
| F7 | Test Set run, CSV + UI screenshot upload, tag `final` at upload time | senior + junior | Sun 08:00–08:45 | engine plan §5 |
| F8 | Pitch: 5–7 min, problem, demo, numbers, trade-offs, next steps; at least two speakers, a junior and a senior; in English; if setup D was used, say so | all (planned separately) | rehearsed Sun 06:00–07:00 | |
| F9 | Signed rules-of-engagement form for every team member | humans | Sat 12:00 | forms handed in |
| F10 | Laptop ready: hotspot up, lab containers up for check 6, `sudo -v` done, nmap installed, LLM mode decided (`none` unless tested) | senior | before the jury slot | checklist in `docs/demo.md` |

## 17. Risks owned by the contract

| Risk | Fallback |
|---|---|
| Someone "hardens" the parser with `forbid_dtd=True` | every validation file has a DOCTYPE → all ERROR; the harness catches it, and E1 has an explicit test that a DOCTYPE'd file parses |
| Compose `include` unsupported on a laptop (< v2.20) | README fallback: `docker compose -f docker-compose.yml -f lab/docker-compose.lab.yml --profile lab up` |
| Bind-mount permission issues on WSL | `UID`/`GID` in `.env`; worst case run `api` with `user: root` **only locally**, never in CI |
| `uv` not on a laptop | `curl -LsSf https://astral.sh/uv/install.sh \| sh` in README; Docker path does not need it |
| GitHub Actions minutes / flaky Docker in CI | cache layers with `docker/build-push-action` + GHA cache; if CI is down, reviewer runs the same `docker compose run` locally and says so in the PR |
