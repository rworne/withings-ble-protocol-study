# Withings device research: practical TL;DR

## Scope and disclosure policy

This repository documents how Withings devices operate: their protocols, firmware structures, configuration, measurements and diagnostic interfaces. It includes findings from experiments performed on personally owned devices and supports investigation of your own hardware.

Where credentials, certificates, cryptographic keys or firmware-download mechanisms are relevant, the documentation explains their roles and structures. It does **not** publish secret values, certificate contents, usable firmware download URLs, firmware binaries, or instructions for manipulating Withings servers to obtain them. Redacted examples and public metadata may be included to explain a format or mechanism.

**Requests for firmware files, firmware download URLs, certificate contents, private keys or other secrets will not be fulfilled.**

## What does this research mean for owners?

These findings apply to the specific devices and firmware versions documented in this repository. Withings devices span several hardware generations; success on one model does not establish compatibility with another.

### 1. Can I flash custom firmware?

**On some models, yes. On others, no working method has been demonstrated.** [YourOwnWeigh](https://github.com/TomAnthony/YourOwnWeigh/) supports specific versions of Body Smart and several older scales. Check that project's current compatibility list for exact models and versions.

For Body Scan 2, BeamO and BPM Vision, the modern update path includes cryptographic approval tied to fresh challenge material and device identity. No DFU mode or alternate unguarded WPP transfer path was found in the examined firmware; the only theoretical offline alternative—direct flash manipulation via the serial debug shell—is unverified and carries a high risk of bricking or corrupting irreplaceable device data. See [alternate offline update paths and direct flash-manipulation risk](SECURITY_DESIGN.md#alternate-offline-update-paths-and-direct-flash-manipulation-risk) in the security design overview, or [YourOwnWeigh](https://github.com/TomAnthony/YourOwnWeigh/) for supported older models.

### 2. Can I change regions or enable restricted features such as SpO2 or ECG/Afib?

**Local configuration changes can enable some features, but they are not a permanent region conversion.** On the tested BeamO, supplying EU provisioning enabled the corresponding features; subsequent synchronization restored the server's US configuration.

Device settings, per-user authorization and feature availability are separate layers. A changed flag does not establish complete functionality or medical authorization. No permanent device-side regional override has been demonstrated.

### 3. Can I bypass Withings altogether?

**For supported older scales and Body Smart versions, projects such as YourOwnWeigh provide an alternative synchronization service. For the newer devices studied here, a complete replacement has not been demonstrated.**

Local communication and measurement retrieval are possible in identified cases. Replacing the entire ecosystem also requires handling identity, configuration, profiles, measurement interpretation and services normally supplied by Withings. See [YourOwnWeigh](https://github.com/TomAnthony/YourOwnWeigh/) for more information on this topic.

### 4. Can I retrieve my measurements without modifying the firmware?

Retrieving existing data is a different problem from independently configuring a factory-reset device.

### 5. Does the device calculate everything itself?

**No.** The devices perform substantial measurement processing locally, but can also receive historical measurements, monthly reference values, user settings, goals and feature configuration.

For example, BS2 receives current- and previous-month Nerve Health Score and Electro-Dermal Activity (NHS/EDA) inputs, with guided measurements handled separately from routine readings. A value shown on the scale is not necessarily calculated from that measurement alone.

### 6. Does a factory reset change the device's regional identity?

**No permanent regional change has been demonstrated.** Resetting local configuration does not establish that the server's assignment changes. Synchronization can restore the applicable configuration.

### 7. Does debug-shell access mean the device is fully unlocked?

**No.** Interactive serial shells are confirmed on BS2, BeamO and BPM Vision. A resistor in the tested BPM Vision wiring prevented reliable communication; removing it restored the prompt and complete command responses. See the [USB-C serial guide](USB_C_DEBUG_INTERFACE.md). These interfaces expose useful diagnostic information, but do not automatically bypass firmware approval, server policy or every protected operation.

Complete local flash reads also retained older firmware packages alongside newer ones: BeamO **781/691**, BS2 **1831/1811**, and BPM Vision **221/121**. The packages matched between reads and passed their CRC checks. Having an intact older package does not by itself establish an approved downgrade or a working restoration procedure. Firmware files are not distributed by this repository.

### 8. Does the device send diagnostics to Withings?

**The observed BS2 synchronization includes diagnostic uploads.** The log shows database exports, device logs and a raw-data upload stage. The contents and amount vary; a successful upload stage alone does not establish which recordings were included.

### 9. Can this research replace proprietary measurement algorithms?

**It helps explain data flow and behavior, but is not a complete replacement implementation.** Feature settings, stored records and processing boundaries have been identified. The proprietary equations will not be published.

### 10. Is there a universal Withings unlock or replacement client?

**No.** The useful result is a growing set of device-specific findings: what can be read locally, what configuration controls, what persists, and which operations remain dependent on vendor services.

See the [README](../README.md) and the individual device references for evidence and version limits.
