# Hotspot lab (setup A: phone hotspot, 2 Macs, Docker Desktop)

The lab is a small network we own, with deliberately weak services, so we can show real
scans and a measured before/after. Plan: `docs/plans/02-explain-ai.md` §3.

**Golden rule:** fake banners only, never a real shell, real data or a real password behind a
lab service. Scan **only** the team hotspot `RSH-<team-number>`. Scanning anything else
disqualifies the team (brief p. 15).

## Roles

| Machine | Job |
|---|---|
| Phone | Hotspot `RSH-<team-number>`, WPA2/3, strong password, mobile data limit set |
| Target Mac | Docker Desktop runs the lab services below |
| Scanner Mac | Runs nmap / `delvara scan`; joins **only** the hotspot (venue Wi-Fi and Ethernet off) |

Both laptops are Macs, so the WSL test (plan step L2) does not apply.

## Services (`lab/docker-compose.lab.yml`, profile `lab`)

| Container | Port | nmap service | Finding(s) |
|---|---|---|---|
| `lab-redis` (`redis:7`, empty, no persistence) | 6379 | redis | DB_EXPOSED |
| `lab-mqtt` (`eclipse-mosquitto:1.6`) | 1883 | mqtt | MQTT_EXPOSED |
| `lab-admin-page` (`nginx:alpine`, page titled "Admin Login") | 8080 | http | HTTP_ADMIN_CLEARTEXT |
| `lab-fake-telnet` (fake BusyBox telnetd, no shell) | 2323 | telnet | TELNET_OPEN |
| `lab-fakebanner` (fake vsFTPd 2.3.4) | 2121 | ftp | FTP_CLEARTEXT + OUTDATED_SERVICE |
| `lab-fakebanner` (fake VNC greeting) | 5900 | vnc | VNC_EXPOSED |

That is 6 catalog types (7 findings) on the target Mac. The fake listeners
(`lab/fakebanner/fakebanner.py`) send only the greeting, then close every connection after
5 seconds. They run as user `nobody`.

## Run book

1. **L1 (13:00):** phone hotspot on. Both Macs join it; venue Wi-Fi and Ethernet off on
   the scanner Mac. `ping` both ways. Write down the subnet the phone hands out (iPhone
   usually `172.20.10.0/28`). Never hard-code it; `delvara net` must detect it.
2. **L3 (13:15), target Mac:**
   ```bash
   docker compose --profile lab up -d
   docker compose --profile lab ps
   ```
   The first time Docker Desktop opens these ports macOS may ask to allow incoming
   connections: click **Allow**, otherwise the scanner Mac sees nothing (System Settings →
   Network → Firewall).
3. **L4 (13:40), scanner Mac**, check the services are named correctly, then save ≥ 3 scans:
   ```bash
   sudo nmap -sS -sU -sV --script http-title \
     -p T:1-1024,1883,2121,2323,3306,3389,5900,6379,6380,8080,8081,8443,9100,U:53,123,161,1900,5353 \
     --max-rate 100 -oX tests/fixtures/lab/lab_01_before.xml <hotspot subnet>
   ```
   Switch to `delvara scan --confirm` once it exists. Done when there are ≥ 3 targets
   (scanner Mac, target Mac, phone) and the services show as `redis`, `mqtt`, `http`,
   `telnet`, `ftp`, `vnc`.
4. **L5 (14:30), fix and rescan.** On the target Mac:
   ```bash
   docker compose --profile lab stop lab-redis lab-mqtt lab-fake-telnet
   ```
   Then rescan from the scanner Mac with `-oX tests/fixtures/lab/lab_02_after.xml`.
   The after-file must have ≥ 2 fewer findings (expected: 3 fewer, DB, MQTT and TELNET).
5. Fill in `tests/fixtures/lab/README.md` (subnet, phone model, what was fixed) and commit
   both XML files.
6. **L6 (15:00):** `docker compose --profile lab down`. Repeat on Sunday morning for the
   live check 6 rehearsal.

Optional SSH_OPEN: enable macOS Remote Login on the target Mac (real OpenSSH, strong
password) for the scan, and turn it off afterwards.

## If nmap names a service wrong

Adjust the fake banner to match nmap's `nmap-service-probes` (telnet needs the IAC bytes,
FTP needs `220`). Never change the engine rules to fit the lab.

## Not included

Setup D (scanner container on a Docker-only network) is the plan's fallback for hotspots
that isolate clients. We chose setup A, so it is not in the compose file. If the two Macs
cannot ping each other on any phone, add it and say so in the pitch.
