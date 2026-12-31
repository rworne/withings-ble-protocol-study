# Body Scan (WBS08) vs. Body Scan 2 (WBS15) — Executive Summary

A plain-language summary of what actually changed between the Withings **Body Scan (`WBS08`)** and **Body Scan 2 (`WBS15`)**. See the [technical comparison](WBS08_VS_WBS15_COMPARISON.md), [claims vs. evidence](WBS15_CLAIMS_VS_EVIDENCE.md), and the [Body Scan 2 reference](BODY_SCAN_2.md) for supporting details.

> **Scope & evidence basis:** All findings here are based **solely** on: (1) **static analysis** of the stock firmware images, (2) **data and schemas** from the Withings app SQLite databases and official CSV export, and (3) **Withings's own public documentation and marketing** (plus press repeating it). No physical teardown, schematic inspection, bench testing, or access to Withings's backend/server-side code was performed.

## The Short Answer

**Body Scan 2 is an evolution, not a replacement for Body Scan's core scale engine.**

- **Body fat & muscle mass build on the same core formula family — with real preprocessing changes.** Both scales use the same core bioimpedance sensor and share the same `5 / 50 / 250 kHz` ordinary fat-regression backbone (`v1.6.3.0` → `v1.6.4.1`, `99.1%` matching constants), while Body Scan 2 **adds a main-path four-parameter Cole-form spectral fitter** (`1–250 kHz` magnitudes, `1–40 kHz` phase; raw inputs as fallback on error), boundary clamping, an updated athlete helper, and 6 active constant updates. **`500 / 800 kHz` remain omitted** from body composition.
- **The big upgrades are in the handle, security, and platform reliability** — not in a brand-new body-composition algorithm.

---

## Key Findings at a Glance

| Area | Body Scan (`WBS08`) | Body Scan 2 (`WBS15`) | Bottom Line |
| :--- | :--- | :--- | :--- |
| **Core body-comp sensor** | `MAX30009` | `MAX30009` (same) | Same measurement engine |
| **Local body-comp formulas** | `v1.6.3.0` | **Newer `v1.6.4.1`** (`99.1%` same constants) | Shared `5 / 50 / 250 kHz` regression backbone **+ main-path Cole-form preprocessing**, 6 constant updates & clamping changes |
| **Extra frequencies (`1 / 500 / 800 kHz`)** | `500/800 kHz` in driver table, not in sweep | `500/800 kHz` **omitted from body-comp adapter** (raw `0xAC` only); `1–250 kHz` enter **main-path** fitter | **`500/800 kHz` unused** for body comp |
| **BIS (Cole-Cole / phase modeling)** | Not run locally | **Main preprocessing path:** 4-param Cole-form fitter (`1–250 kHz` mag, `1–40 kHz` phase; raw fallback on error) | **Partially supported** (path verified; `500/800 kHz` omitted) |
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
3. **Body Scan 2 updates both the preprocessing stage and the local library (`v1.6.4.1` vs. `v1.6.3.0`).** On its **main path**, it runs a four-parameter Cole-form spectral fitter across `1–250 kHz` magnitudes and `1–40 kHz` phase (raw inputs as fallback on error; `500 / 800 kHz` omitted) before feeding the shared `5 / 50 / 250 kHz` fat-regression backbone (`99.1%` matching constants), alongside sex-dependent upper clamping, an updated athlete helper, and 6 active constant updates — four in the fat-percentage routines and two for appendicular skeletal muscle mass scaling (exact coefficient values omitted; all 6 were already present across `v1781`, `v1811`, and `v1831`). Beyond those algorithm changes, hardware consistency, electrode contact, calibration, and handle ergonomics remain major factors in real-world differences.

### Public Marketing Claims vs. What Was Observed
Withings publicly markets Body Scan 2 as using **Bioimpedance Spectroscopy (BIS)** across **13 frequencies up to `800 kHz`** (repeated on `withings.com`, `PR Newswire`, `Engadget`, and `Reddit`), claiming those extra frequencies power intracellular/extracellular fluid insights, active cell mass, cellular age, metabolic efficiency, and 6-zone body composition (including the abdomen).

