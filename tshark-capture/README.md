# TShark Capture (SecureCRT)

Capture packets from Windows network adapters to PCAPNG files, then inspect the completed captures in Wireshark.

## Files

- `tshark-capture.py` - SecureCRT Python script.

## Requirements

- Windows
- SecureCRT with Python scripting enabled and a named session open
- Wireshark installed, including TShark
- Npcap installed for packet capture
- Permission to capture on the selected adapter

The script defaults to these executable paths:

- `C:\Program Files\Wireshark\tshark.exe`
- `C:\Program Files\Wireshark\Wireshark.exe`

Update the constants near the top of the script if Wireshark is installed elsewhere.

## Features

- Retrieves the current interface list by running `tshark -D` each time a capture starts. Interface numbers are not hardcoded.
- Selects Ethernet, Wi-Fi, Ethernet 2, or another adapter detected by TShark.
- Supports these capture filters:
  - All traffic
  - DNS (`port 53`)
  - TCP
  - UDP
  - ICMP / ICMPv6
- Prompts for a capture duration from 1 to 86400 seconds.
- Saves captures as timestamped PCAPNG files.
- Offers to open a completed capture in Wireshark.
- Can open an existing PCAP or PCAPNG file in Wireshark.

## Output

Captures are written under `C:\LOGS CRT\TShark` using this structure:

`C:\LOGS CRT\TShark\<session folders>\<session name>_<timestamp>_<adapter>.pcapng`

The active SecureCRT session path supplies both parts:

- The session's parent folders are reproduced beneath the output directory, matching SecureCRT's `%F` convention.
- The final session path component becomes the filename's session name, matching `%S`.
- A local `YYYYMMDD_HHMMSS` timestamp and sanitized adapter name complete the filename. If that path already exists, a numeric suffix is added rather than reusing it.

For example, the `Routers\Branch-RTR01` session produces:

`C:\LOGS CRT\TShark\Routers\Branch-RTR01_20261210_091530_Ethernet.pcapng`

For a root-level session, the file is written directly under `C:\LOGS CRT\TShark`. Missing base and nested session directories are created automatically. Session folders, session names, and adapter names are sanitized for Windows path-component restrictions. If SecureCRT does not provide a usable session path, the script reports the problem and does not start a capture.

TShark writes the capture in PCAPNG format (`.pcapng`); the extension is retained. No separate session-folder or filename configuration is required in SecureCRT.

## Usage

1. Open the TShark Local Shell session in SecureCRT (PowerShell is not required for the script itself).
2. Select **Script > Run**.
3. Run `tshark-capture.py`.
4. Choose **Capture packets to PCAPNG**.
5. Select the adapter, capture filter, and duration.
6. Confirm the capture.
7. When it completes, choose whether to open the file in Wireshark.

Choose **Open an existing PCAP / PCAPNG** to inspect a previously saved capture.

## Notes

- The selected interface number is obtained dynamically from TShark, so the script adapts if Windows changes interface ordering.
- The filter is a capture filter (BPF syntax), not a Wireshark display filter.
- A capture runs synchronously; the SecureCRT script waits until TShark finishes.
- If capture fails with an access error, verify Npcap installation and Windows capture permissions. Running SecureCRT elevated may be necessary on some systems.
- If Wireshark is installed outside the default location, update `TSHARK_EXE` and `WIRESHARK_EXE` in the script.
