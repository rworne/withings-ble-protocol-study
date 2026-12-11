# Withings Body Scan 2 WPP Protocol Emulator (Proof of Concept)

A Raspberry Pi based proof-of-concept BLE/WPP emulator for studying how the Withings app communicates with a Body Scan 2. It simulates selected advertisement, GATT, TLS and WPP behavior during onboarding, including device identity and challenge-bound proof responses that use user-supplied secrets. It is not a complete scale implementation.

The code has been tested on a Raspberry Pi 4 running Raspberry Pi OS with BlueZ, including Withings app discovery and reset-device onboarding exchanges. It will **not work as-is**: the private configuration file and device-specific secrets are intentionally not supplied with the code.

## Purpose: observing WPP inside TLS

A primary purpose of this emulator is to observe **how the official Withings app provisions a scale**. A custom client with valid credentials can communicate with a physical scale to retrieve measurements and perform supported provisioning/configuration operations. Credentials alone, however, do not document the required command order, payloads, responses and state transitions. Those details are difficult to reconstruct when the official app-to-scale exchange is hidden inside TLS. A custom client reveals only the exchanges it drives itself; the emulator exposes the provisioning sequence driven by the official app, providing evidence for implementing an independent provisioning client.

The emulator instead presents the scale side to the official app, allowing the app to drive provisioning while the emulator observes the WPP commands it receives and the responses it implements. Those exchanges are normally hidden inside Body Scan 2's TLS-over-BLE connection. Possession of the long-term certificates and private keys alone does not decrypt a passive recording of a real app-to-scale session: TLS 1.3 uses ephemeral key agreement to derive that session's traffic keys.

The emulator takes a different approach. It participates as the scale-side **TLS endpoint**, establishing its own session with the official app. WPP messages are available to its protocol handlers after TLS decryption, allowing the exchange sequence, command IDs, TLV metadata and implemented responses to be studied. The default logs summarize those exchanges while omitting sensitive field values and TLS session secrets.

This is endpoint observation during the emulator's own pairing session, not passive decryption of a separate physical scale's connection or a bypass of TLS encryption. Its scope remains pairing only; it does not implement measurements.

## Existing-device identity requirement

**The emulator simulates an existing scale for pairing experiments with the Withings app.** It requires that scale's identity and matching credentials, supplied separately by the user. Those credentials identify the original device; they do not provide a way to create or register additional fictitious scales.

Changing the advertised name or simulated settings does not create a new authenticated device identity. **The app and Withings services treat the emulator as the original scale**, using the existing device entry. An already-paired physical scale continues to work; the emulator is not a separate scale in the account.

Factory-resetting the physical scale does not, by itself, remove that device entry from the app. The scale remains listed, but if the physical scale is no longer configured to synchronize, this emulator does not replace its measurement uploads. This is comparable to pairing a real scale and then factory-resetting the scale without removing it from the app.

## What it does

- Advertises the Withings FD77 service data and exposes the observed GATT service and characteristics.
- Handles the captured account-context preamble and TLS 1.3 compatibility profile through OpenSSL.
- Implements selected WPP identity, device-proof, setup, settings, and simulated Wi-Fi responses.
- Acknowledges an empty `0x0152` custom-screen transfer with the firmware-observed nine-byte response `01 01 52 00 04 01 00 00 00`.

Pairing for a reset device is the supported setup path. The previously-associated authentication command `0x0128` is not implemented and receives an explicit error response. Nonempty `0x0152` custom-screen content is also unsupported. Simulated Wi-Fi and settings do not change the Pi's network or a physical scale.

## Representative pairing flow

**Implemented path: reset-device pairing with simulated Wi-Fi.** The official app drives the request order; requests can repeat or appear in a different order. The chart groups the implemented steps and explicitly separates paths that are not implemented. It is not a complete description of every setup mode supported by the physical scale.

