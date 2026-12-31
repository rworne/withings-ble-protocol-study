# Body Scan (WBS08) vs. Body Scan 2 (WBS15) — Executive Summary

A plain-language summary of what actually changed between the Withings **Body Scan (`WBS08`)** and **Body Scan 2 (`WBS15`)**. See the [technical comparison](WBS08_VS_WBS15_COMPARISON.md), [claims vs. evidence](WBS15_CLAIMS_VS_EVIDENCE.md), and the [Body Scan 2 reference](BODY_SCAN_2.md) for supporting details.

> **Scope & evidence basis:** All findings here are based **solely** on: (1) **static analysis** of the stock firmware images, (2) **data and schemas** from the Withings app SQLite databases and official CSV export, and (3) **Withings's own public documentation and marketing** (plus press repeating it). No physical teardown, schematic inspection, bench testing, or access to Withings's backend/server-side code was performed.

## The Short Answer

**Body Scan 2 is an evolution, not a replacement for Body Scan's core scale engine.**

- **Body fat & muscle mass use a newer version of the same formula family.** Both scales use the same core bioimpedance sensor and the same core frequencies (`5 / 50 / 250 kHz`), while Body Scan 2 updates the local body-composition library from **`v1.6.3.0` to `v1.6.4.1`** (`99.1%` matching constants, plus 6 active constant tweaks and minor logic updates).
- **The big upgrades are in the handle, security, and platform reliability** — not in a brand-new body-composition algorithm.

---

## Key Findings at a Glance

| Area | Body Scan (`WBS08`) | Body Scan 2 (`WBS15`) | Bottom Line |
| :--- | :--- | :--- | :--- |
| **Core body-comp sensor** | `MAX30009` | `MAX30009` (same) | Same measurement engine |
| **Local body-comp formulas** | `v1.6.3.0` | **Newer `v1.6.4.1`** (`99.1%` same constants) | Same formula family, with 6 active constant updates & minor code tweaks |
| **Extra frequencies (`1 / 500 / 800 kHz`)** | `500/800 kHz` in driver table, not in sweep | Added to sweep, **logged to debug record only** | **Not used** for body fat or muscle mass |
| **BIS (Cole-Cole / phase modeling)** | Not run locally | Not run locally | Neither uses phase for local body comp |
| **Server-side BIS evidence** | N/A | None found in app DB or CSV export | App stores the scale's own body-comp outputs |
| **Smart handle & display** | Smaller display on scale body | Larger display moved onto the handle (`WUCP`) | Major physical/UX redesign |
| **New handle sensors** | None in firmware | Optical PPG (`MAX86174`) + force gauge (`DF880X`) | Hardware-level additions for newer cardio/scan modes |
| **New active measurements** | Base ECG, PWV, EDA/Nerve, IPG | Adds active `ICG`, `between arms` path, `Daily` & `Longevity Scan` | Drives newer cardio/heart-age/vitality metrics |
| **Bluetooth security & recovery** | Standard BLE + Wi-Fi setup portal | TLS 1.3 over BLE (`WPPS`) + dedicated rescue image | Stronger security and safer updates |
| **Hardware/MCU & Wi-Fi** | 192 KB RAM stack; `43430a1` Wi-Fi | 256 KB RAM stack (STM32); **same Wi-Fi firmware** | Cannot flash WBS15 firmware onto WBS08 |

---

## What Actually Matters for Body Composition Accuracy

1. **The `500 kHz` and `800 kHz` headlines don't change local body-comp math.**
   In stock Body Scan 2 firmware (`v1831`), those frequencies are swept and stored only in raw diagnostic records (`0xAC`) that are hidden from normal uploads unless a debug flag is turned on.
2. **Real-world exports confirm it.**
   Body Scan 2's app database and CSV export only contain `5 / 6.25 / 50 / 250 kHz` impedance and phase, with zero `500/800 kHz` or BIS/Cole-Cole fields. The database's algorithm ID matches the exact formula version running locally on the scale.
3. **Body Scan 2 runs a newer version of the body-comp algorithm (`v1.6.4.1` vs. `v1.6.3.0`).** It keeps the same core formula family (`99.1%` matching constants) with 6 active constant tweaks — four in the fat-percentage routines and two for appendicular skeletal muscle mass scaling — plus minor logic additions (exact coefficient values omitted; all 6 were already present across `v1781`, `v1811`, and `v1831`). Beyond those updates, hardware consistency, electrode contact, calibration, and handle ergonomics remain the biggest remaining factors in real-world differences.

### Public Marketing Claims vs. What Was Observed
Withings publicly markets Body Scan 2 as using **Bioimpedance Spectroscopy (BIS)** across **13 frequencies up to `800 kHz`** (repeated on `withings.com`, `PR Newswire`, `Engadget`, and `Reddit`), claiming those extra frequencies power intracellular/extracellular fluid insights, active cell mass, cellular age, metabolic efficiency, and 6-zone body composition (including the abdomen).

