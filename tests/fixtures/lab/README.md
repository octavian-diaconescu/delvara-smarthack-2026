# Lab scans (team hotspot)

Real scans of our own hotspot lab, used for live check 6 (before/after) and for the
"measured in our own lab" bonus. How the lab is built: [`lab/README.md`](../../../lab/README.md).

Fill this in during the lab (plan 02 §3, L1–L5). Never commit full MAC addresses or real
passwords here.

| Item | Value |
|---|---|
| Setup | A: phone hotspot + 2 Macs + Docker Desktop |
| Date / time of the scans | _to fill_ |
| Phone model (hotspot) | _to fill_ |
| Hotspot subnet handed out | _to fill_ (detected, never hard-coded) |
| Scanner | Mac, nmap version _to fill_ |
| Targets seen | _to fill_ (scanner Mac, target Mac, phone) |
| WSL test (L2) | not applicable: both laptops are Macs |

## Files

| File | What it is | Findings | Score |
|---|---|---|---|
| `lab_01_before.xml` | all lab services up | _to fill_ | _to fill_ |
| `lab_02_after.xml` | after the fixes below | _to fill_ | _to fill_ |

## What was fixed between before and after

- Stopped `lab-redis` (DB_EXPOSED on 6379)
- Stopped `lab-mqtt` (MQTT_EXPOSED on 1883)
- Stopped `lab-fake-telnet` (TELNET_OPEN on 2323)

## Notes

_Anything that went differently from the plan (a service nmap did not recognise, a
different phone, firewall prompts) goes here._
