# TShark Capture (SecureCRT)

Capture packets from Windows network adapters to PCAPNG files, then inspect the completed captures in Wireshark.

## Files

- `tshark-capture.py` - SecureCRT Python script.

## Requirements

- Windows
- SecureCRT with Python scripting enabled
- A saved, root-level session named `TShark`, configured as a Windows Local Shell running PowerShell
- Wireshark installed, including TShark
- Npcap installed for packet capture
- Permission to capture on the selected adapter

Before capture, the script queries the Windows `npcap` driver service with
`sc.exe query npcap`. It requires the service to report state `4` (running)
and reports query failures or other states. It never installs or starts the
driver. On systems where the driver is started on demand, arrange for it to
be running before retrying.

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
- Runs captures in the connected `TShark` tab so TShark's output remains in SecureCRT.

## Output

Captures are written under `C:\LOGS CRT\TShark` using this structure:

`C:\LOGS CRT\TShark\<session folders>\<session name>_<timestamp>_<adapter>.pcapng`

The script's originating SecureCRT tab supplies both parts, even if a different tab is active later:

- The session's parent folders are reproduced beneath the output directory, matching SecureCRT's `%F` convention.
- The final session path component becomes the filename's session name, matching `%S`.
- A local `YYYYMMDD_HHMMSS` timestamp and sanitized adapter name complete the filename. If that path already exists, a numeric suffix is added rather than reusing it.

For example, the `Routers\Branch-RTR01` session produces:

`C:\LOGS CRT\TShark\Routers\Branch-RTR01_20261210_091530_Ethernet.pcapng`

For a root-level session, the file is written directly under `C:\LOGS CRT\TShark`. Missing base and nested session directories are created automatically. Session folders, session names, and adapter names are sanitized for Windows path-component restrictions.

The originating session is recorded before the script switches tabs. If its path is unavailable or unusable, the script prompts for a capture name, defaulting to the Windows `COMPUTERNAME` environment variable (or `Capture` if it is missing or empty). Canceling or leaving the prompt empty accepts that default. The sanitized name is saved directly under the base directory, for example:

`C:\LOGS CRT\TShark\WAN-Test_20261210_091530_Ethernet.pcapng`

An unqualified `Default` session path is treated as ambiguous because SecureCRT may use it for an unsaved session. A saved root-level session actually named `Default` also receives the fallback prompt; enter `Default` to retain that name.

TShark writes the capture in PCAPNG format (`.pcapng`); the extension is retained. No separate session-folder or filename configuration is required in SecureCRT.

## Usage

1. Connect the saved root-level `TShark` session in the same SecureCRT window. Ensure its PowerShell terminal is idle at a prompt with no partially entered command.
2. Select the originating session tab, or remain in `TShark` if that is the intended origin.
3. Select **Script > Run** and run `tshark-capture.py`.
4. Choose **Capture packets to PCAPNG**, then select the adapter, capture filter, and duration. Supply a fallback name if prompted.
5. The script activates the connected `TShark` tab. Confirm that its PowerShell prompt is idle before accepting the capture settings; the script then sends a PowerShell readiness probe.
6. Monitor TShark in that terminal. The duration limit stops the capture; after a zero exit status and file validation, choose whether to open it in Wireshark.

Choose **Open an existing PCAP / PCAPNG** to inspect a previously saved capture.

## Notes

- The selected interface number is obtained dynamically from TShark, so the script adapts if Windows changes interface ordering.
- All TShark interfaces remain available for manual selection, including Ethernet and Wi-Fi. Windows adapter GUID correlation and `Get-NetAdapter -Physical` prioritization are not implemented; verify the selected interface yourself.
- The filter is a capture filter (BPF syntax), not a Wireshark display filter.
- The script locates a connected `TShark` tab using SecureCRT's tab APIs and sends a quoted command to its PowerShell terminal. It does not open a separate terminal. Interface discovery runs TShark separately without a console window; Wireshark opens only when requested.
- The script does not connect or reconnect `TShark`: open it manually first. This avoids duplicate tabs and avoids triggering a session logon script while another script is running. SecureCRT exposes tabs in the current window to the script, so a `TShark` tab in another window is not sufficient.
- If multiple connected root-level `TShark` tabs exist, leave only one connected and retry; no tab is chosen automatically.
- SecureCRT cannot run one script from another. In the `TShark` session's **Session Options > Connection > Logon Actions**, clear **Logon script** if it points to this script. Run this script manually instead.
- The script executes one menu action per launch and exits after completion, cancellation, or error; it does not restart the menu. A separately configured logon script or external launcher may still launch scripts independently.
- The script sends a uniquely marked PowerShell readiness probe, then waits for a command-start marker and a completion marker containing the exit code. The completion timeout is the requested duration plus 60 seconds. If a marker is not detected or the tab disconnects, the result is unknown: check the terminal, since the capture may still be running.
- A successful exit is followed by a PCAPNG section-header check and a full `tshark -r` read. This can take time for large captures. A valid capture with no packets can still pass.
- The session must actually run PowerShell and be idle. SecureCRT does not expose a reliable generic shell-idle test: the readiness probe itself sends input, so it must **not** be sent to a running program or a partially typed command. User confirmation is essential; the probe alone cannot guarantee readiness.
- The `.pcapng` collision check prevents ordinary sequential overwrites, but does not reserve the filename atomically against another simultaneous capture.
- Optional CDP/LLDP neighbor discovery is not implemented. It is a possible separate future action and does not limit normal captures.
- The terminal protocol, Npcap check, PCAPNG validation, and Wireshark launch still need validation on the installed Windows/SecureCRT setup.
- If capture fails with an access error, verify Npcap installation and Windows capture permissions. Running SecureCRT elevated may be necessary on some systems.
- If Wireshark is installed outside the default location, update `TSHARK_EXE` and `WIRESHARK_EXE` in the script.

## Development tests

Run `python tshark-capture/test_tshark_capture.py` from the repository root.
The tests use Python 3 and mocked SecureCRT and subprocess interfaces; they
do not replace live Windows/SecureCRT validation.
