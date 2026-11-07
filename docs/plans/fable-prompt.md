# Prompt for Fable: write the Delvara implementation plans

You are the planning lead for team Delvara at SmartHack 2026 (R Systems track, "Secure Networks, Simply Explained"). Your job is to write **four implementation plans** that Claude Code agents will execute in parallel, each opening pull requests that the human team reviews. Do not write application code. Write plans.

## Source of truth

- `docs/brief.pdf` is the participant brief. It is the **only** authority on requirements, the finding catalog, detection rules, the score formula, the CSV formats, the live checks and the jury criteria. Read all of it before planning. Never invent a rule, code, severity or point value that is not in it. Where it is ambiguous, say so and list the question (see "Open questions").
- `tests/fixtures/validation/` holds the public Validation Set: `V1`–`V7` nmap XML files plus `expected_findings.csv` (24 rows) and `expected_scores.csv`. Read every XML file; they show exactly which nmap fields exist (e.g. `service@name`, `service@tunnel`, `service@product/version`, the `http-title` script, `address@vendor`, `hostnames`, `state`).

## Timeline (local time, UTC+2)

Kickoff was **Sat 12:00**, so hour N = 12:00 + N h. Key moments: hour 3 (15:00) lab ready; hour 16 (Sun 04:00) mentor check, Validation Set must pass; hour 20 (Sun 08:00) secret Test Set released; hour 21 (09:00) results uploaded, no code changes after; hour 22 (10:00) Git tag `final`. Plan backwards from these. Assume planning finishes around hour 1.5.

## Team and how work is done

- Three people: one senior, a junior+senior pair, one junior. Laptops: two macOS, one Windows with WSL2.
- **Claude Code writes all code and opens PRs; humans review and merge.** Each track has one orchestrator agent (strong model) that may spin up **at most two** subagents, and subagents must be a **lower tier** model than the orchestrator (e.g. Opus orchestrator, Sonnet subagents for well-specified grunt work). Say explicitly in each task which agent does it.
- Git rules: never push to `main`; every change lands via a PR into `main`. One branch per feature, named `<track>/<feature>` (e.g. `engine/rules`, `product/history-diff`). **No git worktrees**: the split must guarantee two agents never edit the same files at once. Give each track an explicit list of directories/files it owns.
- Tracks must be **independent**: no track may block on another being finished. Achieve this with the shared contract plus fixtures and mocks.

## Locked decisions

- **Backend/core:** Python 3.12, FastAPI, `defusedxml` for parsing, SQLite for local history, pytest. nmap invoked as a subprocess for live scans (with `--script http-title`, matching the standard files; UDP 53,123,161,1900,5353 plus top 1000 TCP; rate limit ≤ 100 pps). Choose and justify the packaging tool, keeping **one-command setup** (NFR-10).
- **Frontend:** React (TypeScript, Vite).
- **LLM:** provider not decided and no key yet (gpt-4o-mini is a candidate). Design a provider-agnostic interface configured only by environment variables, with built-in template text as the default path. Everything must work with no key.
- **Findings, severities and scores are produced by deterministic code only, never by an LLM** (brief: "Using an LLM", NFR-05, NFR-06).
- **CI (GitHub Actions) on every PR:** the validation harness (exact match with `expected_findings.csv` and `expected_scores.csv`, no extra rows), unit tests, gitleaks, frontend build/lint.
- Primary live-scan laptop is a Mac. WSL2 may scan only if mirrored networking (`networkingMode=mirrored`) works with SYN scans and ARP discovery; the lab plan must include a quick test for this.

## The four plans to write

Write each to its own file:

### `docs/plans/00-contract.md`: shared contract (hour 0–1.5, one PR, merged before tracks start)
- Repository layout with per-track ownership (suggested: `backend/delvara/{models,engine,scanner,explain,ai,history,api}/`, `frontend/`, `lab/`, `tests/`, `docs/`).
- Data models: Device (IP, masked MAC, vendor, hostname, device-type guess), Port/Service, Finding (file, ip, port, code, severity, evidence), AnalysisResult (per file: devices, findings, score, or an error), ScanDiff.
- The catalog as code: the 15 codes with severity and points exactly as in the brief.
- Function signatures each track implements and calls (e.g. `analyze_file(path) -> AnalysisResult`, `explain(finding, device, lang) -> Explanation`, `diff(prev, curr) -> ScanDiff`), plus the REST API spec the UI consumes.
- Mock AnalysisResult JSON for every validation file (derived from the expected answers) so the UI and explanation tracks can work before the engine exists.
- CI skeleton and the validation harness (initially expected to fail), so the engine track has a red test to turn green.

### `docs/plans/01-engine.md`: Engine track (senior)
Safe XML loading (no external entities, size cap, banners as untrusted text), host/port mapping, all 15 rules, score, folder command that writes `findings.csv` and `scores.csv` (ERROR row for unreadable files, continue with the rest), FR-01 network auto-detection (macOS + Linux/WSL), FR-02 guardrail (allowlist defaulting to the connected subnet, refuse public ranges, require `--confirm`), live nmap wrapper with privilege only for the scan step (NFR-04), MAC masking at the source, determinism. Gate: validation harness green by about hour 5. Also owns the hour-20 Test Set run procedure and the live re-run check.

