# USB-C Serial Debug Interface

Local hardware testing confirmed the following results. These are observations on the tested units, not a supported manufacturer service procedure or a guarantee for every hardware/firmware revision.

| Device | Confirmed result |
|---|---|
| Body Scan 2 (WBS15) | Readable serial debug output and an interactive `shell>` prompt |
| BeamO (SCT02) | Interactive debug shell confirmed with the same external wiring arrangement |
| BPM Vision (WPM08) | Readable serial output, an interactive `shell>` prompt and complete command responses; the 10 kΩ resistor in the 3.3 V-to-SBU path prevented reliable operation |

The arrangement uses a USB-C male breakout and a USB-to-TTL UART adapter connected to a computer. The contact-to-pad continuity mapping below was measured on the detached **BS2 daughterboard**; equivalent internal pad routing has not been independently mapped on the other devices.

![USB-C serial debug wiring with a direct 3.3 V-to-SBU connection, confirmed on Body Scan 2, BeamO and BPM Vision](images/debug-shell/usb-c-uart-wiring.svg)

## Wiring

| USB-to-TTL adapter | USB-C breakout contact | Function |
|---|---|---|
| TXD, 3.3 V logic | D+ — A6/B6 | Device debug receive (`DBG_RX`) |
| RXD | D− — A7/B7 | Device debug transmit (`DBG_TX`) |
| GND | GND — A1/B1 | Common ground |
| Verified 3.3 V output, **connected directly** | SBU1 — A8 | Detection-line bias; TP105 on the measured BS2 daughterboard |

On the tested daughterboard, **SBU1 and SBU2 (B8) are connected together** and connect to TP105. Only one SBU connection is needed. The exact mainboard signal name and detection logic for this line remain unconfirmed.

Use the breakout's pin labels rather than assuming terminal positions or wire colors. D+ and D− here carry **TTL UART**, not USB data.

### Resistor finding: BPM Vision

The earlier BS2 reference arrangement included a **10 kΩ resistor between the verified 3.3 V supply and SBU as a safety precaution**, intended to limit current during the initial wiring experiments. On the tested BPM Vision this prevented reliable shell communication: startup output was partial or garbled, and reconnecting USB could produce isolated apparent echoes without complete command responses.

**Removing that resistor and connecting 3.3 V directly to SBU restored a readable `shell>` prompt and complete command responses.** The owner subsequently confirmed interactive shells on all three tested models with the resistor removed. The diagram above shows that corrected arrangement. This resistor was in the **3.3 V-to-SBU detection path**, not in TXD or RXD. The precise electrical reason for the failure with 10 kΩ has not been measured.

## Electrical precautions

- Use verified **3.3 V UART logic**, not RS-232 voltage levels.
- The adapter's verified 3.3 V output connects to the SBU detection line; it does not supply the device's operating power.
- Leave **VBUS (5 V), CC1, CC2, and all other breakout contacts unconnected**.
- Do not connect the scale's D+/D− contacts to a computer USB data port at the same time.
- Make wiring changes with the adapter disconnected, then check for shorts before reconnecting.

## Terminal settings

| Setting | Value |
|---|---|
| Baud rate | 1,000,000 |
| Data bits | 8 |
| Parity | None |
| Stop bits | 1 |
| Hardware/software flow control | Off |
| Local echo | Off |
| Enter key | Carriage return (`CR`) |

A Python serial terminal can be opened with:

```sh
python3 -m serial.tools.miniterm /dev/cu.YOUR_SERIAL_ADAPTER 1000000 --rts 0 --dtr 0 --eol CR
```

This requires the `pyserial` package. Replace the device path with the adapter's actual serial port.

## Observed behavior

This arrangement produced readable runtime messages and, during a reboot, the WBS15 banner followed by:

```text
shell>
```

Runtime logging and an interactive shell are distinct observations: seeing logs alone does not establish that command input is active. The prompt is a device firmware shell, not evidence of a Linux root account.

Interactive shell operation is now confirmed on **Body Scan 2, BeamO and BPM Vision**, including complete command responses. A BPM Vision display reading “Withings (shell)” or an isolated echo alone was insufficient evidence during the earlier unsuccessful wiring tests. The later prompt and command responses resolve the interactive-access question for the tested unit.

### BPM Vision baud rate and runtime limit

In firmware 221, both the bootloader and application console descriptors select **1,000,000 baud** on the same UART. The internal Sonix-controller UART's separate baud changes do not describe this console. No additional password or special key sequence was identified in the traced shell-entry path.

The firmware has a **20-minute power-on time limit** that remains active during the observed shell session. Expiry prints `Time limit reached.` and deliberately triggers a fault dump. The registered command `timelimit off` clears its RAM enable flag; `timelimit on` sets it. The handler performs no database or flash write, and the loaded default enables the limit. See the [BPM Vision console findings](BPM_VISION.md#console-startup-and-runtime-limit-revision-221) for the code locations and distinction between timeout faults and serial-delivery failures.

## Evidence boundaries

The direct 3.3 V-to-SBU connection accompanies the latest working arrangement on the three tested models. Its exact detection threshold and whether the bias is required in every state remain unresolved; the detached-board continuity mapping is established only for BS2. Do not infer that SBU carries the UART stream: on the measured BS2 daughterboard the debug stream is routed through D+/D−.

This is a local serial interface. Diagnostic database export over WPP is a separate protocol facility and does not establish an interactive BLE shell.

### Additional static-only shell findings

Firmware analysis also identifies local serial debug shells (no USB CDC virtual serial driver and no shell-over-WPP capability) on **BPM Connect (`WPM05 1501`, 62 commands)** and **Sleep / Sleep Analyzer (`WSM02 6201`, 56 commands)**. Physical routing and activation conditions on those models remain **unverified on hardware**.