```mermaid
%%{init: {"flowchart": {"htmlLabels": false, "padding": 24}, "themeVariables": {"fontFamily": "Arial, sans-serif", "fontSize": "16px"}}}%%
flowchart TD
    Start["Start emulator"] --> Config["Load private config<br/>and existing identity"]
    Config --> Advertise["Advertise BLE<br/>and register GATT"]
    Advertise --> Connect["Official app connects"]
    Connect --> Path{"Setup path"}
    Path -->|Reset device with Wi-Fi| Read["Read identity<br/>and subscribe"]
    Path -->|BLE-only setup| BLEOnly["Not implemented"]
    Path -->|Already-paired setup| Paired["Not implemented<br/>0x0128 returns an error"]
    Read --> Context["Receive account context"]
    Context --> TLS["Establish TLS<br/>with supplied credentials"]
    TLS --> Identity["WPP identity reply<br/>Firmware 1831"]
    Identity --> Status["Connection reason<br/>and battery replies"]
    Status --> Proof["Answer fresh<br/>device-proof request"]
    Proof --> App["App processes proof<br/>with Withings services"]
    App --> Upgrade{"Update check requested?"}
    Upgrade -->|Yes| Negotiation["Challenge and approval<br/>verification only"]
    Negotiation --> Download["Actual firmware download<br/>and update not implemented"]
    Negotiation --> Settings
    Upgrade -->|No| Settings["Wi-Fi scan, country<br/>and language replies"]
    Settings --> Join["Simulate Wi-Fi join<br/>Keep Pi network unchanged"]
    Join --> Association["Receive association<br/>credentials"]
    Association --> Session["Receive session config<br/>and acknowledge completion"]
    Session --> Menus["Menu capabilities<br/>and screen configuration"]
    Menus --> Features["Device and per-user<br/>feature configuration"]
    Features --> Custom["Acknowledge empty<br/>custom-screen transfer"]
    Custom --> Units["Simulated unit settings"]
    Units --> Complete["Acknowledge setup<br/>completion and disconnect"]
    Complete --> Stop["Pairing succeeds<br/>Stop with Ctrl-C"]
```

The firmware branch implements selected negotiation/approval responses, not a firmware downloader or installer. The path from negotiation to settings represents a session that continues without requiring an actual image transfer. If the app requires a real update, that operation remains outside the emulator's implementation. Nonempty custom-screen content and measurements are also unsupported.

## Requirements

- Raspberry Pi 4 with Raspberry Pi OS and a working Bluetooth adapter.
- BlueZ with GATT server and LE advertising support.
- Python 3 and `venv`.
- OpenSSL with TLS 1.3, Ed25519 and `s_client -maxfraglen` support.
- `iw` for the optional local Wi-Fi scan response.
- The private inputs described below, obtained for a device you own. They are not in this repository.

## Install and run

From the emulator directory on the Pi:

```sh
sudo apt update
sudo apt install -y bluetooth bluez python3-venv openssl iw
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
sudo systemctl enable --now bluetooth
sudo bluetoothctl power on
cp bs2-private.example.json bs2-private.json
chmod 600 bs2-private.json
```

Edit `bs2-private.json` with the private values for your unit. Use valid JSON; PEM values are represented with escaped `\n` line breaks. Avoid carriage-return characters in the JSON string values. Keep this file private and do not commit it.

Set `pairing_mode` to `reset-device` for the supported onboarding flow, then start the emulator:

```sh
sudo sh ./run.sh --config ./bs2-private.json
```

The startup log should say it is advertising. Open the Withings app and start adding a Body Scan 2. Keep the real scale powered off during a test that uses its captured identity.

**Once the app successfully completes pairing, stop the emulator with Ctrl-C.** The emulator supports pairing only; it does not take measurements or upload measurement records. Leaving it running after successful pairing allows the app to attempt to pair the scale again. It is not intended to remain running as a measurement or synchronization service.

The launcher loads `openssl-bs2.cnf` before Python initializes TLS. Use `run.sh` for the BLE/app test rather than invoking `simulator.py` directly. The emulator itself does not contact Withings servers. The Withings app does communicate with Withings services, and data exchanged with the app may be forwarded to those servers. Treat the session as a cloud-connected test; do not send data you do not intend Withings to receive.

