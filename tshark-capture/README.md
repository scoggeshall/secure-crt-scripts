# TShark Capture (SecureCRT)

Capture packets from Windows network adapters to PCAPNG files, then inspect the completed captures in Wireshark.

## Files

- `tshark-capture.py` - SecureCRT Python script.

## Requirements

- Windows
- SecureCRT with Python scripting enabled
- Wireshark installed
- TShark and Npcap installed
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

Captures are written under:

`C:\LOGS CRT\TShark\`

The script mirrors SecureCRT's session-folder and session-name convention:

- Session folders are reproduced beneath the TShark output directory (the equivalent of `%F`).
- The session name is included in the capture filename (the equivalent of `%S`).
- A timestamp and adapter name are added to keep captures unique and identifiable.

Example for a session named `Branch-RTR01` in the `Routers` folder:

`C:\LOGS CRT\TShark\Routers\Branch-RTR01_20261210_091530_Ethernet.pcapng`

If the session has no folder, the capture is written directly under `C:\LOGS CRT\TShark\`. Directories are created automatically.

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
