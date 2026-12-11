# Withings Body Scan 2 WPP Protocol Emulator (Proof of Concept)

A Raspberry Pi based proof-of-concept BLE/WPP emulator for studying how the Withings app communicates with a Body Scan 2. It simulates selected advertisement, GATT, TLS and WPP behavior during onboarding, including reset-device and previously-associated flows. In previously-associated mode, the device sends an `0x0128` challenge, validates the app's proof when supplied, then returns the identity with a device proof derived from the user-supplied KL. The updated sequencing and BLE-only path have been confirmed in a live user test. The emulator is not a complete scale implementation.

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

The emulator supports reset-device onboarding and the observed `0x0128` mutual challenge/proof exchange for previously-associated state. A PacketLogger capture shows the app replying with a 21-byte `0x0123` proof and a 35-byte `0x0122` challenge, followed by the device returning an extended `0x0101` identity containing a 21-byte device proof. A separate app run supplied a one-byte zero `0x0123` marker; that form is accepted only after a device challenge and a valid app challenge, and it does not authenticate the app. The updated exchange has been confirmed working in a live user test. Nonempty `0x0152` custom-screen content is unsupported. Simulated Wi-Fi and settings do not change the Pi's network or a physical scale.

## Representative pairing flow

**Implemented responses: reset-device setup, app-selected BLE-only setup, and previously-associated authentication.** The updated BLE-only and previously-associated sequencing has been confirmed working in a live user test. The official app drives the request order; requests can repeat or appear in a different order. The sequence diagram groups the implemented steps and identifies the unimplemented firmware transfer. It is not a complete description of every setup mode supported by the physical scale.

Server-to-app responses below show configuration dependencies, not exact network timing. The app may fetch or retain those values earlier and transforms them into the relevant WPP messages.

```mermaid
sequenceDiagram
    participant D as Scale / emulator
    participant A as Withings app
    participant S as Withings services

    D-->>A: BLE advertisement
    A->>D: Connect, subscribe and send account context
    D->>A: Establish TLS

    opt Previously associated
        D->>A: 0x0128 association challenge
        A->>D: Association response and app challenge
    end
    D-->>A: Device identity and applicable proof

    A->>D: Connection reason, battery and device-proof requests
    D-->>A: Status and device-proof responses
    A->>S: Process device proof

    opt Firmware check
        A->>D: Update negotiation
        D-->>A: Fresh update challenge
        A->>S: Request update approval
        S-->>A: Update offer and approval
        A->>D: Forward approval
        Note over D,A: Actual firmware transfer is not implemented
    end

    A->>D: Country and language settings
    A->>D: Scan for Wi-Fi networks
    D-->>A: Discovered networks

    alt User selects a network
        A->>D: Selected network configuration
        D-->>A: Simulated connection result
    else User selects None
        Note over D,A: Continue with BLE-only setup
    end

    S-->>A: Association information
    A->>D: Install association credentials — 0x0134

    S-->>A: Session and profile configuration
    A->>D: Transfer session — 0x010D

    A->>D: Query menu capabilities — 0x050D
    D-->>A: Supported menu capabilities
    S-->>A: Selected screens and menus
    A->>D: Transfer menus — 0x050C

    S-->>A: Device and per-user features
    A->>D: Transfer feature settings — 0x09C3

    A->>D: Empty custom-screen transfer and unit settings
    D-->>A: Acknowledge supported configuration
    A->>D: Complete setup and disconnect
    Note over D,A: Stop emulator after successful pairing
```

The scale or emulator scans for Wi-Fi networks and returns the results to the app before the user chooses a setup mode. The user selects a network to continue with Wi-Fi, or **None** for BLE-only setup. The emulator uses the Pi's local Wi-Fi scan results; joining the selected network is simulated and does not change the Pi's existing network connection. Selecting **None** skips the simulated Wi-Fi join, not the scan.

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

