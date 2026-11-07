# 03 — Product track (junior)

**Agents:** orchestrator Opus (API wiring, history/diff, dashboard design, accessibility); subagent P1 (Sonnet) for the SQLite store and diff tests; subagent P2 (Sonnet) for UI components against the mocks. **Human:** the junior reviews and merges, runs the hands-on test with a stranger at h12 and h18.

**Goal:** a stranger opens the UI, sees the score, finds "the most dangerous device and what to do first" without help, can open any finding's explanation and fix in RO or EN, sees history with before/after, can delete history with one click, and gets a clear error for a broken file.

**Covers:** FR-10, FR-11, FR-13, FR-14 (route + button), FR-02 (UI side of guardrail); NFR-02 (delete history, local storage), NFR-03 (escape banners in UI), NFR-08, NFR-09 (UI chrome RO/EN). Live checks **2** (hands-on), **3** (shown in UI), **4** (UI refusal), **5** (error view), **6** (before/after view).

**Owns:** `backend/delvara/api/`, `backend/delvara/history/`, `backend/tests/unit/api/`, `backend/tests/unit/history/`, `frontend/` (after scaffold), `docs/product.md`.

**Consumes:** `models`, `catalog`, mocks; `analyze_file` (engine, from h5); `explain`, `rank`, `render_report`, `answer`, `get_provider` (explain, from h4–h14); `check_scope`, `detect_network` (engine, from h8). Until each lands, the API returns mocks/stubs behind the same routes (see §4). **Provides:** `HistoryStore`, `diff`, the REST API of contract §7, the UI.

---

## 1. Tasks (one PR each)