| Public Claim | What Stock `WBS15 v1831` & Exports Actually Show |
| :--- | :--- |
| Sweeps 13 frequencies up to `800 kHz` | **True** — the sensor sweeps all 13 frequencies. |
| Uses `500` & `800 kHz` for body comp | **Not observed** — logged to debug record `0xAC` only; local body comp still uses `5 / 50 / 250 kHz` without phase. |
| BIS / Cole-Cole modeling | **Not observed** locally or in the app DB / CSV export. |
| BIS separates intracellular & extracellular water (`ICW`/`ECW`) | **Not observed** — `ICW` is computed locally from height, weight, and `z6` (~5/6.25 kHz magnitude) alone, and `ECW = TBW − ICW`. |
| Active cell mass / cellular age / metabolic efficiency | **Not observed** in stock `v1831` or the checked exports (`"See your age in your app"` refers to Vascular Age). |
| 6 separate body zones (incl. abdomen) | **Not observed as a 6th local zone** — outputs are whole-body + 5 segments (`RA`, `RL`, `LA`, `LL`, `Torso`) plus a whole-body visceral fat index. |
| 60+ biomarkers | **Direct count:** **`54`** strict health metrics (`58` incl. `BIA error` + 3 quality scores; `59` splitting HTNF probability from flag). |

*Note:* this describes stock `WBS15 v1831` and the inspected exports today — Withings could enable `500–800 kHz`, BIS modeling, or additional cloud-side metrics in a future firmware/backend update or behind remote flags.

