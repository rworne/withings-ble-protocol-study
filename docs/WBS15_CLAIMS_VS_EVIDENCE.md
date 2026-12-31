# Body Scan 2 (`WBS15`) — Advertised Claims vs. Direct Evidence

> **Status & evidence basis (as of 12/30/2026):** All findings below are based **solely** on: (1) **static analysis** of stock firmware binaries (`WBS15 v1781`/`v1811`/`v1831` and `WBS08 v3201`), (2) **schemas, algorithm IDs, types, and counts** from the Withings iOS app SQLite databases (including decompressed `Z_MODELCACHE`) and official GDPR CSV export, and (3) **Withings's own published pages**. No physical teardown, schematic inspection, bench RC-load testing, or access to Withings's server-side source code or remote flags was performed.
>
> **Companion docs:** [WBS08 vs. WBS15 executive summary](WBS08_VS_WBS15_EXECUTIVE_SUMMARY.md) · [WBS08 vs. WBS15 technical comparison](WBS08_VS_WBS15_COMPARISON.md) · [Body Scan 2 reference](BODY_SCAN_2.md)
>
> **Note:** You cannot strictly prove a negative, and future firmware or backend updates may change any of these behaviors. Rather than relying on absence alone, each item below documents **direct positive evidence of what Body Scan 2 actually does instead**. Withings feedback and corrections are welcome.
>
> *No personal health values, account IDs, keys, certificates, internal firmware/flash addresses, proprietary equations/coefficients, or download tokens are included.*

---

## Summary Table

| Advertised Claim | What `WBS15 v1831` & Export Data Directly Do Instead |
| :--- | :--- |
| **Multi-frequency BIS (up to 800 kHz) drives body composition** | **Split result:** `WBS15` runs an **11-frequency (`1–250 kHz` mag, `1–40 kHz` phase) Cole-form curve fitter as its main preprocessing path** (no feature flag; verified active on synthetic inputs — raw `5 / 50 / 250 kHz` is the **fallback** on gate/fit failure) to condition inputs to the shared `5 / 50 / 250 kHz` fat-regression backbone. **`500` & `800 kHz` remain omitted** by the body-comp adapter (debug-gated raw `0xAC` only). |
| **BIS separates intracellular & extracellular water** | `ICW` reads **height, weight, and `z6` (~5/6.25 kHz magnitude) alone** (no `500/800 kHz` or direct phase term); `ECW` is simply **`TBW − ICW`**. *(Upstream `1–250 kHz` / `1–40 kHz` phase conditioning may adjust working inputs if accepted — unverified on live scans.)* |
| **Brand-new body-composition engine** | `WBS15` runs **`v1.6.4.1`** (`0x0D040106`), sharing **`789 / 796` (`99.1%`)** byte-identical `float32` constants (and bit-identical ordinary whole-body fat-regression coefficients) with `WBS08 v3201` (`v1.6.3.0`), plus conditional upstream spectral fitting and updated boundary clamping / athlete handling. |
| **6-zone body composition (incl. separate abdomen zone)** | Firmware table emits **5 segments** (`RA`, `RL`, `LA`, `LL`, residual `Torso`), plus a whole-body **visceral fat index** (`0xAA`). |
| **Cellular age, active cell mass, metabolic efficiency** | On-device `"See your age in your app"` prompt points to **Vascular Age** (PWV centiles); all firmware `"cellular"` hits refer to an unpopulated `LTE-M` modem footprint. |
| **60+ biomarkers** | Exact count excluding raw impedance/phase, quality scores, and `BIA error`: **`54`** (`58` incl. `BIA error` + 3 quality scores; `59` splitting HTNF probability from flag). |

---

## 1. BIS vs. BIA (`500 kHz` & `800 kHz` Are Swept, Not Used)