| # | Branch | What | Agent | Acceptance / tests | Target |
|---|---|---|---|---|---|
| P1 | `product/api-skeleton` | FastAPI app factory, settings from env (`DELVARA_DATA_DIR`, `DELVARA_INBOX_DIR`, `DELVARA_MAX_UPLOAD_BYTES`), error envelope (contract §7), `/api/health`, `/api/config`, and **all §7 routes returning mock data** (`POST /api/scans` picks the mock whose name matches the uploaded file name, else V1); CORS off (same origin via Vite proxy); request size limit → 413 | orchestrator | `TestClient` tests for every route's shape; OpenAPI at `/docs` lists all routes | Sat 16:00 (h4) |
| P2 | `product/history` | `history/store.py`: SQLite (`sqlite3` stdlib, WAL, one table `scans(id, file, label, imported_at, ok, score, result_json)`), `add/list/get/previous/delete_all`; `history/diff.py::diff(prev, curr)`: new/removed devices (by IP), opened/closed ports (by ip+protocol+port, open only), new/resolved findings (identity `(ip, port, code)`), score prev/curr, `alerts` for each new device and newly opened port with RO+EN messages (FR-13) | P1 | tests on the real validation files: V6a→V6b gives 3 resolved, 0 new, score 60→100, closed ports .1 tcp/80, .1 udp/1900, .30 tcp/23, opened .1 tcp/443, no device changes (**identity is IP**: the MACs differ between V6a and V6b); V1→V2 gives new devices .40 .41 .50 and removed .20 .35, with alerts; `delete_all` leaves an empty table and removes nothing outside `DELVARA_DATA_DIR`; db path inside `DELVARA_DATA_DIR` only | Sat 18:00 (h6) |
| P3 | `product/api-real` | Wire `POST /api/scans` and inbox import to `analyze_file` (bytes written to a temp file in the data dir, name sanitised, **temp file deleted after analysis** so no full MAC is kept; the stored record holds masked MACs only, NFR-02); `/diff`, `/history` to P2; `/findings`, `/priority`, `/report`, `/ask`, `/explanations` to the explain functions **through a thin adapter that falls back to template stubs if the function raises `NotImplementedError`**; `/scope/check` to engine guard (stub-tolerant the same way); `/inbox` lists `*.xml` in `DELVARA_INBOX_DIR` with `os.path.basename` validation; inline `uvicorn` `main()` | orchestrator | upload of V7 returns 201 with `ok=false` and a bilingual error; upload of a 60 MB file → 413; path traversal `../x.xml` → 404; all previous shape tests still pass | Sat 19:30 (h7.5) |
| P4 | `product/ui-shell` | Vite app: router (Dashboard, Scans, Scan detail, History/Compare, Settings), layout with skip-link, header language toggle RO/EN (default `en`, persisted in `localStorage`), API client typed from contract §7 (`frontend/src/api/types.ts` hand-copied from `models.py`), `VITE_USE_MOCKS=1` mode that serves `tests/fixtures/mocks/*.json` (Vite alias) so the UI runs with no API; base font 16 px, focus rings, design tokens with AA-checked colours (text ≥ 4.5:1) | P2 | `npm run lint` (jsx-a11y) + build green; keyboard-only walk through all pages (documented checklist in PR) | Sat 20:00 (h8) |
| P5 | `product/ui-dashboard` | **Dashboard = live check 2.** Top: score (number + word "Good/Needs attention/At risk" + icon, never colour alone; **Assumption:** bands ≥ 80 green, 50–79 amber, < 50 red). Card 1 "Most dangerous device": IP, type icon + label, vendor/hostname, risk points, why (one sentence from the finding title). Card 2 "Do this first": step 1 of the `Priority.first_fix` explanation, button "See all steps". Then devices table (IP, masked MAC, vendor, hostname, type, open ports count, findings count, severity icons) sorted by risk. Upload/import controls at the top of the Scans page, not the dashboard. | orchestrator (design) + P2 | with V3 mock a stranger finds the answer; e2e-ish test with Playwright (**Assumption:** `@playwright/test` added via `contract/deps`), or if time is short a Vitest render test asserting the two cards exist and show the ranked device | Sat 22:00 (h10) |
| P6 | `product/ui-findings` | Findings list grouped by device, severity icon + label + points; finding detail drawer: title, summary, numbered steps, evidence as **plain text** (`{evidence}` in JSX; no `dangerouslySetInnerHTML` anywhere, lint rule `react/no-danger` on), source badge "template"/"AI", references badges; Q&A box (FR-12) with "The scan cannot answer this" state; "Download report" button → `/report?lang=` in a new tab | P2 | test: banner fixture `<img src=x onerror=alert(1)>` renders as text; RO/EN toggle switches explanation text without reload | Sun 00:00 (h12) |
| P7 | `product/ui-history` | History page: list of scans with score sparkline/trend (text alternative: "60 → 100"), compare view (default: latest vs previous; pickers for any two): resolved findings, new findings, new/removed devices, opened/closed ports, alerts banner (FR-13); "Delete my history" button with confirm dialog → `DELETE /api/history` (NFR-02; also deletes `DELVARA_INBOX_DIR/*.xml`, and the dialog says so) | P2 | with lab before/after imported: 3 resolved, score up; delete empties the list and the dashboard shows the empty state | Sun 01:30 (h13.5) |
| P8 | `product/ui-errors-scope` | Error view for `ok=false` scans (what went wrong, file name, "the other files were still analysed"); guardrail panel on Settings: input target → `/api/scope/check` → refusal reason RO/EN with icon; empty states everywhere; `docs/product.md` | P2 | V7 upload shows the error view and the app stays usable; `8.8.8.8` shows the refusal | Sun 02:30 (h14.5) |
| P9 | `product/a11y-polish` | Axe pass (`@axe-core/playwright` or manual), contrast check on every token, tab order, `aria-live` for upload progress and alerts, 200 % zoom check, labels on icons; stranger test round 2 | orchestrator | 0 axe violations of severity serious/critical; stranger test logged | Sun 03:30 (h15.5) |
| P10 | `product/demo-data` | Seed script `scripts/seed_demo.sh`: imports V1–V6 and lab before/after into history so the demo starts with content; screenshot for the submission | P1 | fresh `docker compose down -v && up` + seed gives the demo state in < 1 min | Sun 05:00 (h17) |

---

## 2. Milestones