Set `pairing_mode` to `reset-device` for reset-device setup, or `previously-associated` with the existing `association_key_ascii` for an associated device. BLE-only setup is selected in the app; the Pi keeps its existing network connection. Start the emulator:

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
| `pairing_mode` | `reset-device` for reset-device onboarding, or `previously-associated` to enable the reciprocal `0x0128` challenge/proof exchange. |
| `advertisement.name` | BLE local name shown by the advertisement. |
| `advertisement.service_data_hex` | The 11-byte FD77 service-data payload, encoded as 22 hexadecimal characters. |
| `manufacturer_hex` | Optional manufacturer field as hex, including the two-byte company ID first in little-endian order. Use `null` when absent. |
| `identity_response_hex` | Captured 74-byte WPP frame used to answer command `0x0101`, as 148 hexadecimal characters. The simulator updates the firmware-version field to its configured simulated version while preserving the other identity fields. |
| `device_proof_key_hex` | The verified 64-byte device-proof record as 128 hexadecimal characters. Keep it in hex; the code extracts the Ed25519 seed internally. Whitespace and line breaks are ignored. Alternatively, `device_proof_private_key_pem` accepts a PEM key; set only one proof-key field. |
| `association_key_ascii` | The existing 32-character ASCII KL used only by `0x0128`. Keep it as text; it is distinct from the Ed25519 device-proof key and TLS private key. Required for `previously-associated` mode. |
| `tls.client_certificate_pem` | TLS client certificate in PEM format. Supply it with the matching private key. |
| `tls.client_private_key_pem` | Matching TLS client private key in PEM format. |
| `tls.ca_pem` | PEM trust certificate for verifying the app's TLS server certificate. |
| `tls.insecure_tls` | Set to `true` only for a diagnostic probe that skips server-certificate verification; use `false` with `ca_pem` for verification. |
| `simulation.battery_percent` | Simulated battery percentage, 0–100. |
| `simulation.connection_reason` | Default `1` (User request), matching the examined BS2 BLE advertising paths and the working setup flow. Returned by `0x0111`; it does not select Wi-Fi or BLE-only setup. See [connection reasons](../../docs/COMMAND_REFERENCE.md#0x0111--connection-reason). |
| `simulation.chunk` | BLE notification fragment size, 1–20 bytes. |
| `simulation.adapter` | BlueZ adapter name, normally `hci0`. |

The secret values are not bundled. This README identifies the JSON field names, formats and roles; obtaining values is outside the scope of this proof of concept. Supply only inputs you are authorized to use, and keep private keys and the completed configuration file out of the repository.

At startup, inline PEM and fixture values are written to mode-restricted temporary files for the OpenSSL and fixture readers, then removed when the simulator exits. Protect the original JSON with `chmod 600` and keep it out of version control.

## Bluetooth MAC address behavior

The `0x0128` proof and reply are generated locally on the BLE/TLS session; the emulator itself does not call Withings servers. If you use the official app, it may still forward account or onboarding data to Withings, as described above. This package does not include a separate central-side provisioning client for talking directly to a physical scale.

The emulator does **not** hard-code or spoof the Pi adapter's Bluetooth MAC address. BlueZ advertises using the adapter's own address. The configured FD77 service data and WPP identity response reproduce captured scale identity data; the identity response includes the reported scale MAC used by the firmware-approval check. Thus, the app may see the Pi's radio address at the BLE layer and the captured scale identity in protocol data. This emulator does not change the adapter address or BlueZ bond database.

## Security and privacy

This project requires private device-specific material to emulate authenticated exchanges. The configuration file is deliberately absent from the repository and ignored by Git. Do not use another person's credentials or identity. Because the official app can forward session data to Withings, use a test account/device context and assume app-visible values may reach Withings servers.

## Known limits

- Pairing only: no measurements or measurement uploads. Stop the script with Ctrl-C after successful pairing.

- The previously-associated exchange uses the documented SHA-1 construction and observed WPP field sizes. A successful live test does not establish compatibility with every app version or association state.
- `0x0128` authentication is not gated on Wi-Fi setup; the same exchange is available if the app's onboarding flow selects no Wi-Fi.
- Only an empty custom-screen content transfer (`0x0152`) is acknowledged; nonempty content is not implemented.
- Firmware image transfer/installation and full behavior of a physical Body Scan 2 are not implemented.
- Wi-Fi, feature settings, and enrollment responses are simulated and do not configure a physical scale or the Pi's network.
- Raspberry Pi 4 testing does not guarantee compatibility with every app, firmware, or adapter version.