**Published claims:**
- [Withings BodyScan 2 FAQ](https://support.withings.com/hc/en-us/articles/42653646388625-BodyScan-2-Frequently-asked-questions-FAQ) — 13 bioelectrical frequencies up to `800 kHz`
- [Withings Scales](https://www.withings.com/en-us/collections/scales) — multi-frequency BIS up to `800 kHz`
- [Withings BodyScan 2 US Press Release](https://media.withings.com/press/press-releases/body-scan-2/press-release-US.pdf) — ultra-high-frequency BIS

**Direct evidence of what `WBS15 v1831` does instead:**
- **Sweep table (13 × `uint32_le` Hz):** `[5000, 50000, 250000, 1000, 10000, 20000, 30000, 40000, 100000, 150000, 200000, 500000, 800000]`.
  - **Yes, the hardware physically sweeps all 13 frequencies** (high & low current, `Z` + phase).
  - **Only `5 / 50 / 250 kHz` magnitude positions feed the final whole-body fat regression directly** (shared coefficients with `WBS08`).
  - **Main-path upstream spectral fitting (`11` frequencies, `1–250 kHz` — *not* `500/800 kHz`):** the top-level body-composition entry copies the `11`-frequency preprocessing record (`1, 5, 10, 20, 30, 40, 50, 100, 150, 200, 250 kHz`) into working memory and **directly calls a four-parameter Cole-form complex impedance fitter on its main path** (no separate feature-enable, debug, region, or subscription gate). Keeping raw un-fitted `5 / 50 / 250 kHz` inputs is strictly the **error/fallback path**. If each of seven magnitude curves has `≥ 7 / 11` usable points (otherwise error bit `0x20` is set and fitting is skipped), the objective reads:
    - **Magnitudes** through **`250 kHz`** (`1, 5, 10, 20, 30, 40, 50, 100, 150, 200, 250 kHz`).
    - **Complex/phase residuals** through **`40 kHz`** (`1, 5, 10, 20, 30, 40 kHz`; phase above `40 kHz` is excluded by the cutoff).
    - **Neither `500` nor `800 kHz`** — the adapter omits both completely.
    When fit checks pass (all 7 curve statuses nonzero, low-frequency resistance > high-frequency resistance, no fit-error flag), fitted magnitudes replace the working inputs (including `5 / 50 / 250 kHz`) read by **all downstream body-composition routines**; on gate/fit failure (nonzero return or error bit `0x10`), the **original working record is restored** as fallback.
  - **Impact on the BIS claim:** saying *"not BIS at all"* is **no longer accurate** — `1–250 kHz` / `1–40 kHz`-phase Cole-form curve-fitting **is** genuine multi-frequency BIS preprocessing built into the main path (verified active via execution on synthetic inputs, rewriting working inputs ahead of the shared `5 / 50 / 250 kHz` regression backbone rather than replacing it with a standalone Cole-Cole fluid-volume model). However, **`500` & `800 kHz` remain unsupported** by stock `v1831`, and real-world accept/fallback frequency on physical scans is not measured from rounded exports alone.
- **Explicitly non-fatal:** Failures in `slots 11 & 12` (`500` & `800 kHz`) **cannot** flip BIA `rc`/error flags (`0xCF`/`0xD5`) and **cannot** block calculation or upload of `slots 0..10`. Their only runtime side-effect is sharing the sweep retry counter (`5` per measurement / `79` total).
- **Excluded from structured uploads:** `slots 3..12` are **not** serialized into standard BIA upload records (`0xB0..0xB2` / `0xC8..0xCB`).
- **Debug-gated raw record only:** Every attempt is written to raw record type **`0xAC`** (48 B) in the local circular FIFO. That record only leaves the scale in raw binary HTTP dumps (`maint?action=store&source=1&type=5&format=bin`) or BLE/WPP raw dumps when **debug-mask bit `0x10`** is set.
- **Confirmed in app DB & CSV export:**
  - `other.csv` exports impedance and phase **only** for **`5 kHz`, `6.25 kHz` (`Between Legs` only), `50 kHz`, and `250 kHz`** (`2,182–2,770` rows each; includes `Between arms`). Zero rows exist for `1`, `10–200`, `500`, or `800 kHz`.
  - `WTHealth.sqlite` records `ZALGORITHMVERSION` **`0x0D040106`** (plus earlier `0x0D040101` / `0x0D040104` / `0x0D040105`), which is the exact value returned by the scale's **on-device** algorithm getter — showing the database retains the scale's own BIA outputs rather than replacing them with a separate cloud BIS model.

---

## 2. Intracellular & Extracellular Water (`ICW` / `ECW`)

**Published claims:**
- [Withings BodyScan 2 BIA Support Article](https://support.withings.com/hc/en-us/articles/45129331328913-BodyScan-2-Bioelectrical-Impedance-Analysis-BIA)
- [Withings BodyScan 2 US Press Release](https://media.withings.com/press/press-releases/body-scan-2/press-release-US.pdf)

**Direct evidence of what `WBS15 v1831` does instead:**
- **`TBW` (type `77` / `0x4D`):** computed locally in the scale's `BIA` library.
- **`ICW` (type `168` / `0xA8`):** computed locally from **height, weight, and `z6` (~5/6.25 kHz magnitude) alone** — no `500/800 kHz` and no direct phase-angle term in the `ICW` equation itself. *(Note: the main-path Cole-form fitter described in Section 1 uses `1–250 kHz` magnitudes and `1–40 kHz` phases and replaces working input magnitudes before downstream equations run when accepted; verified on synthetic inputs, real-world acceptance rate unmeasured.)*
- **`ECW` (type `169` / `0xA9`):** computed locally simply as **`TBW − ICW`**.

This directly contradicts the idea that `500/800 kHz` BIS spectroscopy drives the scale's reported `ICW` and `ECW` values today, even though `WBS15` does include an enabled `1–250 kHz` / `1–40 kHz`-phase conditioning stage upstream of the final regression.

---

## 3. Algorithm Continuity (`WBS08 v3201` vs. `WBS15 v1831`)

Instead of a brand-new BIS engine, static comparison shows `WBS15` runs an **incremental newer revision** of `WBS08`'s local BIA library:
- **`WBS08 v3201`:** marker `0x01060300` (`v1.6.3.0`).
- **`WBS15 v1831`:** marker `0x01060401` (`v1.6.4.1`, algorithm ID `0x0D040106`).
- **Exact constant overlap:** **`789 / 796` (`99.1%`)** of `WBS15`'s extracted `float32` regression constants appear **byte-for-byte** in `WBS08 v3201` (including bit-identical IEEE-754 single-precision ordinary whole-body fat-regression coefficients), using the same `MAX30009` AFE and the same `5 / 50 / 250 kHz` final regression inputs.
- **Boundary & upstream differences (shared coefficients ≠ identical outputs):** in addition to the main-path Cole-form fitting stage (`1–250 kHz` magnitudes, `1–40 kHz` phase; Section 1), `WBS15` clamps the normalized height/impedance/weight term above sex-dependent limits (recording a correction/flag) and uses an updated athlete helper. Other composition equations (muscle, water, bone, segmental) were not individually proved bit-identical across products.
- **Only 6 numeric constants differ verbatim** (all already present and identical across `WBS15 v1781`, `v1811`, and `v1831`; exact coefficient values omitted):
  - Four updated multipliers in the fat-percentage routines
  - Two updated scaling/offset constants for appendicular skeletal muscle mass (`ASMM`)
  - *(Plus algorithm ID `0x0D040106`, added in `v1811`.)*
- **FPU instruction count (`~27 KB` window before marker):** `1,393` (`WBS15`) vs. `1,137` (`WBS08`), `72.7%` opcode-multiset overlap.

---

## 4. Segmental Zones (5 Emitted Segments, No Separate Abdomen Zone)

**Direct evidence of what `WBS15 v1831` does instead:**
- Firmware position-name table defines `2` = `Right arm`, `3` = `Left arm`, `10` = `Left leg`, `11` = `Right leg`, `12` = `Torso`.
- Segment emission table contains **exactly `[2, 11, 3, 10, 12]`**:
  - `Right arm`, `Right leg`, `Left arm`, `Left leg`, and **`Torso`** (computed as the residual: whole-body minus the four limbs).
- There is **no** separate local abdomen fat-mass or muscle-mass output — only a whole-body **visceral fat index** (`170` / `0xAA`, clamped `[1.0, 20.0]`, uploaded at `pos=7`).
- Both `WTHealth.sqlite` (`1,430` rows per segmental type) and `other.csv` (`1,390` rows per segmental type) contain **only those 5 positions** (`Right arm`, `Right leg`, `Left arm`, `Left leg`, `Torso`).

---

## 5. Cellular Age, Active Cell Mass & Metabolic Efficiency

**Published claim:**
- [Withings BodyScan 2 US Press Release](https://media.withings.com/press/press-releases/body-scan-2/press-release-US.pdf) — Cellular Health & Metabolic Efficiency (`cellular age`, `active cell mass`, `metabolic efficiency`)

**Direct evidence of what exists instead:**
- The scale's `"See your age in your app"` prompt refers to **Vascular Age** (PWV centiles), **not** cellular age.
- Every `"cellular"` string hit in `WBS15 v1831` refers to the unpopulated **`LTE-M` cellular modem** footprint, not cellular biology.
- Zero `BIS`/spectroscopy/`cellular-age`/`ACM`/`metabolic-efficiency` **text strings** exist in `WBS15 v1831` (note: regex hit `"Bis"` is German *"Bis bald"* — "See you soon"; `"acm"` is three random machine-code bytes). *(Distinct from the unlabelled numeric Cole-form curve evaluator found upstream of the regression in Section 1.)*
- Across all **20** main-account SQLite databases (including decompressed Core Data `Z_MODELCACHE` schemas) and all **33** empty CSV placeholders, there are **zero** tables, columns, files, or populated rows for these metrics.

> **Status note (December 30, 2026):** These metrics appear to have been a **quietly dropped pre-release feature** — removed without formal explanation after remaining on the landing page up until retail launch (see the [Addendum](#addendum-december-30-2026-status-of-launch-era-cellular--metabolic-claims) below for the June 2026 `u/TeamWithings` statement and source timeline). This does **not** negate Withings's separate, still-active `BIS` and `500–800 kHz` claims evaluated in Sections 1–2.

---

## 6. Itemized Biomarker Count (`model=19` / Body Scan 2)

**Direct count** (excluding raw impedance/phase, quality scores, and `BIA error`):

| Category | Count | Metrics |
| :--- | ---: | :--- |
| Whole-body composition & metabolic | `23` | Weight, BMI, Fat mass, Fat %, Fat-free mass, Fat-free %, Bone mass, Bone %, Muscle mass, Muscle %, Hydration, Hydration %, Intracellular water, Extracellular water, Skeletal muscle mass, Skeletal muscle %, Skeletal muscle mass index, Fat mass index, Muscle mass index, Visceral fat, BMR, Metabolic age, Body Profile |
| Segmental (5 separate zones) | `15` | Fat mass × 5, Fat-free mass × 5, Muscle mass × 5 (`Right arm`, `Right leg`, `Left arm`, `Left leg`, `Torso`) |
| Vascular, heart & cardio | `11` | PWV, Vascular Age, Standing Heart Rate, ECG / AFib result, Hypertension Risk Notification, Heart Age, Cardio Efficiency, Cardio Responsiveness, `LVET`, `PEP`, `VO2MAX` |
| Nerve health | `4` | EDA left foot, EDA right foot, EDA feet, Max Nerve Response Score (`NRS`) |
| Other derived | `1` | Glucose Resilience |
| **Total (strict health metrics)** | **`54`** | **`58`** if adding `BIA error` + Vascular Age / `LVET` / `PEP` quality scores; **`59`** if counting HTNF probability separately from its flag |

*(Raw electrical readings — `5 / 50 / 250 kHz` × `8` paths × Z/phase, plus `6.25 kHz` between legs — add ~50 more raw numbers on top if counted.)*

---

## 7. Honest Boundary (What Static Analysis Cannot Rule Out)

- Because `WBS15` **does** preserve all 13 frequencies (`1–800 kHz`, `Z` + phase) in raw record `0xAC` and exposes a remote setter for **debug-mask bit `0x10`**, Withings *could* theoretically pull raw dumps and compute BIS or cellular metrics strictly on its servers (either for other cohorts or in a future update).
- However, as of **12/30/2026**, there is **zero** evidence in stock `WBS15 v1831`, the inspected app databases, or the GDPR CSV export that `500/800 kHz` BIS occurs today. The supported finding splits cleanly: **`1–250 kHz` / `1–40 kHz`-phase Cole-form BIS preprocessing *is* the main path** (verified active on synthetic inputs, with raw inputs as fallback on gate/fit failure), while the final whole-body fat regression still reads **`5 / 50 / 250 kHz`** on a shared coefficient backbone, and **`500/800 kHz` remain omitted**. Real-world accept/fallback rate on physical scans is not directly measurable from rounded exports alone.

---

## Addendum (December 30, 2026): Status of Launch-Era Cellular & Metabolic Claims

**Takeaway:** The cellular-metabolism claims (*cellular age*, *active cell mass*, *metabolic efficiency*) boil down to **pre-release features that were dropped without explanation** — even though the copy remained live on Withings's landing page up until the device went on sale (as documented in the June 2026 Reddit thread and screenshots). The live `withings.com.hk` page is run by an **authorized regional partner** doing business as *Withings (Hong Kong & Macao)* that appears not to have scrubbed outdated launch copy as vigilantly — still sloppy oversight on Withings's part, though distinct from its primary US site. **Crucially, this does *not* retract or negate Withings's separate, still-active claims around `BIS` and `500–800 kHz` (`13`-frequency) scans**, which remain evaluated separately against stock `WBS15 v1831` above.

Re-checking published pages as of **December 30, 2026**:

- **Live support articles (`HTTP 200`):** neither the [BodyScan 2 FAQ](https://support.withings.com/hc/en-us/articles/42653646388625-BodyScan-2-Frequently-asked-questions-FAQ) nor the [BodyScan 2 BIA article](https://support.withings.com/hc/en-us/articles/45129331328913-BodyScan-2-Bioelectrical-Impedance-Analysis-BIA) mentions *cellular age*, *active cell mass*, *metabolic efficiency*, or *BIS*. The FAQ **does** still list **`60+ biomarkers`**, **`13 frequencies up to 800 kHz, giving more precise readings`** (contrasting with Body Scan's `3 frequencies up to 250 kHz` — notably, the final whole-body fat regression still reads **`5 / 50 / 250 kHz`**, while `WBS15` runs a **main-path** `1–250 kHz` / `1–40 kHz`-phase Cole-form fitter (verified active on synthetic inputs; real-world acceptance rate unmeasured); `500/800 kHz` remain omitted — see Section 1), and **segmental fat and muscle mass across `6` body zones (arms, legs, torso, abdomen)**.
- **Original landing page (`www.withings.com/landing/body-scan-2`):** linked from page 4 of the press release; reported by the author as **no longer available** (automated `curl` received `HTTP 403`, so its browser status was not independently verified here).
- **Earlier `withings.com` product copy & official Withings clarification (`r/withings`, June 2026):** an earlier mobile capture of `withings.com` (shared in [`r/withings/comments/1u23vdz`](https://www.reddit.com/r/withings/comments/1u23vdz/pay_wall_on_body_scan_2_features/); screenshot directly inspected, no date shown in image) carried the heading *"Deep metabolic & cellular analysis"* (*"BodyScan 2 analyzes your metabolism at the cellular level, where energy is transformed, stored, and used. It provides an in-depth assessment for the early detection of metabolic slowdown or inflammation."*) alongside cards for `ENHANCED` *"6-zone breakdown of muscle and fat distribution"*, `NEW` *"Early detection of glycemic impact"*, `NEW` *"Cellular age assessment"*, and (partially visible) *"Pre-diabetes prevention..."*. In that thread (on or before **June 14, 2026**; text supplied by the author after Reddit returned `HTTP 403` to automated fetch), Withings's official corporate account (`u/TeamWithings`, signed *"Markus, Withings Customer Service"*) replied:
  > *"For the rest, I think you are referring to an older publication that is not up to date anymore, 'Glycemic impact' is now 'Glucose resilience' and will indeed only be available with Withings+. Cellular age was planned on CES but has not been presented since, this will not be available with BodyScan 2."*
  The same reply stated that underlying measurements remain free while derived indicators (such as *Heart Age*, *Body Path*, and *Glucose Resilience*) and health insights require Withings+. **Note:** *active cell mass* and *metabolic efficiency* were not addressed in the thread, and `u/TeamWithings` did **not** reply to the immediate follow-up showing the live landing page still displaying that screenshot as of **June 14, 2026**.
- **Archived collection page (`en-us/collections/bodyscan-2`, July 28, 2026):** in the visible rendered text of the [July 28, 2026 Wayback snapshot](https://web.archive.org/web/20260728111812/https://www.withings.com/en-us/collections/bodyscan-2) (distinct from `/landing/body-scan-2`; supplied by the author after Wayback returned `HTTP 429` to automated fetch), *cellular age*, *active cell mass*, *metabolic efficiency*, `13 frequencies`, `60+ biomarkers`, and `ICW`/`ECW` **do not appear** (note: collapsed FAQ answers and interactive tab panels were not expanded in the excerpt). The page **does** still claim a *"refined BIS circuit"*, **`800 Khz frequencies`** (duplicated onto the Body Scan column in the comparison table as well), **`6` body zones** (*"Made for GLP-1 users"* and comparison table), and **`Daily Scan` / `Longevity Scan`**, and footnote `¹` credits the `99%` DEXA fat-mass correlation to **"Withings Body Scan measurements"**.
- **Live regional partner storefront (`withings.com.hk`, `HTTP 200`):** directly verified on **December 30, 2026** (`Thu, 31 Dec 2026 06:11:02 GMT`), [Withings (Hong Kong & Macao)'s BodyScan 2 page](https://www.withings.com.hk/products/bodyscan-2) (an authorized regional partner doing business as Withings in Hong Kong) **still actively markets** **`Cellular Age`** (contradicting `u/TeamWithings`'s June 2026 statement that it *"will not be available with BodyScan 2"*), explicitly tying it to **phase angle** under *Withings+* (*"Cellular Age (Phase Angle)\* — How intact are your cells? Higher = healthier, more resilient."* / *"`* Glucose Resilience & Cellular Age are features available with the Withings+ paid subscription`"*), and explicitly claims ***"Segmental body composition at 800kHz — visceral fat, muscle distribution across arms, legs, and trunk"*** (not just hardware sweeping to `800 kHz`, whereas stock `WBS15 v1831`'s final fat regression still reads **`5 / 50 / 250 kHz`** — with a **main-path** Cole-form fitter limited to `1–250 kHz` magnitudes and `1–40 kHz` phase (verified active on synthetic inputs), **omitting `500/800 kHz`**). It also lists **`60+ Biomarkers measured`**, **`4 Biological ages tracked`** (only three are named on the page: *heart age*, *vascular age*, and *cellular age*), **`800kHz 13-Frequency BIS`** (*"on par with professional clinical devices like Tanita and InBody"*, though flagship clinical units actually run higher — **InBody 770 / 770S** and **Tanita MC-980** use `1, 5, 50, 250, 500, and 1,000 kHz`, and **InBody 970 / 970S** extends to `2–3 MHz`; the mid-tier **Tanita MC-780** uses `5 / 50 / 250 kHz`, matching what `v1.6.4.1` actually consumes locally), and **`6 Zone` Complete segmental body composition** (notably described there as *"arms, torso, and legs, including visceral fat"* — matching the `5` segments + whole-body visceral fat index actually seen in `v1831`, rather than a separate abdomen zone). Additional cross-page inconsistencies on `withings.com.hk`:
  - Lists **`8 electrodes`** (twice) vs. **`12` integrated electrodes** (`8` ITO + `4` stainless steel) on the US page.
  - Footnote `¹` on the `0.98+` DEXA claim again cites ***"Withings Body Scan measurements"*** (original Body Scan), and switches between *"99% correlation observed on **fat mass** results"* (FAQ) and ***"body fat percentage** results"* (bottom footnote).
  - States ***"The 6-Lead ECG is pending FDA and CE certification"*** (contrast the July 28, 2026 US snapshot footnote citing medical CE certification `14/04/2026`).
  - Claims ***"Nerve Response Score (NRS) — Detects blood sugar imbalance up to 10 years before traditional tests"*** (spec table: *"Hand + foot electrochemical skin conductance"*); mixes *"30s Per measurement"* (hero) with *"90-second health check"* (body copy); and contains minor typos (*"Ballistocardiogram (BGC)"*, *"Glucose Resillience\*"*).
  - *Active cell mass* and *metabolic efficiency* have **`0` hits** on that page as well.
- **US press release PDF (`press-release-US.pdf`):** **still live (`HTTP 200`, `Last-Modified: Mon, 29 Dec 2025 13:38:14 GMT`)** and **still explicitly lists** *cellular age*, *active cell mass (ACM)*, and *metabolic efficiency* under *Cellular Health & Metabolic Efficiency* (page 3), alongside `60+ biomarkers` and ultra-high-frequency `BIS`. PR Newswire's launch release likewise continues to index those three terms.
- **CES launch video (January 4, 2026, ~6 months before retail sale):** Withings's official intro video ([`TTcPmh6fcZs`](https://www.youtube.com/watch?v=TTcPmh6fcZs), *"Introducing Body Scan 2 | The first science-backed longevity station"*) carries a description (author-supplied) claiming **`60+ biomarkers`** to *"track your heart, metabolic, and cellular health—detecting issues years before symptoms appear"*, and links to the original `www.withings.com/landing/body-scan-2` URL. At `0:35` (author-reported; `yt-dlp` returned `This content isn't available`, so frame `0:35` was not directly inspected), the scale displays **"Metabolic Scan"**. Even allowing for pre-release/marketing visuals, it documents metabolic and cellular health as part of the announced launch feature set; in shipped `WBS15 v1831` ([BODY_SCAN_2_LOCALIZED_STRINGS.md](BODY_SCAN_2_LOCALIZED_STRINGS.md)), `"Metabolic Scan"` does **not** appear — the shipped labels are `Daily Scan` (`109`), `Longevity Scan` (`108`, `113`, `114`), and *"Let's analyze your / Metabolism"* (`117`).
