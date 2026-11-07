# Open questions

Copied from [plans/00-contract.md §14](plans/00-contract.md). The default applies until a mentor answers; record the answer and the date here when one does.

## For the mentors (ask at the first mentor rotation)

| # | Question | Default assumed | Answer |
|---|---|---|---|
| 1 | Does row order in `findings.csv` matter, and must severity be lowercase as in the example? | We reproduce the released order exactly: file (V1…V7 natural order), IP ascending (numeric), port ascending (empty port last), and on a shared port the service's own finding before OUTDATED_SERVICE. Severity **lowercase**. | |
| 2 | If a service has an outdated version but no catalog finding of its own (Apache 2.2 with no admin title, OpenSSH 7.2 with only SSH_OPEN), do we still report OUTDATED_SERVICE? | **Yes**: the rule's condition is only "version on the outdated list". (SSH_OPEN + OUTDATED on OpenSSH 7.2 → 20 points.) | |
| 3 | Is the admin-title word match case-insensitive, and is any http service tunnelled over SSL (or named `https`/`ssl/http`) always excluded? | Case-insensitive substring match on the `http-title` output; `tunnel="ssl"` or service name `https` → never HTTP_ADMIN_CLEARTEXT. | |
| 4 | Does UNKNOWN_DEVICE count a host whose only open ports are UDP? | **Yes**, any `open` port of either protocol. (`open\|filtered` does not count.) | |
| 5 | (found while planning) nmap often reports Samba as version `3.X - 4.X`. Is that "Samba 3.x"? | **No**: only a definite parsed major version ≤ 3 is outdated. | |
| 6 | (found while planning) SMB service on a port other than 445/139: which port goes in the row? | 445 if open, else 139 if open, else the lowest open SMB port. | |

## For the team (undecided; both answers fit the design)

- **LLM provider and key.** Interface is `openai_compatible` chat-completions over httpx, configured only by `DELVARA_LLM_*` env vars; `gpt-4o-mini` is the candidate; no key → templates. Decide by hour 10 (Sat 22:00) so the pair can test grounding with a real model before hour 16.
- **Innovation feature (10%).** Pick one by hour 8 (Sat 20:00); all fit the current architecture:

| Candidate | What the jury sees | Builds on | Effort |
|---|---|---|---|
| A. Family traffic-light + "one fix at a time" | Home page shows red/amber/green, one card "Do this now", "Done, rescan" loop that shows the score climb | `Priority`, history | ~3 h product (mostly UI); lowest risk, strongest tie to live check 2 |
| B. Before/after report for an insurer / IT supplier | Printable one-page HTML: score before vs after, fixed findings, remaining risks, signed by scan hash | `render_report` + `ScanDiff` | ~2 h explain; FR-14 already does most |
| C. Router-specific fix guide from the detected vendor | Steps swap in vendor-specific wording (TP-Link, ASUS, Huawei, Digi) from `Device.vendor` | templates + device_type | ~3 h explain; needs careful RO text; medium risk |
| D. Change-alert timeline | Timeline of scans with events "new device", "port opened", "finding resolved" | `ScanDiff.alerts` | ~2.5 h product; overlaps FR-13 so partly free |
