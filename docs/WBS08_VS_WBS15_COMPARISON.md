# WBS08 (Body Scan) vs. WBS15 (Body Scan 2) — Firmware & Hardware Comparison

Offline comparison of stock firmware images (companion [executive summary](WBS08_VS_WBS15_EXECUTIVE_SUMMARY.md) · [claims vs. evidence](WBS15_CLAIMS_VS_EVIDENCE.md) · [Body Scan 2 reference](BODY_SCAN_2.md)):
- **WBS08 (`Body Scan`, `v3201`)** — built `2025-10-16`
- **WBS15 (`Body Scan 2`, `v1831`)** — built `2026-10-30`, plus component delta check against `v1781` and `v1811`

> **Scope & evidence basis:** All findings in this document are based **solely** on: (1) **static analysis** of the stock firmware binaries (`WBS08 v3201`, `WBS15 v1781`/`v1811`/`v1831`), (2) **schemas, types, and counts** from the Withings app SQLite databases and GDPR CSV export, and (3) **Withings's own public documentation and marketing** (plus press repeating it). No hardware teardown, PCB/schematic inspection, bench RC-load testing, or access to Withings's server-side source code or remote flags was performed.
>
> **Redaction note:** Download tokens, keys, certificates, device IDs, build hostnames, internal firmware/flash addresses, and proprietary equations/coefficients are intentionally omitted. Findings below cover hardware, container layout, protocol, and feature differences only.

---

## 1. High-Level Summary

