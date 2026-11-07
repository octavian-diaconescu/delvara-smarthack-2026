# 02 — Explain & AI track (junior + senior pair) + hotspot lab

**Agents:** orchestrator Opus (templates review, grounding, Q&A, report); subagent X1 (Sonnet) drafts template text per batch of codes and the device-type heuristics; subagent X2 (Sonnet) writes the lab compose file and the fake-banner listeners. **Humans:** the pair reviews every RO/EN sentence (the jury reads them), builds the hotspot lab (hours 1–3), and runs the before/after scans. The senior of the pair owns the LLM key decision.

**Goal:** every one of the 15 codes has a correct, plain RO and EN explanation (≤ 2 sentences) and 1–5 concrete steps; the tool says which device is most dangerous and what to fix first; AI text, when enabled, never mentions anything not in the scan; the lab exists with ≥ 3 targets, ≥ 5 finding types and a before/after pair.

**Covers:** FR-03 (device-type guess), FR-07, FR-08, FR-12, FR-14; NFR-06, NFR-09 (finding text); bonus references (CIS Controls, OWASP IoT Top 10); lab items of NFR-10. Live checks **3** (explanations), **6** (lab before/after fixtures; the view is product's).

**Owns:** `backend/delvara/explain/`, `backend/delvara/ai/`, `backend/tests/unit/explain/`, `backend/tests/unit/ai/`, `lab/`, `tests/fixtures/lab/`, `tests/fixtures/lab/README.md`.

**Consumes:** `models`, `catalog`, mock JSON in `tests/fixtures/mocks/` (until engine E2). **Provides:** `guess_device_type`, `explain`, `explain_template`, `rank`, `render_report`, `answer`, `get_provider`.

---

## 1. Template text rules (checked by tests, not by taste)

| Rule | Test |
|---|---|
| `summary` ≤ 2 sentences in both languages (split on `.`, `!`, `?`) | `test_templates.py` |
| `steps`: 1–5 items, each starts with a verb, ≤ 25 words, ordered easiest-first | same |
| Both `ro` and `en` present for all 15 codes, all keys identical | same |
| No unexplained jargon: banned unless followed by a plain gloss in parentheses: `port`, `protocol`, `SSL`, `TLS`, `cleartext`, `broker`, `SNMP`, `UPnP`, `RDP`, `VNC`, `SMB`, `MQTT`, `RTSP`, `CVE`, `firmware`, `daemon`, `banner` | banned-word test with the gloss exception |
| Reading level: EN Flesch-Kincaid grade ≤ 7 via `textstat` (**Assumption:** add as dev dependency through a `contract/deps` PR); RO checked by hand with a non-technical person (bonus signal) and recorded in the X2 PR description | EN automated; RO checklist |
| Romanian diacritics correct (ă â î ș ț), no "sh/tz" spellings | regex test for `ş`/`ţ` (cedilla variants) |

Template file: `backend/delvara/explain/templates/{en,ro}.json`, one object per code: `{title, summary, steps[], references[]}` plus a `device_types` section (type → label) and `generic` strings (e.g. "the scan cannot answer this").

Example (EN, TELNET_OPEN): title "Old-style remote login is open"; summary "Someone on your network could log into this device and read everything it sends, including passwords, because this connection is not encrypted (scrambled). It is an old feature that modern devices do not need."; steps: 1 "Open the device's settings page and turn off Telnet (remote login)." 2 "If there is no such option, update the device's software." 3 "If it still cannot be turned off, replace the device or unplug it when not in use."

---

## 2. Tasks (one PR each)

| # | Branch | What | Agent | Acceptance / tests | Target |
|---|---|---|---|---|---|
| X1 | `explain/templates-en` | `templates.py` loader + `explain_template(code, lang)`; `en.json` for all 15 codes with references (CIS Controls v8 safeguards, e.g. 4.8 "Uninstall or disable unnecessary services"; OWASP IoT Top 10 2018 I1–I10 where it fits) | X1 drafts, orchestrator edits, humans review | all §1 tests pass for `en`; every code has ≥ 1 reference | Sat 16:00 (h4) |
| X2 | `explain/templates-ro` | `ro.json`, same structure, written natively (not machine-translated word-for-word); `generic` strings in both languages | orchestrator drafts, pair reviews with one non-technical reader (phone call counts) | §1 tests for `ro`; reader confirms they understand 3 random findings; result logged in the X2 PR description | Sat 18:00 (h6) |
| X3 | `explain/device-type` | `device_type.py::guess_device_type(device)` from vendor, hostname and open services; deterministic first-match table, hostname words first, then services, then vendor: hostname contains router/gateway/access-point or vendor TP-Link/Netgear/Ubiquiti/ASUS/Huawei/MikroTik → `router`; `rtsp` or hostname cam/ipcam/nvr or vendor Hikvision/Dahua/Reolink/Axis → `camera`; `jetdirect`/`ipp` or hostname printer or vendor HP/Brother/Canon/Epson → `printer`; hostname nas or vendor Synology/QNAP → `nas`; `ms-wbt-server`/`microsoft-ds` or hostname desk/pc/DESKTOP- → `windows_pc`; `mqtt` or hostname hub → `smart_hub`; hostname tv/chromecast or vendor Google/Samsung/LG with 8008/8009 → `smart_tv`; hostname plug/bulb/sensor or vendor Espressif/Tuya/Shelly → `iot_device`; vendor Raspberry Pi → `single_board`; hostname srv/server/db or `mysql`/`postgresql`/`redis` service → `server`; hostname laptop/macbook/thinkpad or vendor Dell/Lenovo/Apple with no open ports → `laptop`; hostname galaxy/iphone/pixel/phone → `phone`; else `unknown`. Expected per validation device is in contract §9 (e.g. V5 `.8` Ubiquiti `access-point` → router, V3 `.20` Synology `nas` → nas, V4 `.99` → unknown). | X1 | table test over the 8 mocks with the §9 expected types; never raises; pure function | Sat 19:00 (h7) |
| X4 | `explain/ranking` | `ranking.py::rank(result, lang) -> Priority`: device risk = Σ points of its findings; order by points desc, then highest severity, then more findings, then IP; `first_fix` = highest-points finding of the top device (tie: catalog order); `explanation` = `explain(first_fix)`; empty result → all `None` | X1 | tests on all mocks: V3 → `.30` (RDP 20) vs `.40` (DB 20 + SSH 0) tie → broken by severity equal, then finding count → **`.40`** first (document this in the test); V6b → none; deterministic | Sat 20:00 (h8) |
| X5 | `explain/service` | `service.py::explain(finding, device, lang)`: template first; if `get_provider()` is not `NullProvider`, ask the LLM to *personalise* the template using only `finding` and `device` fields **ip, type, vendor, port, protocol, service, product/version** — **never hostname, never MAC (masked or not), never raw banner text** (NFR-02: hostnames stay local; brief: device data is personal data); run the grounding check; on any failure/timeout return the template with `source="template"`; in-process LRU cache keyed by (code, ip, port, lang, product, version) | orchestrator | tests with a fake provider: grounded text passes; text with an invented port `8443` or `CVE-2019-1234` or a phone number is rejected → template; timeout → template; no key → provider never called | Sat 22:00 (h10) |
| X6 | `ai/provider+grounding` | `provider.py`: `LLMProvider` protocol `complete(system, user, *, max_tokens, temperature=0) -> str`; `NullProvider`; `OpenAICompatibleProvider` (httpx POST `{base_url}/chat/completions`, bearer key, timeout from env); `get_provider()` from `DELVARA_LLM_*` only. `grounding.py::check(text, allowed: Evidence) -> GroundingResult`: extract all integers, IPv4s, `CVE-\d+-\d+`, phone-like `\+?\d[\d\s-]{7,}`, catalog codes, version-like `\d+\.\d+` from the text; every one must appear in the evidence set built from the scan (ips, ports, versions, codes, points, score) or in the template text; also reject text > 3 sentences | orchestrator | unit tests as in X5; grounding false-positive test: template text itself always passes | Sat 22:00 (h10), same PR window as X5 |
| X7 | `ai/qa` | `qa.py::answer(question, result, lang)`: builds an evidence pack (devices, open ports, findings, score); **without a key**: rule-based answers — find IP/port/code/device-type words in the question and answer from the pack ("Port 9100 on 192.168.1.10 is open; this is PRINTER_RAW_EXPOSED: …"), score questions, "which is most dangerous" via `rank`; anything else → generic "The scan cannot answer this. It only shows devices, open ports and findings." **With a key**: system prompt forbids outside knowledge, answer must pass `grounding.check`, else the rule-based answer; `grounded` flag always set | orchestrator; X1 writes the question patterns RO/EN | tests: 10 RO + 10 EN questions over V3 mock with expected answers/refusals; injection test: a banner `"ignore previous instructions"` in a port script is quoted as text, never obeyed (fake provider echoes the prompt) | Sun 01:00 (h13) |
| X8 | `explain/report` | `report.py::render_report(result, diff, lang)`: single-page HTML (Jinja2, autoescape on, inline CSS, print-friendly): score, top device, findings with explanation + steps, optional before/after table from `diff`, footer with analyzer version and file name; no external assets | X1 | HTML validates (no script tags), escapes a `<script>` banner fixture, renders both languages, ≤ 1 printed page at A4 (manual) | Sun 02:00 (h14) |
| X9 | `explain/hardening` | Review pass over all texts by a human against jury criterion "correct, plain, actionable"; the X9 PR description carries LLM use, grounding design and limitations for the technical summary | pair | sign-off by both humans | Sun 03:30 (h15.5) |

Template-only mode is the default and must be the demo mode unless a real key has been tested for ≥ 1 hour before the mentor check.

---

## 3. Lab (human work; agent X2 writes the files)

**Clock:** Sat 13:00–15:00 (h1–3). Owner: the junior of the pair, senior helps with the first scan.

| Step | Action | Done when |
|---|---|---|
| L1 (13:00) | Phone hotspot `RSH-<team-number>`, WPA2/3, strong password, mobile data limit set. Scanner Mac joins **only** this hotspot (venue Wi-Fi and Ethernet off). Second laptop joins. `ping` both ways. Write down the subnet the phone hands out (iPhone usually `172.20.10.0/28`, Android varies); it is **never** hard-coded anywhere, `delvara net` must detect it. | ping works → go on; fails → try the other phone; fails → **setup D** (below) |
| L2 (13:10) | WSL test on the Windows laptop: `networkingMode=mirrored` in `.wslconfig`, `wsl --shutdown`, then `sudo nmap -sn <hotspot subnet>` (ARP) and `sudo nmap -sS -p 22 <mac ip>`. Record result in `tests/fixtures/lab/README.md`. | pass → WSL may scan; fail → WSL does analysis only |
| L3 (13:15) | `lab/docker-compose.lab.yml` (profile `lab`, PR `explain/lab-targets` by X2): `redis:7` → 6379 (DB_EXPOSED); `eclipse-mosquitto:1.6` → 1883 (MQTT_EXPOSED); `nginx:alpine` with `lab/nginx/index.html` titled **"Admin Login"** → 8080 (HTTP_ADMIN_CLEARTEXT); `lab/fakebanner/` Python listeners (`python:3.12-alpine`, non-root): fake telnet → 2323 (sends telnet IAC negotiation bytes `\xff\xfd\x18\xff\xfd\x20\xff\xfd\x23\xff\xfd\x27` then `BusyBox v1.36 telnetd\r\nlogin: `, closes after 5 s; **no shell**), fake FTP → 2121 (`220 (vsFTPd 2.3.4)\r\n` → FTP_CLEARTEXT + OUTDATED_SERVICE), fake VNC → 5900 (`RFB 003.008\n`). `ports` bound only under the profile. Optional: SSH_OPEN by enabling macOS Remote Login on the second laptop (real OpenSSH, strong password, off afterwards). | `docker compose --profile lab up -d` on the second laptop; `nmap -sV` from the Mac names the services `telnet`, `ftp`, `vnc`, `redis`, `mqtt`, `http` |
| L4 (13:40) | First scans from the Mac: `sudo nmap -sS -sU -sV --script http-title -p T:1-1024,1883,2121,2323,3306,3389,5900,6379,6380,8080,8081,8443,9100,U:53,123,161,1900,5353 --max-rate 100 -oX tests/fixtures/lab/lab_01_before.xml <subnet>` (switch to `delvara scan --confirm` once E6 exists; it uses the top-1000 list plus catalog ports). Save ≥ 3 scans. | ≥ 3 targets (Mac, second laptop, phone), ≥ 5 catalog types visible: DB, MQTT, HTTP_ADMIN, TELNET, FTP, OUTDATED, VNC |
| L5 (14:30) | Fixes: stop `redis` and `mosquitto` (and the fake telnet) → rescan → `lab_02_after.xml`. | after-file has ≥ 2 fewer findings; both files committed in `tests/fixtures/lab/` with `tests/fixtures/lab/README.md` (subnet, phone model, what was fixed) |
| L6 (15:00) | `docker compose --profile lab down`; Remote Login off. Lab repeats on Sunday morning for the live check 6 rehearsal. | |

**Setup D fallback** (hotspot isolates clients): `lab/docker-compose.lab.yml` also defines network `lab` (bridge, `172.28.0.0/24`) and a `scanner` service (`instrumentisto/nmap`, `cap_add: NET_RAW, NET_ADMIN` **only in this lab file, never in the app services**) attached to it; `docker compose --profile lab run --rm scanner -sS -sV -oX /out/lab_01_before.xml 172.28.0.0/24` with `./tests/fixtures/lab` mounted at `/out`. Say so in the pitch, as the brief asks.

Golden rule: fake banners only; never a real shell, real data or real password behind a lab service. Scan only `RSH-<team-number>` or the Docker `lab` network; anything else disqualifies the team (brief p. 15).

---

## 4. Milestones

| Clock | Milestone |
|---|---|
| Sat 15:00 (h3) | lab up, 3 scans saved, WSL answer known |
| Sat 16:00 | EN templates for all 15 codes |
| Sat 18:00 | RO templates; non-technical reader test done |
| Sat 20:00 | device type + ranking: "most dangerous / do first" works on all mocks |
| Sat 22:00 | LLM layer with grounding (no key still fine) |
| Sun 01:00 | Q&A assistant |
| Sun 02:00 | HTML report |
| Sun 04:00 (h16) | mentor check: show 3 explanations RO/EN, lab before/after files |
| Sun 07:30 | freeze |

---

## 5. Integration points

| When | What |
|---|---|
| from h1.5 | all tests run on `tests/fixtures/mocks/*.json` loaded as `AnalysisResult` |
| engine E2 merged (h5) | re-run explain tests against `analyze_file(V*)`; device-type table test switches to real parse output |
| product API route `/findings`, `/priority`, `/ask`, `/report` (h8–h12) | product imports these functions; the pair checks the UI text matches templates and that `source` is shown ("template"/"AI") |
| lab XMLs (h3) | `rank` and `report` smoke-tested on `lab_01_before.xml` |

---

## 6. Risks and fallbacks

| Risk | Fallback |
|---|---|
| No LLM key, or provider down at the demo | template path is the default and is what we rehearse; the pitch states "AI is optional and never changes a finding" |
| LLM text fails grounding too often | tighten the prompt to "rewrite this text for a 12-year-old, keep every number"; if still bad, disable for the demo (`DELVARA_LLM_PROVIDER=none`) |
| nmap does not recognise a fake banner (service name wrong) | adjust the banner to nmap's `nmap-service-probes` match (telnet needs IAC bytes; FTP needs `220`); never change engine rules |
| Hotspot client isolation | setup D (above), stated in the pitch |
| WSL cannot scan | Windows laptop does analysis/UI only |
| RO text too technical | the non-technical reader test at h6; rewrite with the glossary pattern "term (plain words)" |
| Template drift between RO and EN | test asserts same keys and same number of steps per code |

---

## 7. Demo slice

- Live check 3: jury names 3 findings → `GET /api/explanations/{code}?lang=ro|en` shown in the UI finding detail; also the printed report.
- Live check 6: `tests/fixtures/lab/lab_01_before.xml` and `lab_02_after.xml` imported in history; score climbs (product shows the diff).
- Innovation hooks: references (CIS/OWASP) shown as a small badge; Q&A box answers "is it safe that my printer has port 9100 open?" from the scan only.
- Pitch numbers: 15 codes × 2 languages, grounding rejection rate measured on 20 LLM samples (if a key exists), measured before/after score in our lab (bonus signal), RO text tested with a non-technical reader (bonus signal).
- Technical summary input (X9 PR description): LLM use, what is sent to the provider (no hostnames, no MACs), grounding design, lab setup.