### `docs/plans/02-explain-ai.md`: Explain & AI track (junior + senior pair), plus the hotspot lab
RO and EN explanation (≤ 2 sentences, about a 12-year-old reading level, no unexplained jargon) and 1–5 ordered fix steps for every code, as reviewed template text; device-type guess (FR-03) from vendor, hostname and ports; "most dangerous device / what to fix first" ranking; optional mapping to CIS Controls and OWASP IoT Top 10 (bonus); LLM layer with a grounding check (every port, IP, code or number in AI text must exist in the scan, otherwise fall back to template) and the Q&A assistant that says when the scan cannot answer (FR-12); one-page HTML report (FR-14). **Lab** (human work, hours 1–3 and the before/after later): hotspot `RSH-<team>`, ≥ 3 targets, ≥ 5 catalog finding types using the brief's setups (Docker, fake banners only, never real credentials), scans saved as nmap XML in `tests/fixtures/lab/`, a before/after pair with ≥ 2 fixes, and the WSL mirrored-networking test.

### `docs/plans/03-product.md`: Product track (junior)
FastAPI app wiring engine, explanations and history behind the contract API; SQLite history storing every scan, with diff of new/removed devices, opened/closed ports, resolved findings and score trend (FR-10) and new-device/new-port alerts (FR-13); one-click "delete my history" (NFR-02); React UI showing score, devices, findings, fixes and history with a before/after view; RO/EN toggle; accessibility (≥ 16 px text, icon + label never colour alone, keyboard navigation, WCAG AA contrast, NFR-08); banners escaped; a clear error view for broken files. Design for the jury's hands-on task: a stranger must find "the most dangerous device and what to do first" without help. Build against the contract mocks until the engine merges.

## What every plan must contain

1. Goal and the FR/NFR IDs and live checks (1–7) it covers. Together the plans must cover every Must (FR-01–FR-11, FR-15), the Shoulds (FR-12, FR-13), FR-14, and all NFRs. Include a coverage table in `00-contract.md`.
2. Owned files/directories, and the contract interfaces consumed and provided.
3. Ordered tasks, each sized to **one PR**: branch name, what it does, which agent (orchestrator or subagent), acceptance criteria, tests, and target hour.
4. Milestones with clock times, matching the brief's schedule (lab by hour 3, harness green by about hour 5, everything for the hour-16 mentor check, freeze before hour 20).
5. Integration points: when the track swaps mocks for real modules, and how that is tested.
6. Risks and fallbacks (e.g. LLM unavailable, hotspot client isolation leading to setup D, WSL scanning failing).
7. Its slice of the pitch/demo needs (what must be demoable for the 7 live checks). The pitch itself is planned separately later.

## Traps the engine plan must name explicitly (from the validation set)

HTTPS admin on 443 or 8443 is not a finding (check `tunnel="ssl"` / service name). Ports 8008/8009, 631, and other non-catalog services are not findings. Filtered ports are not open. Decide by nmap's service name, not the port number (telnet on 2323, redis on 6380, http on 8081). SMB is one finding per device (445 if open, else 139). vsftpd 2.3.4 gives FTP_CLEARTEXT **and** OUTDATED_SERVICE on the same port. UNKNOWN_DEVICE requires no vendor and no hostname and at least one open port, with an empty port column. V6a to V6b history shows 3 resolved findings. V7 is truncated and must produce `ERROR` without stopping the run. The secret Test Set will add new traps under the same rules, so implement the rules exactly as written, not by matching the validation answers.

## Open questions (keep these visible in `00-contract.md`, do not block on them)

**For the mentors:**
1. Does row order in `findings.csv` matter, and must severity be lowercase as in the example?
2. If a service has an outdated version but no catalog finding of its own (e.g. Apache 2.2 serving a page with no admin title, or OpenSSH 7.2 with only SSH_OPEN info), do we still report OUTDATED_SERVICE?
3. Is the admin-title word match case-insensitive, and is any http service tunnelled over SSL (or named https) always excluded?
4. Does UNKNOWN_DEVICE count a host whose only open ports are UDP?

For each, state the default the plan assumes until answered.

**For the team (undecided, design so either answer fits):**
- LLM provider and key (candidate: gpt-4o-mini).
- The innovation feature (10% of the score). List 3–4 candidates that fit the architecture, with effort estimates, for example: a family traffic-light health check with one fix at a time, a before/after report for an insurer or IT supplier, router-specific fix guides from the detected vendor, or a change-alert timeline. Do not commit to one.

## Style

Be concrete and brief. Prefer tables and checklists to prose. Each plan should be readable in under 10 minutes by a reviewer and executable by an agent without further questions. Where you make an assumption, mark it **Assumption:**.