| Clock | Milestone |
|---|---|
| Sat 16:00 (h4) | API serves mocks on every route; UI can start |
| Sat 18:00 | history + diff with V6a→V6b = 3 resolved |
| Sat 20:00 | UI shell, RO/EN toggle, mocks mode |
| Sat 22:00 | dashboard answers "most dangerous / do first" |
| Sun 00:00 (h12) | findings + explanations in UI; first stranger test (a mentor or another team) |
| Sun 02:30 | history compare, delete, error view, guardrail panel |
| Sun 04:00 (h16) | mentor check: validation results visible in UI, before/after shown |
| Sun 05:00 | demo seed + screenshot ready |
| Sun 07:30 | freeze |

---

## 3. Integration points (mocks → real)

| When | Swap | How tested |
|---|---|---|
| h5 engine E2 merged | `POST /api/scans` uses `analyze_file` (P3). Upload all V1–V7 through the UI and compare with `expected_findings.csv` by eye + the API test that uploads V3 and asserts 6 findings | API test |
| h4–h8 explain X1–X4 merged | `/explanations`, `/findings`, `/priority` return real templates and ranking; the fallback adapter stops triggering (log a warning if it still does) | API test asserts `source == "template"` and non-empty RO text |
| h8 engine E5 merged | `/scope/check` real | test `8.8.8.8` refused |
| h10 engine E6 merged | mocks regenerated: rerun `VITE_USE_MOCKS=1` smoke; inbox import of `data/inbox/scan_*.xml` from a live scan | manual on the Mac |
| h13 explain X7, h14 X8 | Q&A and report real | UI smoke |
| h3–h5 lab XMLs | history compare shows the before/after pair | P7 test |

Never block: if a dependency is late, keep the adapter fallback and continue with the next UI task.

---

## 4. UI structure (for the hands-on jury task)

```
/                 Dashboard: score + 2 cards + devices table (latest scan)
/scans            Upload (drag/drop or file) · Import from inbox · list of scans
/scans/:id        Devices · Findings (grouped) · Finding drawer · Q&A · Report button
/history          Trend · Compare A vs B · Alerts · Delete my history
/settings         Language · Guardrail check · About (version, LLM on/off)
```

Jury path (must take < 60 s with no help): open `/` → read "Most dangerous device: 192.168.1.30 (Windows PC) — remote desktop is reachable" → read "Do this first: 1. Turn off Remote Desktop in Windows settings…" → click "See all steps". Every label in RO and EN; **default language EN** (team decision), toggle visible top-right, choice persisted in `localStorage`.

Accessibility checklist (NFR-08, WCAG 2.1 AA), verified in P9: ≥ 16 px body text; severity = icon + word + colour; all controls reachable by Tab, visible focus; dialogs trap focus and close on Esc; WCAG AA contrast ≥ 4.5:1 text, ≥ 3:1 UI; tables have headers; no information in colour-only charts (trend shows numbers).

---

## 5. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Engine or explain late | API keeps serving mocks/template stubs; UI work is unaffected; demo could even run on mocks (say so, never present mocks as real results) |
| Playwright too heavy for the time | Vitest render tests + manual checklist in the PR |
| Stranger cannot find the answer at h12 | redesign the two cards only (bigger, plainer wording); re-test at h18 |
| Docker file-watch slow on WSL | polling vars in `.env`; or develop the frontend on the Mac |
| Large upload freezes the UI | 413 from the API; client-side size check before upload |
| Delete history accidentally during demo | confirm dialog; `scripts/seed_demo.sh` restores in 1 min |
| Banner XSS | React text rendering only; lint rule; test fixture |

---

## 6. Demo slice

- Live check 2: dashboard with the Test Set file the jury chose, or the seeded V3 scan.
- Live check 3: finding drawer, RO/EN toggle, three findings the jury names.
- Live check 4: Settings → guardrail check `8.8.8.8` and the venue subnet → refusal (CLI refusal is the engine's part).
- Live check 5: upload `V7_broken.xml` → error view, app keeps working.
- Live check 6: History → compare `lab_01_before` vs `lab_02_after` → resolved findings, score up.
- Security yes/no "masked MACs": devices table shows `AA:BB:CC:XX:XX:XX`; the scan detail JSON (`GET /api/scans/{id}`) contains no full MAC.
- Submission screenshot: dashboard of the Test Set run (P10).