## Private JSON fields

The example file contains placeholders only. No device certificate, private key, proof key, captured identity, or advertising data is distributed here.

| JSON field | Purpose and format |
| --- | --- |
| `version` | Config schema version; currently `1`. |
| `pairing_mode` | `reset-device` for the implemented onboarding flow, or `previously-associated` to label a flow whose `0x0128` authentication remains unsupported. |
| `advertisement.name` | BLE local name shown by the advertisement. |
| `advertisement.service_data_hex` | The 11-byte FD77 service-data payload, encoded as 22 hexadecimal characters. |
| `manufacturer_hex` | Optional manufacturer field as hex, including the two-byte company ID first in little-endian order. Use `null` when absent. |
| `identity_response_hex` | Captured 74-byte WPP frame used to answer command `0x0101`, as 148 hexadecimal characters. The simulator updates the firmware-version field to its configured simulated version while preserving the other identity fields. |
| `device_proof_key_hex` | The verified 64-byte device-proof record as 128 hexadecimal characters. Keep it in hex; the code extracts the Ed25519 seed internally. Whitespace and line breaks are ignored. Alternatively, `device_proof_private_key_pem` accepts a PEM key; set only one proof-key field. |
| `tls.client_certificate_pem` | TLS client certificate in PEM format. Supply it with the matching private key. |
| `tls.client_private_key_pem` | Matching TLS client private key in PEM format. |
| `tls.ca_pem` | PEM trust certificate for verifying the app's TLS server certificate. |
| `tls.insecure_tls` | Set to `true` only for a diagnostic probe that skips server-certificate verification; use `false` with `ca_pem` for verification. |
| `simulation.battery_percent` | Simulated battery percentage, 0–100. |
| `simulation.connection_reason` | Simulated firmware-format BLE connection reason as an integer. |
| `simulation.chunk` | BLE notification fragment size, 1–20 bytes. |
| `simulation.adapter` | BlueZ adapter name, normally `hci0`. |

The secret values are not bundled. This README identifies the JSON field names, formats and roles; obtaining values is outside the scope of this proof of concept. Supply only inputs you are authorized to use, and keep private keys and the completed configuration file out of the repository.

At startup, inline PEM and fixture values are written to mode-restricted temporary files for the OpenSSL and fixture readers, then removed when the simulator exits. Protect the original JSON with `chmod 600` and keep it out of version control.

## Bluetooth MAC address behavior

The emulator does **not** hard-code or spoof the Pi adapter's Bluetooth MAC address. BlueZ advertises using the adapter's own address. The configured FD77 service data and WPP identity response reproduce captured scale identity data; the identity response includes the reported scale MAC used by the firmware-approval check. Thus, the app may see the Pi's radio address at the BLE layer and the captured scale identity in protocol data. This emulator does not change the adapter address or BlueZ bond database.

## Security and privacy

This project requires private device-specific material to emulate authenticated exchanges. The configuration file is deliberately absent from the repository and ignored by Git. Do not use another person's credentials or identity. Because the official app can forward session data to Withings, use a test account/device context and assume app-visible values may reach Withings servers.

## Known limits

- Pairing only: no measurements or measurement uploads. Stop the script with Ctrl-C after successful pairing to prevent another pairing attempt.
- BLE-only setup is not implemented; the supported path uses simulated Wi-Fi setup.
- Setup/reconfiguration of an already-paired device is not implemented. Previously-associated authentication (`0x0128`) is unsupported; the emulator reports an explicit error rather than fabricating success.
- Only an empty custom-screen content transfer (`0x0152`) is acknowledged; nonempty content is not implemented.
- Actual firmware download, image transfer and installation are not implemented; selected update negotiation/approval replies do not implement an update. Full physical-scale behavior is not implemented.
- Wi-Fi, feature settings, and enrollment responses are simulated and do not configure a physical scale or the Pi's network.
- Raspberry Pi 4 testing does not guarantee compatibility with every app, firmware, or adapter version.