WBS15 is **not a clean-sheet rewrite** of WBS08. The two models share the same codebase lineage (`63.5%` of WBS08's `≥6`-character ASCII strings also appear in WBS15; `44.3%` Jaccard overlap), the same build host, the same **`MAX30009`** bioimpedance/IPG AFE, the same **`MX25RXX35F`** external flash, the same **`SUDOSCAN`** nerve/EDA subsystem, and **byte-identical Wi-Fi radio firmware (`t=13`, `43430a1-roml`)**.

The major generational differences fall into **four areas** *(note: WBS15 also updates the local body-composition library from `1.6.3.0` to `1.6.4.1` — keeping the shared `5 / 50 / 250 kHz` fat-regression backbone with `789 / 796` matching `float32` constants and 6 active coefficient updates, while adding a **main-path `1–250 kHz` / `1–40 kHz`-phase Cole-form spectral fitter**, boundary clamping, and an updated athlete helper)*:
1. **MCU & container/recovery architecture** (192 KB RAM stack / legacy single-image container vs. STM32 256 KB RAM stack + boot selector + rescue/display app).
2. **BLE security & provisioning** (no `WPPS` + soft-AP `WLAP`/`DHCPD`/`HTTPD` on WBS08 vs. `WPPS` TLS 1.3 + `0x09B2` + `getupdate` + BLE-only Wi-Fi provisioning on WBS15).
3. **Redesigned smart handle (`WUCP`)** — display moved from the scale body onto the handle, paired with a new **`MAX86174`** green optical PPG AFE and **`DF880X`** force gauge.
4. **Expanded BIA measurement table & cardio modes** (`1 kHz`, `500 kHz`, `800 kHz` added to the measurement table — `500` & `800 kHz` are **logged only** to raw `0xAC` and omitted from the body-comp adapter, while `WBS15` makes a **`1–250 kHz` / `1–40 kHz`-phase Cole-form BIS fitter its main preprocessing path** feeding the shared `5 / 50 / 250 kHz` regression backbone, with raw inputs as fallback on error; active **`ICG`** step; **`bia_between_arms`** and **`ipg_ecg_left_body`** mux modes).

---

## 2. Container & Component Layout

| Feature | WBS08 (`v3201`) | WBS15 (`v1831`) |
| :--- | :--- | :--- |
| Total file size | `1,325,892 B` (`1.3 MB`) | `1,710,660 B` (`1.6 MB`) |
| Container header | Legacy `0x84`-byte header (with inner TLV directory) | Modern `0x80`-byte TLV header |
| `t=1` Main app | `824,052 B` (`0x0C92F4`), `ver=3201` | `798,880 B` (`0x0C30A0`), `ver=1831` |
| `t=4` Bootloader | `16,384 B` (`16 KB`), `ver=12` | `32,768 B` (`32 KB`), `ver=6` |
| `t=9` Boot selector | *(absent)* | `32,768 B` (`FIRST_BOOT` / `UPDATE_BOOT_1/2`) |
| `t=11` Rescue app | *(absent)* | `408,712 B` (recovery + Bluetooth update) |
| `t=13` Wi-Fi FW | **`437,396 B`, SHA-256 `7287a09540c78713`** | **Byte-for-byte identical** (`43430a1-roml`, Feb 2022) |
| `t=14` BT patchram | `47,924 B` (`BRCMcfgS`, `BCM43436S BT5.2`) | *(absent from container)* |
| `t=15` Model tag | *(absent)* | `7 B` (`'WBS15'`) |

### WBS15 Version Progression (`1781` → `1811` → `1831`)
- **`1781` → `1811`:** only `t=1` (main app, `+304 B`) changed; `t=4`, `t=9`, `t=11`, `t=13`, and `t=15` are byte-identical.
- **`1811` → `1831`:** `t=1` (`+376 B`) **and** `t=11` (rescue app, `+136 B`) changed; `t=4`, `t=9`, `t=13`, and `t=15` are byte-identical.

---

## 3. MCU & Memory Profile

| Metric | WBS08 (`v3201`) | WBS15 (`v1831`) |
| :--- | :--- | :--- |
| RAM stack size | 192 KB RAM | 256 KB RAM |
| Flash base family | Non-STM32 base (zero-based) | STM32 flash base |
| Bootloader size | `16 KB` | `32 KB` |
| Approx. IRQ vectors | `~255` | `~255` |
| STM32 indicators | No `ECCR`/`LPTIM` strings | Explicit `STM32`, `ECCR`, `LPTIM`, `pwr_` |

Both binaries also reference `bcm43438_request`/`release` and the WICED + lwIP networking stack.

---

## 4. Shared vs. Different Hardware & Subsystems

### Confirmed Shared Hardware
- **`MAX30009`** bioimpedance (BIA) and IPG analog front-end
- **`MX25RXX35F`** external OSPI/SPI flash
- **`43430a1-roml`** Wi-Fi radio firmware (`t=13`, identical SHA-256)
- **`SUDOSCAN`** (nerve health / EDA sweat-gland conductance)
- **`HALL` / `REED` / `HANDLE_DETECT`** markers

### Hardware & Handle Architecture Differences
- **Display placement & driver stack:**
  - **WBS08:** display sits on the scale body; main app contains explicit **`ST7789XX` / `st7789v2`**, `BACKLIGHT`, and `RRE FONT` tags.
  - **WBS15:** display moves onto the handle (larger screen). Those scale-body display driver tags are gone from `WBS15`'s main app; UI/screen events flow over **`WUCP`** (with `SCALE SCREEN FILTER` on the scale side).
- **`WUCP` smart-handle link (`WBS15`-only, `44` string hits):**
  - Subsystem tags: `WUCP`, `WUCP_CALIB_LOCK`, `WUCP_PRINT`, `WUCP_WLOG`, `HANDLE_PWR` (`power_request handle`, `[HANDLE_PWR] Probe missed`), `HANDLE CARDIO` (`[HANDLE CARDIO] Can't allocate ECG/IPG/BCG buffer`).
  - Handles screen timeout events (`WUCP_TYPE_IS_LONGEVITY_SCREEN_TIMEOUT`) and forwards handle shell commands (e.g., `max86174`).
- **`MAX86174` optical PPG AFE (`WBS15`-only, `5` hits):**
  - `max86174 factory <mode> <duration> [<output> <green_current> <green_ti...>]`
  - Green-LED optical PPG sensor absent from WBS08; aligns with `WBS15`'s `"PLACE YOUR THUMBS"`, `Longevity Scan`, and `ECG/PPG/ICG/IPG/BCG` storage strings.
- **`DF880X` force gauge (`WBS15`-only):**
  - `[DF880X] Force gauge factory calibation table not found` — calibrated force-gauge driver absent from WBS08.

---

## 5. BIA Frequencies, Mux Modes & Measurement Pipeline

### Frequency Tables (`uint32` Hz arrays)
- **Driver lookup table (identical in both):**
  - Both WBS08 and WBS15 contain `10k, 20k, 40k, 50k, 100k, 200k, 5k, 6.25k, 70k, 150k, 250k, 500k, 800k, 30k, 48k, 248k`.
  - Thus the `MAX30009` driver table on WBS08 **already includes `500 kHz` and `800 kHz`**.
- **Measurement frequency table (differs):**
  - **WBS08 (11 entries):** `5k, 50k, 250k, 6.25k, 10k, 20k, 30k, 40k, 100k, 150k, 200k` — stops at **`250 kHz`**.
  - **WBS15 (13 entries):** `5k, 50k, 250k, 1k, 10k, 20k, 30k, 40k, 100k, 150k, 200k, 500k, 800k` — keeps the same `5k / 50k / 250k` lead trio, and adds **`1 kHz`, `500 kHz`, and `800 kHz`**.

*(Note: `max30009` CLI help on WBS08 lists `5, 6.25, 50, 100, 200, 250 kHz`, while WBS15 lists all 13 frequencies up to `800 kHz`.)*

### How `500 kHz` & `800 kHz` — and the Extra `1–250 kHz` Frequencies — Are Actually Used in Stock WBS15 (`v1831`)
From static analysis of stock `WBS15 v1831`:
- **`500 kHz` & `800 kHz` (`slots 11 & 12`) are read & logged only:** the body-composition adapter **omits both frequencies completely**; they do **not** enter the regression or the upstream fitting objective.
- **Main-path Cole-form BIS preprocessing (`11` frequencies, `1–250 kHz`) feeding shared `5 / 50 / 250 kHz` regression:** the traced ordinary whole-body fat regression reads the same **`5 / 50 / 250 kHz` magnitude positions** (with bit-identical single-precision coefficients shared with `WBS08 v3201`). **However**, WBS15 makes a **four-parameter Cole-form complex impedance fitter its main preprocessing path** (no separate feature-enable, debug, region, or subscription gate before the call); raw un-fitted `5 / 50 / 250 kHz` is strictly the **error/fallback path**:
  - Input gate: checks that each of 7 magnitude curves has `≥ 7 / 11` usable observations (`1, 5, 10, 20, 30, 40, 50, 100, 150, 200, 250 kHz`); failure sets error bit `0x20` and skips fitting.
  - Objective cutoffs (normal device-model config): **magnitudes through `250 kHz`**, **complex/phase residuals through `40 kHz`** (phase above `40 kHz` is excluded).
  - Writeback & fallback: when fit checks pass (7 nonzero fit statuses, low-frequency resistance > high-frequency resistance, no fit-error flag), fitted magnitudes replace the working inputs (including `5 / 50 / 250 kHz`) read by **all downstream body-composition routines**; on gate/fit failure (nonzero return or error bit `0x10`), the **original working record is restored**.
  - **Execution verification:** the unmodified path was verified directly on synthetic inputs (accepts the curve fit, rewrites working inputs, and feeds the final regression without falling back). Real-world accept/fallback frequency on noisy physical scans is not directly measurable from rounded exports alone.
  - **Boundary/mode differences:** WBS15 also clamps the normalized height/impedance/weight term above sex-dependent limits (recording a correction/flag) and uses an updated athlete helper; not every composition equation (muscle, water, bone, segmental) has been proved identical across both scales.
- **No error impact on BIA:** failures in `slots 11 & 12` cannot flip BIA error flags (`0xCF`/`0xD5`) or block computation/upload of `slots 0..10`. Their only operational side-effect is sharing the sweep's retry counter (`5` per measurement / `79` total), which can add elapsed time before the cardio step-off check on retries/timeouts.
- **Not in standard uploads:** absent from structured BIA records (`0xB0..0xB2` / `0xC8..0xCB`).
- **Preserved only in raw `0xAC`:** every attempt (32-bit Hz, `Z`, phase, high & low current) is written to raw record type **`0xAC`** (48 B) in the local circular FIFO and only leaves the scale in raw binary dumps (`maint?action=store&source=1&type=5&format=bin`) or via BLE/WPP raw dump when **debug-mask bit `0x10`** is set.

### Local Body-Composition Library (`1.6.3.0` vs. Newer `1.6.4.1`)
**WBS15 runs a newer version of the local body-composition algorithm** (`1.6.4.1` vs. `1.6.3.0` in `WBS08 v3201`). Comparing the `796` `float32` constants in `WBS15 v1831`'s local body-composition library and the `~27 KB` FPU window preceding each version marker:
- **Library version marker:** `0x01060300` (`1.6.3.0`) in WBS08 vs. `0x01060401` (`1.6.4.1`, algorithm ID `0x0D040106`) in WBS15.
- **Exact constant overlap:** **`789 / 796` (`99.1%`)** match byte-for-byte in WBS08 (same base regression structure).
- **Only `7` values from WBS15's body-comp library differ from WBS08 `v3201`** (all `6` numeric constants are **already present and identical across `WBS15 v1781`, `v1811`, and `v1831`**, with only `0x0D040106` added in `v1811`; exact coefficient values omitted):
  - `0x0D040106` (WBS15 algorithm ID; `v1781` already carries `0x01060401` and `795 / 796` constants)
  - Four updated multipliers in the fat-percentage routines
  - Two updated scaling/offset constants for appendicular skeletal muscle mass (`ASMM`)
- **Code-size/FPU delta:** `1,393` FPU instructions in WBS15's `~27 KB` window vs. `1,137` in WBS08 (`+256` FPU ops, `72.7%` opcode-multiset overlap), reflecting incremental code/branch updates in `1.6.4.1` rather than a full algorithm rewrite.
- *(Caveat: not a full instruction-by-instruction disassembly of WBS08's `1.6.3.0` routines.)*

### Mux Modes & Diagnostic Tooling
- **Shared (9 core paths):** `bia_between_legs`, `bia_left_arm`, `bia_left_body`, `bia_left_leg`, `bia_right_arm`, `bia_right_body`, `bia_right_leg`, `ipg_ecg_between_legs`, `ipg_ecg_right_foot`.
- **Added in WBS15:** `bia_between_arms`, `ipg_ecg_left_body`, `bia_loff` (lead-off), `bia_live_raw`, `bia_no_calib`, `bia_deciohms`, `bia_test_is_handle_detected`, `max30009 init [force]`.
- **WBS08-only tooling:** `line_z`, `calib_on_electrode`, `vref_en`, loadable `SH-PLUGINS` / `SHELL PLUGINS`.

### New Active Cardio / Scan Modes in WBS15
- **Active `ICG` (Impedance Cardiography):** absent in WBS08; live strings in WBS15 include `[SCALE] User stepped off before ICG, abort` and `[SCALE MEASURE] Storage request for ECG/PPG/ICG/IPG/BCG: %d bytes`.
- **Multi-lead ECG labels:** WBS15 adds explicit `ECG D1/D2/D3` raw/filtered and `6 lead` strings. (WBS08 carries explicit on-device `ECG DIAGNOSIS`, `ECG WAVE`, `P WAVE`, `QRS FEATURES`, `T WAVE`, and `INTEREST POINTS` subsystem tags.)
- **Guided scans:** WBS15 adds `Daily Scan` and `Longevity Scan` (`"PLACE YOUR THUMBS"`).
- **WBS08-only mode tags:** `PREGNANCY`, `EYE CLOSED`, `WEATHER`.
- **Shared enum caution:** WBS15 contains `Cardiovascular aortic/pulmonic/mitral/tricuspid/apex`, `Stethoscope lung/wide`, and `Body temperature` inside a **shared Withings diagnostic-type enum table** — these do **not** indicate stethoscope or temperature sensors on Body Scan 2.

---

## 6. BLE Security, Provisioning & Protocol

| Area | WBS08 (`v3201`) | WBS15 (`v1831`) |
| :--- | :--- | :--- |
| `WPPS` (TLS 1.3 over BLE) | Absent | Present (`wpps_thread`, `WPPS_HANDSHAKE_SUCCESS_EVT`, `[WPPS] sni:%s`) |
| Device proof (`0x09B2`) | Absent | Present (`WPP_CMD_DEVICE_CHALLENGE`) |
| `getupdate` (`cgi-bin/v2/firmware`) | Absent | Present (`action=getupdate&httpslink=2&...`) |
| Soft-AP Wi-Fi setup | Full `WLAP` + `DHCPD` + `HTTPD` (`/cgi-bin/probe`, `/wifi_scan`, `/wifi_connect`) | Removed; BLE WPP only (`WIFI_SCAN`, `WIFI_GET_SETTINGS`, `WIFI_COUNTRY`) |
| Direct device `/session` | `hashmethod=sha256`, `httpslink=2`, `trigger=weather,ds` | Same string present |
| Hostname pattern | Model-specific `.withings.net` host (omitted) | Model-specific `.withings.net` host (omitted) |
| WPP command diffs | `EVENTS_GET_V2`, `EVENTS_DEL`, `FEATURE_MASK_GET/SET`, `FEATURE_TAGS_SET_DEPRECATED_V2`, `STORED_MEASURE_SIGNAL_GET` | `WPP_CMD_CUSTOMIZATION_ID`, `WPP_CMD_DEVICE_CHALLENGE`, `WPP_CMD_FEATURE_TAGS_SET`, Wi-Fi WPP cmds |

---

## 7. WBS08 Capability Assessment (Running WBS15-Like Features)

*(Strictly hardware/sensor capability — WBS15 binaries cannot be flashed onto WBS08 due to the different MCU memory map and container layout.)*

- **Capable on existing WBS08 hardware:**
  - All 7 core segmental BIA paths (`MAX30009`), `SUDOSCAN`/EDA, `PWV`, `ECG`, base `IPG`, and `43430a1` Wi-Fi.
  - `Daily Scan` / `Longevity Scan` style UI state machines (using WBS08's existing sensors and body display).
  - Commanding `MAX30009` at `1 / 500 / 800 kHz` is a software/config change (driver table already includes `500 kHz` and `800 kHz`), though **bench verification on known RC loads is needed** to confirm WBS08's PCB/mux/filter path holds magnitude and phase accuracy there. Notably, stock WBS15 `v1831` itself omits `500/800 kHz` from its body-comp adapter and keeps a **`5 / 50 / 250 kHz`** final regression backbone (with a **main-path** `1–250 kHz` / `1–40 kHz`-phase Cole-form fitter, verified active on synthetic inputs).
- **Requires hardware/schematic verification:**
  - Whether WBS08's analog mux matrix physically supports `bia_between_arms` and `ipg_ecg_left_body`.
  - Whether `192 KB` RAM (vs. `256 KB` on WBS15) gives enough headroom for concurrent `ECG`/`ICG`/`IPG`/`BCG` buffering or TLS 1.3 (`WPPS`).
- **Missing hardware on WBS08:**
  - **`MAX86174`** green optical PPG sensor.
  - **`DF880X`** calibrated force gauge.
  - **`WUCP`** smart-handle co-processor and larger handle-mounted display.
- **Not portable from binaries alone:**
  - Cloud-side/proprietary derived models trained on `1/500/800 kHz`, `ICG`, or `PPG` without corresponding calibration constants and coefficients.

---

## 8. App Database & CSV Export Cross-Check (WBS15 `model=19`)

Cross-checked schemas, measurement types, algorithm IDs, and counts (no personal health values) from an account using `WBS15` (`model=19`) in the Withings iOS app SQLite databases (`WTHealth.sqlite`, `SignalDB.sqlite`) and official GDPR CSV export (`other.csv`).

### No Evidence of Server-Side BIS or `500–800 kHz` Body Composition
- **`other.csv` frequencies:** contains impedance and phase **only** at **`5 kHz`, `6.25 kHz` (`Between Legs` only), `50 kHz`, and `250 kHz`** (`2,182–2,770` rows each; includes `Between arms`). **Zero** rows exist for `1 kHz`, `10–200 kHz`, `500 kHz`, or `800 kHz`.
- **`WTHealth.sqlite` types:** **zero** `500`/`800`/`10k`/`100k`/BIS/Cole-Cole/`R0`/`Rinf`/cellular-age measurement types appear anywhere in the database.
- **Stored algorithm IDs match on-scale firmware:** every `model=19` body-composition row carries `ZALGORITHMVERSION` in `0x0D040101`, `0x0D040104`, `0x0D040105`, or **`0x0D040106`** (`0x0D040106` is the exact on-scale getter ID in `WBS15 v1831`). The app/database retains the scale's local body-composition outputs rather than replacing them with a separate cloud BIS model.
- **What `model=19` *does* add beyond local BIA** (visible in `other.csv` alongside handle-sensor updates): `Cardio Efficiency`, `Cardio Responsiveness`, `Heart Age`, `LEFT_VENTRICULAR_EJECTION_TIME`, `PRE_EJECTION_PERIOD`, `Glucose Resilience`, `VO2MAX`, `Vascular age`, and `Max Nerve Response Score (NRS) feet`.

### `SignalDB.sqlite` Waveform Bundles (`model=19`, fw `1611`–`1831`)

| `ZTYPE` | `ZPOSITION` | `ZFREQUENCY` (Hz) | `ZDURATION` (s) | Sample Size (B) | Count | Notes |
| ---: | ---: | ---: | :--- | ---: | ---: | :--- |
| `8` | `33` | `500` | `30` | `2` | `269` | Standard 30-second ECG (`wearposition=0`) |
| `9` | `32` | `125` | `15` | `4` | `273` | ~15 s bundle (aligns with ~261 Vascular Age / ~268 NRS rows) |
| `12` | `32` | `50` | `14` | `2` | `273` | ~15 s bundle |
| `16` | `32` | `500` | `15` | `2` | `273` | ~15 s bundle |
| `18` | `32` | `500` | `15` | `2` | `273` | ~15 s bundle |
| `9` | `33` | `125` | `11–30` | `4` | `294` | Longer cardio/handle bundle |
| `12` | `33` | `50` | `10–28` | `2` | `294` | Longer cardio/handle bundle |
| `16` | `33` | `500` | `11–30` | `2` | `294` | Longer cardio/handle bundle |
| `18` | `33` | `500` | `11–30` | `2` | `294` | Longer cardio/handle bundle |

*Observed vs. inferred:* `ZTYPE`, `ZPOSITION`, `ZFREQUENCY`, `ZDURATION`, sample size, and counts are directly observed in `SignalDB.sqlite`. Exact modality assignments for numeric `ZTYPE` `9`, `12`, `16`, and `18` (e.g., ECG leads vs. IPG/ICG/PPG/BCG) are not labelled in the SQLite schema.

*(Note: `model=16` rows also seen in the same database carry older algorithm IDs `0x0D020600` / `0x0D030100` and have no segmental, PWV, or `SignalDB` records — indicating a different scale model, not `WBS08`.)*

---

## 9. Public BIS Marketing Claims vs. Observed Firmware & Export Data

Withings explicitly markets Body Scan 2 as using **multi-frequency Bioimpedance Spectroscopy (BIS)** across **13 frequencies up to `800 kHz`**, and press/community coverage (`withings.com`, `PR Newswire`, `Engadget`, `Reddit`) repeats that framing — claiming the expanded spectrum distinguishes intracellular vs. extracellular fluid to power active cell mass, cellular age, metabolic efficiency, and 6-zone body composition (arms, legs, torso, and abdomen).

| Public Claim | Status in Stock `WBS15 v1831` & Exported Data |
| :--- | :--- |
| Sweeps **13 frequencies up to `800 kHz`** | **Observed** — `MAX30009` sweeps all 13 entries (`1 kHz`–`800 kHz`). |
| Uses **`500` & `800 kHz`** for body composition | **Not observed in `v1831` or exports** — omitted by the body-comp adapter and written only to raw `0xAC` records (uploaded only when debug-mask bit `0x10` is set). The final fat regression reads **`5 / 50 / 250 kHz`**. |
| **BIS / Cole-Cole** fluid modeling | **Partially supported on the main path (`1–250 kHz`, *not* `500/800 kHz`):** WBS15 runs a **4-parameter Cole-form curve fitter as its main preprocessing path** (`1–250 kHz` magnitudes, `1–40 kHz` phase; no feature gate; raw inputs are the fallback on error) to condition working inputs before the shared `5 / 50 / 250 kHz` regression — verified active on synthetic inputs (real-world acceptance rate unmeasured). `ICW` reads height, weight, and `z6` (~5/6.25 kHz magnitude) alone, and `ECW = TBW − ICW`. `WTHealth.sqlite` and `other.csv` contain zero `500/800 kHz`, `R0`, `Rinf`, or BIS fields. |
| **Active cell mass / cellular age / metabolic efficiency** | **Not observed** in stock `v1831`, across all **20** main-account SQLite databases (incl. decompressed `Z_MODELCACHE`), or in **33** empty CSV placeholders. (`"See your age in your app"` refers to Vascular Age.) |
| **6 separate body zones** (incl. abdomen) | **Not observed as a 6th local zone** — local outputs are whole-body + 5 segments (`Right arm`, `Right leg`, `Left arm`, `Left leg`, `Torso`), plus whole-body **visceral fat index** (`0xAA`). |
| **60+ biomarkers** | **Direct count:** **`54`** strict health metrics (`58` incl. `BIA error` + 3 quality scores; `59` splitting HTNF probability from flag). See itemized breakdown in [WBS15_CLAIMS_VS_EVIDENCE.md](WBS15_CLAIMS_VS_EVIDENCE.md#6-itemized-biomarker-count-model19--body-scan-2). |
| **Major new body-comp algorithm** | **Incremental tweak** — `789 / 796` (`99.1%`) of `v1831`'s local `float32` constants match `WBS08 v3201`; `WTHealth.sqlite` retains the scale's own local `0x0D040106` outputs. |

*Fair caveat:* these findings only describe **stock `WBS15 v1831`** and the **inspected account's app database and CSV export**. On-device `1–250 kHz` / `1–40 kHz`-phase Cole-form fitting **already runs on the main path**; what remains absent today — and could be added via future firmware/backend updates or remotely gated server-side flags — is `500–800 kHz` usage, standalone server-side BIS fluid modeling, or additional cloud-computed biomarkers.

### Addendum (December 30, 2026): Status of Launch-Era Cellular & Metabolic Claims

**Takeaway:** The cellular-metabolism claims (*cellular age*, *active cell mass*, *metabolic efficiency*) boil down to **pre-release features dropped without explanation**, though they stayed on Withings's landing page all the way until retail sale (as shown in the June 2026 Reddit thread and screenshots). The live `withings.com.hk` page is an **authorized partner** doing business as *Withings (Hong Kong & Macao)* that left outdated launch info online — still sloppy oversight on Withings's part. **This does *not* negate or retract the separate claims of `BIS` and `500–800 kHz` (`13`-frequency) scans**, which remain evaluated above.

- **Live support articles (`HTTP 200`):** neither the BodyScan 2 FAQ nor the BodyScan 2 BIA support article mentions *cellular age*, *active cell mass*, *metabolic efficiency*, or *BIS*. The FAQ **still** claims `60+ biomarkers`, `13 frequencies up to 800 kHz, giving more precise readings` (contrasting with Body Scan's `3 frequencies up to 250 kHz` — the final fat regression still reads **`5 / 50 / 250 kHz`**, while WBS15 runs a **main-path** `1–250 kHz` / `1–40 kHz`-phase Cole-form fitter (verified active on synthetic inputs); `500/800 kHz` remain omitted), and `6` body zones (arms, legs, torso, abdomen).
- **Original landing page (`www.withings.com/landing/body-scan-2`):** reported by the author as **no longer available** (automated `curl` received `HTTP 403`, so browser status was not independently verified here).
- **Official Withings clarification (`u/TeamWithings`, [`r/withings/comments/1u23vdz`](https://www.reddit.com/r/withings/comments/1u23vdz/pay_wall_on_body_scan_2_features/), June 2026):** responding to an earlier `withings.com` screenshot (*"Deep metabolic & cellular analysis"*, *"Early detection of glycemic impact"*, *"Cellular age assessment"*, *"6-zone breakdown"*), Withings's corporate account (on or before **June 14, 2026**; author-supplied text, Reddit returned `HTTP 403` to automated fetch) described that page as out of date, stated that *"'Glycemic impact' is now 'Glucose resilience' and will indeed only be available with Withings+"*, and explicitly confirmed: ***"Cellular age was planned on CES but has not been presented since, this will not be available with BodyScan 2."*** (*Active cell mass* and *metabolic efficiency* were not addressed, and `u/TeamWithings` did **not** reply to the follow-up noting the landing page still showed that copy on **June 14, 2026**.)
- **Archived collection page (`en-us/collections/bodyscan-2`, July 28, 2026):** in the visible rendered text of the [July 28, 2026 Wayback snapshot](https://web.archive.org/web/20260728111812/https://www.withings.com/en-us/collections/bodyscan-2) (author-supplied; Wayback returned `HTTP 429` to automated fetch), *cellular age*, *active cell mass*, *metabolic efficiency*, `13 frequencies`, and `60+ biomarkers` **do not appear** (collapsed FAQ/tab panels not expanded), though the page **still** mentions a *"refined BIS circuit"*, `800 Khz frequencies`, `6` body zones, and `Daily Scan` / `Longevity Scan` (and footnote `¹` ties the `99%` DEXA correlation to **Body Scan**).
- **Live regional partner storefront ([`withings.com.hk/products/bodyscan-2`](https://www.withings.com.hk/products/bodyscan-2), `HTTP 200`):** an authorized partner doing business as *Withings (Hong Kong & Macao)*, directly verified **December 30, 2026** (`31 Dec 2026 UTC`) — **still actively markets** **`Cellular Age (Phase Angle)*`** and **`Glucose Resillience*`** as Withings+ features (contradicting `u/TeamWithings`'s June 2026 statement), ***"Segmental body composition at 800kHz"*** (whereas stock `v1831`'s final fat regression reads **`5 / 50 / 250 kHz`** — with a **main-path** `1–250 kHz` / `1–40 kHz`-phase Cole-form fitter (verified active on synthetic inputs) omitting `500/800 kHz`), **`60+ Biomarkers`**, **`4 Biological ages`** (only 3 named), **`800kHz 13-Frequency BIS`** (*"on par with … Tanita and InBody"* — flagship **InBody 770** / **Tanita MC-980** run up to **`1,000 kHz`**, **InBody 970** up to **`2–3 MHz`**, while mid-tier **Tanita MC-780** uses `5 / 50 / 250 kHz`), and **`6 Zone`** composition (*"arms, torso, and legs, including visceral fat"*). Other page inconsistencies: `8` vs. US `12` electrodes; DEXA footnote `¹` citing original **Body Scan** (switching *"fat mass"* vs. *"body fat percentage"*); ECG *"pending FDA and CE certification"* vs. July 28 US CE date (`14/04/2026`); NRS *"up to 10 years before traditional tests"*; `30s` vs. `90s`; and typos (`BGC`, `Resillience`). *Active cell mass* and *metabolic efficiency* are **absent** (`0` hits) there as well.
- **US press release PDF (`media.withings.com/.../press-release-US.pdf`):** **still live (`HTTP 200`, `Last-Modified: Mon, 29 Dec 2025 13:38:14 GMT`)** and **still explicitly lists** *cellular age*, *active cell mass (ACM)*, and *metabolic efficiency* on page 3 (PR Newswire's launch release likewise still indexes them). See [WBS15_CLAIMS_VS_EVIDENCE.md](WBS15_CLAIMS_VS_EVIDENCE.md#addendum-december-30-2026-status-of-launch-era-cellular--metabolic-claims).
- **CES launch video (January 4, 2026):** Withings's intro video ([`TTcPmh6fcZs`](https://www.youtube.com/watch?v=TTcPmh6fcZs)) describes **`60+ biomarkers`** for *"heart, metabolic, and cellular health—detecting issues years before symptoms appear"*, links to `www.withings.com/landing/body-scan-2`, and depicts **"Metabolic Scan"** on the scale at `0:35` (author-supplied/reported; not directly fetched due to YouTube restrictions). Even as pre-release marketing ~6 months before retail launch, it documents that framing as part of the announced feature set; stock `v1831` UI strings only contain `Daily Scan`, `Longevity Scan`, and *"Let's analyze your / Metabolism"* (`117`).