| Public Claim | What Stock `WBS15 v1831` & Exports Actually Show |
| :--- | :--- |
| Sweeps 13 frequencies up to `800 kHz` | **True** — the sensor sweeps all 13 frequencies. |
| Uses `500` & `800 kHz` for body comp | **Not observed** — omitted by the body-comp adapter (debug record `0xAC` only); final fat regression reads `5 / 50 / 250 kHz`. |
| BIS / Cole-Cole modeling | **Partially supported — main preprocessing path** (`1–250 kHz` mag, `1–40 kHz` phase, **no `500/800 kHz`**) conditioning working inputs for the shared `5 / 50 / 250 kHz` regression (path verified on synthetic inputs; raw fallback on gate/fit failure). |
| BIS separates intracellular & extracellular water (`ICW`/`ECW`) | **Not observed** — `ICW` is computed locally from height, weight, and `z6` (~5/6.25 kHz magnitude) alone, and `ECW = TBW − ICW`. |
| Active cell mass / cellular age / metabolic efficiency | **Not observed** in stock `v1831` or the checked exports (`"See your age in your app"` refers to Vascular Age). |
| 6 separate body zones (incl. abdomen) | **Not observed as a 6th local zone** — outputs are whole-body + 5 segments (`RA`, `RL`, `LA`, `LL`, `Torso`) plus a whole-body visceral fat index. |
| 60+ biomarkers | **Direct count:** **`54`** strict health metrics (`58` incl. `BIA error` + 3 quality scores; `59` splitting HTNF probability from flag). |

*Note:* this describes stock `WBS15 v1831` and the inspected exports today. On-device `1–250 kHz` / `1–40 kHz`-phase Cole-form fitting **already runs on the main path**; what remains absent today — and could still be added in a future firmware/backend update or behind remote flags — is `500–800 kHz` usage, standalone server-side BIS fluid modeling, or additional cloud-computed biomarkers.

*Addendum (December 30, 2026):* The launch-era **cellular/metabolism claims** (*cellular age*, *active cell mass*, *metabolic efficiency*) ultimately boil down to **pre-release features dropped without explanation** — though they remained on Withings's landing page right up until the scale went on sale (documented in the June 2026 [`r/withings` thread](https://www.reddit.com/r/withings/comments/1u23vdz/pay_wall_on_body_scan_2_features/) and screenshots, where `u/TeamWithings` confirmed *cellular age* *"will not be available with BodyScan 2"*). They are absent from the live US FAQ, BIA support article, and July 28, 2026 `collections/bodyscan-2` snapshot; the live Hong Kong storefront (`withings.com.hk`, an authorized partner doing business as *Withings (Hong Kong & Macao)*) still displays outdated launch copy including *Cellular Age (Phase Angle)* and *Segmental body composition at 800kHz* — sloppy oversight on Withings's part. **This does *not* negate the separate, still-active claims of `BIS` and `500–800 kHz` (`13`-frequency) scans**, which remain evaluated separately above. See the full source-by-source timeline (incl. Dec 29, 2025 US press release PDF, Jan 4, 2026 CES video, and Tanita/InBody `1,000 kHz` comparisons) in [WBS15_CLAIMS_VS_EVIDENCE.md](WBS15_CLAIMS_VS_EVIDENCE.md#addendum-december-30-2026-status-of-launch-era-cellular--metabolic-claims).

---

## What *Is* Genuinely New in Body Scan 2

- **Redesigned smart handle:** Houses the larger screen plus a dedicated co-processor link, a green-LED optical pulse sensor (`MAX86174`), and a calibrated force gauge (`DF880X`).
- **Main-path spectral preprocessing (`1–250 kHz`):** Adds an on-device four-parameter Cole-form curve fitter (`1–250 kHz` magnitudes, `1–40 kHz` phase; raw inputs as fallback on error) ahead of the shared `5 / 50 / 250 kHz` fat-regression backbone — a substantive preprocessing upgrade even though `500 / 800 kHz` remain omitted.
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

*Standalone summary — no personal health data, account IDs, keys, or download tokens are included. Note that the ordinary whole-body fat regression has been verified instruction-by-instruction across both firmwares (including bit-identical coefficients and `WBS15`'s main-path fitting and boundary clamping — with the fitting path verified on synthetic inputs), but full equivalence of every other composition equation is not established, and real-world accept/fallback frequency on physical scans is not measured from rounded exports alone. Exact modality labels for unlabelled numeric waveform channels in the app database are inferred.*
