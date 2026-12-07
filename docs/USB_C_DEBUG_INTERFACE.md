# USB-C Serial Debug Interface

Local hardware testing confirmed the following results. These are observations on the tested units, not a supported manufacturer service procedure or a guarantee for every hardware/firmware revision.

| Device | Confirmed result |
|---|---|
| Body Scan 2 (WBS15) | Readable serial debug output and an interactive `shell>` prompt |
| BeamO (SCT02) | Interactive debug shell confirmed with the same external wiring arrangement |
| BPM Vision (WPM08) | Serial debug output confirmed; interactive command execution is **not confirmed** |

The arrangement uses a USB-C male breakout and a USB-to-TTL UART adapter connected to a computer. The contact-to-pad continuity mapping below was measured on the detached **BS2 daughterboard**; equivalent internal pad routing has not been independently mapped on the other devices.

![USB-C serial debug wiring, verified on Body Scan 2](images/debug-shell/usb-c-uart-wiring.svg)

## Wiring

| USB-to-TTL adapter | USB-C breakout contact | Function |
|---|---|---|
| TXD, 3.3 V logic | D+ — A6/B6 | Scale debug receive (`DBG_RX`) |
| RXD | D− — A7/B7 | Scale debug transmit (`DBG_TX`) |
| GND | GND — A1/B1 | Common ground |
| Verified 3.3 V output **through a 10 kΩ resistor** | SBU1 — A8 | Pull-up on the TP105 line |

On the tested daughterboard, **SBU1 and SBU2 (B8) are connected together** and connect to TP105. Only one SBU connection is needed. The exact mainboard signal name and detection logic for this line remain unconfirmed.

Use the breakout's pin labels rather than assuming terminal positions or wire colors. D+ and D− here carry **TTL UART**, not USB data.

## Electrical precautions

- Use verified **3.3 V UART logic**, not RS-232 voltage levels.
- The adapter's 3.3 V output supplies only the resistor pull-up; it does not power the scale.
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

The BeamO shell and BPM Vision debug-output results were subsequently confirmed using this arrangement. A BPM Vision display reading “Withings (shell)” does not by itself demonstrate an interactive serial shell. Likewise, an exact echo of transmitted bytes is not proof of command execution; establish readable device-originated output and a command response separately.

Other Withings models and hardware revisions remain unverified. Private console output may contain device identifiers or credentials; redact these before sharing captures. This document deliberately includes no persistent-secret contents or credential extraction instructions.

## Evidence boundaries

The SBU pull-up accompanies the working arrangement. Its exact detection threshold, mainboard GPIO mapping, bootloader-versus-runtime handling, and whether it is required in every state remain unresolved. Do not infer that SBU carries the UART stream: on the measured BS2 daughterboard the debug stream is routed through D+/D−.

This is a local serial interface. Diagnostic database export over WPP is a separate protocol facility and does not establish an interactive BLE shell.