*Addendum (December 30, 2026):* As of December 30, 2026, Withings's live **FAQ** and **BIA support articles** (`HTTP 200`) **do not mention** *cellular age*, *active cell mass*, *metabolic efficiency*, or *BIS* (though the FAQ still claims `60+ biomarkers`, `13 frequencies up to 800 kHz`, and `6` body zones including the abdomen). The original landing page (`www.withings.com/landing/body-scan-2`) is reported as **no longer available** (`HTTP 403` to automated fetch). In [`r/withings/comments/1u23vdz`](https://www.reddit.com/r/withings/comments/1u23vdz/pay_wall_on_body_scan_2_features/) (on or before **June 14, 2026**), responding to an earlier `withings.com` screenshot that advertised *"Deep metabolic & cellular analysis"*, *"Early detection of glycemic impact"*, and *"Cellular age assessment"*, Withings's official account (`u/TeamWithings`; author-supplied text) called that page out of date, renamed *"Glycemic impact"* to *"Glucose resilience"* (Withings+ only), and explicitly confirmed: ***"Cellular age was planned on CES but has not been presented since, this will not be available with BodyScan 2."*** (The rep did not reply to the immediate follow-up showing the live landing page still displayed that copy on **June 14, 2026**, and *active cell mass* / *metabolic efficiency* were not addressed.) In the visible text of the [July 28, 2026 Wayback snapshot](https://web.archive.org/web/20260728111812/https://www.withings.com/en-us/collections/bodyscan-2) of `en-us/collections/bodyscan-2` (author-supplied; collapsed FAQ/tabs not expanded), *cellular age*, *active cell mass*, *metabolic efficiency*, `13 frequencies`, and `60+ biomarkers` **likewise do not appear**, though it still mentions a *"refined BIS circuit"*, `800 Khz frequencies`, and `6` body zones. However, the archived **US press release PDF** (`press-release-US.pdf`, `Last-Modified: 2025-12-29`) **is still live (`HTTP 200`) and still lists all three cellular/metabolic terms** on page 3 (PR Newswire's launch release likewise still indexes them); Withings's **live Hong Kong storefront** ([`withings.com.hk/products/bodyscan-2`](https://www.withings.com.hk/products/bodyscan-2), `HTTP 200`) **still actively markets** **`Cellular Age (Phase Angle)*`** and **`Glucose Resillience*`** under Withings+, ***"Segmental body composition at 800kHz"*** (whereas stock `v1831` computes body composition locally using **`5 / 50 / 250 kHz` magnitude-only**, no phase angle), **`60+ Biomarkers`**, **`800kHz 13-Frequency BIS`** (*"on par with … Tanita and InBody"*, though flagship **InBody 770** / **Tanita MC-980** run up to **`1,000 kHz`** and **InBody 970** up to **`2–3 MHz`**, while mid-tier **Tanita MC-780** uses `5 / 50 / 250 kHz`), and **`6 Zone`** (*"arms, torso, and legs, including visceral fat"*) — contradicting `u/TeamWithings`'s June 2026 statement — plus other copy mismatches (`8` vs. US `12` electrodes, DEXA footnote `¹` citing original **Body Scan**, `3` of `4` biological ages named, ECG *"pending … CE"* vs. July 28 US CE date `14/04/2026`, `30s` vs. `90s`), though *active cell mass* and *metabolic efficiency* do **not** appear there either; and Withings's **January 4, 2026** CES launch video ([`TTcPmh6fcZs`](https://www.youtube.com/watch?v=TTcPmh6fcZs), ~6 months before retail sale) describes **`60+ biomarkers`** for *"heart, metabolic, and cellular health"* (linking to `www.withings.com/landing/body-scan-2`) and depicts **"Metabolic Scan"** on the scale at `0:35` (author-supplied/reported; pre-release marketing, whereas stock `v1831` UI strings only list `Daily Scan`, `Longevity Scan`, and *"Let's analyze your / Metabolism"*).

---

## What *Is* Genuinely New in Body Scan 2

- **Redesigned smart handle:** Houses the larger screen plus a dedicated co-processor link, a green-LED optical pulse sensor (`MAX86174`), and a calibrated force gauge (`DF880X`).
- **Expanded cardio/scan flows:** Adds active impedance cardiography (`ICG`), an arm-to-arm impedance path, guided **Daily Scan** / **Longevity Scan** flows, and additional cardio/waveform recordings (~15-second and 30-second bundles alongside Vascular Age and ECG readings).
- **Modernized security & update safety:** Moves to encrypted TLS 1.3 over Bluetooth (`WPPS`), removes the old Wi-Fi hotspot setup portal, and adds a separate boot selector and recovery image.

---

## Can Body Scan (`WBS08`) Match Body Scan 2?

You **cannot** flash Body Scan 2 firmware directly onto Body Scan (different processor memory maps and container layouts). However, **Body Scan's hardware is capable of supporting many Body Scan 2 features through software updates** in its own firmware:

| Body Scan 2 Feature | WBS08 Hardware Capable? | Notes |
| :--- | :---: | :--- |
| **Core body fat & muscle mass formulas (`5 / 50 / 250 kHz`)** | **Yes** | Same `MAX30009` sensor; `99.1%` matching constants |
| **All 7 core segmental BIA paths** | **Yes** | Same electrode mux paths already exist on WBS08 |
| **Nerve health (`SUDOSCAN`/EDA), PWV, base ECG & IPG** | **Yes** | Already present on WBS08 |
| **Guided scan workflows (`Daily` / `Longevity`-style UI)** | **Yes** | Software/UI logic on WBS08's existing body display |
| **Same Wi-Fi radio performance** | **Yes** | Byte-identical `43430a1` Wi-Fi firmware |
| **`1 / 500 / 800 kHz` sweep frequencies** | **Yes*** | `MAX30009` driver table already lists `500/800 kHz`; accuracy needs bench verification |
| **Arm-to-arm (`between arms`) & `left body` IPG/ECG routing** | **Maybe*** | Not listed in WBS08 firmware; depends on physical mux/PCB wiring |
| **Active `ICG` (impedance cardiography) step** | **Maybe*** | May be constrained by mux wiring and smaller RAM (`192 KB` vs. `256 KB`) |
| **Encrypted Bluetooth (`WPPS` TLS 1.3)** | **Maybe*** | Software-feasible in theory, but tight on RAM/flash headroom |
| **Green-LED optical pulse sensor (`MAX86174` PPG)** | **No** | Hardware chip absent from WBS08 |
| **Calibrated force gauge (`DF880X`)** | **No** | Hardware sensor absent from WBS08 |
| **Larger handle-mounted display & smart-handle link (`WUCP`)** | **No** | Physical redesign on Body Scan 2 |
| **Direct flashing of Body Scan 2 firmware** | **No** | Incompatible MCU memory map and bootloader/container layout |

*\*Disclaimer — possible hardware limitations:* Firmware analysis alone cannot confirm every analog or electrical boundary on WBS08. Specifically, **bench testing against known RC loads** is needed to verify signal accuracy at `500–800 kHz` (PCB parasitics, switch capacitance, and filter limits); **schematic/board inspection** is needed to confirm whether the extra mux routes (`between arms`, `left body`) exist physically; and WBS08's **smaller RAM stack (`192 KB` vs. `256 KB`)** may limit concurrent multi-sensor buffering or TLS 1.3 headroom. Proprietary cloud-side models and calibration constants are also separate from hardware capability.

---

*Standalone summary — no personal health data, account IDs, keys, or download tokens are included. Note that the body-composition comparison is based on matching constant tables rather than a line-by-line instruction trace, and that exact modality labels for unlabelled numeric waveform channels in the app database are inferred.*
