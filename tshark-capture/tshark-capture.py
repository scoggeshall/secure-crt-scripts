# $language = "python"
# $interface = "1.0"

# TShark Capture
# Captures packets to PCAPNG files and optionally opens them in Wireshark.
# Run from SecureCRT on Windows.

import datetime
import os
import re
import subprocess
import uuid

SCRIPT_VERSION = "1.0"

TSHARK_EXE = r"C:\Program Files\Wireshark\tshark.exe"
WIRESHARK_EXE = r"C:\Program Files\Wireshark\Wireshark.exe"
CAPTURE_DIR = r"C:\LOGS CRT\TShark"

CAPTURE_FILTERS = [
    ("All traffic", ""),
    ("DNS", "port 53"),
    ("TCP", "tcp"),
    ("UDP", "udp"),
    ("ICMP / ICMPv6", "icmp or icmp6")
]


def RunProcess(args):
    """Run a process and return (exit_code, stdout, stderr)."""
    try:
        process = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=0x08000000 if os.name == "nt" else 0
        )
        stdout, stderr = process.communicate()
        return (process.returncode, stdout, stderr)
    except Exception as error:
        return (-1, "", str(error))


def DecodeOutput(output):
    """Decode subprocess output for Python 2/3 compatibility."""
    if output is None:
        return ""
    try:
        encoding = "mbcs"
        return output.decode(encoding, "replace")
    except (AttributeError, LookupError):
        try:
            return output.decode("utf-8", "replace")
        except AttributeError:
            return output


def GetInterfaces():
    """Read the current interface list from TShark; do not persist interface numbers."""
    if not os.path.isfile(TSHARK_EXE):
        crt.Dialog.MessageBox(
            "TShark executable not found:\n" + TSHARK_EXE,
            "TShark Error",
            0
        )
        return []

    code, output, error = RunProcess([TSHARK_EXE, "-D"])
    if code != 0:
        crt.Dialog.MessageBox(
            "Unable to list capture interfaces.\n\n" + DecodeOutput(error),
            "TShark Error",
            0
        )
        return []

    interfaces = []
    for line in DecodeOutput(output).splitlines():
        match = re.match(r"^\s*(\d+)\.\s+(.+?)\s*$", line)
        if match:
            interfaces.append((match.group(1), match.group(2)))

    if not interfaces:
        crt.Dialog.MessageBox(
            "TShark did not return any capture interfaces.",
            "TShark",
            0
        )

    return interfaces


def CheckNpcap():
    """Check the Npcap kernel service without modifying its state."""
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    sc = os.path.join(system_root, "System32", "sc.exe")
    code, output, error = RunProcess([sc, "query", "npcap"])
    if code != 0:
        crt.Dialog.MessageBox(
            "Unable to query the Npcap driver. Verify Npcap is installed "
            "and its npcap service is available.\n\n" + DecodeOutput(error) +
            "\n" + DecodeOutput(output),
            "Npcap Error",
            0
        )
        return False
    if not re.search(r":\s*4\s+\S+", DecodeOutput(output)):
        crt.Dialog.MessageBox(
            "The Npcap driver is not reported as running. Verify its "
            "installation and service state before capturing.",
            "Npcap Error",
            0
        )
        return False
    return True


def PromptChoice(title, prompt, options, default):
    message = prompt + "\n\n"
    for index in range(len(options)):
        message += str(index + 1) + ". " + options[index] + "\n"

    value = crt.Dialog.Prompt(message, title, str(default), False)
    if not value:
        return None

    try:
        choice = int(value)
    except Exception:
        return None

    if choice < 1 or choice > len(options):
        return None

    return choice - 1


def SelectInterface(interfaces):
    labels = []
    for number, name in interfaces:
        labels.append("[" + number + "] " + name)

    selected = PromptChoice(
        "TShark - Capture Interface",
        "Select the network adapter:",
        labels,
        1
    )

    if selected is None:
        return None

    return interfaces[selected]


def SelectCaptureFilter():
    labels = [item[0] for item in CAPTURE_FILTERS]
    selected = PromptChoice(
        "TShark - Capture Filter",
        "Select a capture filter (BPF):",
        labels,
        1
    )

    if selected is None:
        return None

    return CAPTURE_FILTERS[selected]


def GetDuration():
    value = crt.Dialog.Prompt(
        "Capture duration in seconds (1-86400):",
        "TShark - Capture Duration",
        "60",
        False
    )

    if not value:
        return None

    try:
        duration = int(value)
    except (TypeError, ValueError):
        duration = 0

    if duration < 1 or duration > 86400:
        crt.Dialog.MessageBox(
            "Invalid duration. Enter a whole number from 1 to 86400.",
            "TShark",
            0
        )
        return None

    return duration


def SanitizeComponent(value, default):
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).rstrip(" .")
    if not safe:
        safe = default
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)", safe, re.I):
        safe = "_" + safe
    return safe


def GetSessionPathParts(session=None, sanitize=True):
    """Return (folders, name), or None if the session path is unusable."""
    try:
        if session is None:
            session = crt.Session
        session_path = session.Path
        session_path = session_path.replace("/", "\\")
    except Exception:
        return None

    if not session_path or session_path.endswith("\\"):
        return None

    is_absolute_path = bool(re.match(r"^(?:[A-Za-z]:|\\\\)", session_path))
    if is_absolute_path:
        path_parts = [part for part in session_path.split("\\") if part]
        sessions_index = None
        for index in range(len(path_parts)):
            if path_parts[index].lower() == "sessions":
                sessions_index = index
                break
        if sessions_index is None or sessions_index + 1 >= len(path_parts):
            return None
        path_parts = path_parts[sessions_index + 1:]
        if path_parts[-1].lower().endswith(".ini"):
            path_parts[-1] = path_parts[-1][:-4]
    else:
        path_parts = [part for part in session_path.split("\\") if part]
        if len(path_parts) == 1 and path_parts[0].lower() == "default":
            return None

    if not path_parts or not path_parts[-1].strip(" ."):
        return None

    if sanitize:
        path_parts = [SanitizeComponent(part, "Session") for part in path_parts]
    return (path_parts[:-1], path_parts[-1])


def SanitizeAdapterName(adapter_name):
    return SanitizeComponent(adapter_name, "Adapter")


def GetHostname():
    hostname = os.environ.get("COMPUTERNAME", "")
    return hostname if hostname and hostname.strip() else "Capture"


def MakeCapturePath(adapter_name, session_parts):
    if session_parts is None:
        default_name = GetHostname()
        capture_name = crt.Dialog.Prompt(
            "Enter a capture name:",
            "TShark - Capture Name",
            default_name,
            False
        )
        if not capture_name or not capture_name.strip():
            capture_name = default_name
        session_parts = ([], SanitizeComponent(capture_name.strip(), "Capture"))

    session_folders, session_name = session_parts
    output_dir = os.path.join(CAPTURE_DIR, *session_folders)

    try:
        if not os.path.isdir(output_dir):
            os.makedirs(output_dir)
    except OSError as error:
        if not os.path.isdir(output_dir):
            crt.Dialog.MessageBox(
                "Unable to create capture directory:\n" +
                output_dir + "\n\n" + str(error),
                "TShark Error",
                0
            )
            return None

    safe_adapter = SanitizeAdapterName(adapter_name)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = session_name + "_" + timestamp + "_" + safe_adapter + ".pcapng"
    capture_file = os.path.join(output_dir, filename)
    if os.path.exists(capture_file):
        sequence = 2
        while True:
            filename = (
                session_name + "_" + timestamp + "_" + safe_adapter +
                "_" + str(sequence) + ".pcapng"
            )
            capture_file = os.path.join(output_dir, filename)
            if not os.path.exists(capture_file):
                break
            sequence += 1
    return capture_file


def GetTSharkTab():
    """Find one connected saved TShark session in this window."""
    matches = []
    try:
        for index in range(1, crt.GetTabCount() + 1):
            tab = crt.GetTab(index)
            parts = GetSessionPathParts(tab.Session, False)
            if parts and parts[1].lower() == "tshark":
                if tab.Session.Connected:
                    matches.append((tab, "\\".join(parts[0] + [parts[1]])))
    except Exception as error:
        crt.Dialog.MessageBox(
            "Unable to inspect SecureCRT tabs:\n" + str(error),
            "TShark Capture Error",
            0
        )
        return None
    if len(matches) == 1:
        return matches[0][0]
    if len(matches) > 1:
        crt.Dialog.MessageBox(
            "More than one connected TShark session is open. Leave only "
            "one connected TShark tab in this window and retry.\n\n" +
            "\n".join([path for tab, path in matches]),
            "TShark Capture Error",
            0
        )
        return None
    crt.Dialog.MessageBox(
        "No connected saved session named TShark was found in this "
        "SecureCRT window. Open the saved session manually (it may be "
        "inside a session folder), ensure PowerShell is at an idle prompt, "
        "and run the script again.",
        "TShark Capture Error",
        0
    )
    return None


def PowerShellQuote(value):
    return "'" + value.replace("'", "''") + "'"


def MarkerExpression(marker):
    middle = len(marker) // 2
    return PowerShellQuote(marker[:middle]) + "+" + PowerShellQuote(marker[middle:])


def RunCaptureInTab(tab, args, duration):
    """Probe the confirmed idle shell, then wait for the command's status."""
    token = uuid.uuid4().hex
    ready = "TSHARK_READY_" + token
    started = "TSHARK_STARTED_" + token
    status_marker = "TSHARK_STATUS_" + token + ":"
    end = "TSHARK_END_" + token
    probe = (
        "if ($PSVersionTable.PSVersion) { [Console]::WriteLine((" +
        MarkerExpression(ready) + ")) }"
    )
    command = (
        "[Console]::WriteLine((" + MarkerExpression(started) + ")); "
        "$global:LASTEXITCODE = -1; try { & " +
        " ".join([PowerShellQuote(arg) for arg in args]) +
        "; $scrtCaptureExit = $LASTEXITCODE } catch { $scrtCaptureExit = -1; "
        "[Console]::Error.WriteLine($_) }; [Console]::WriteLine((" +
        MarkerExpression(status_marker) + ")+$scrtCaptureExit+(" +
        MarkerExpression(end) + "))"
    )
    screen = tab.Screen
    previous_sync = screen.Synchronous
    previous_ignore_escape = screen.IgnoreEscape
    try:
        if not tab.Session.Connected:
            return ("disconnected", None)
        screen.IgnoreEscape = True
        screen.Synchronous = True
        screen.Send(probe + "\r")
        if not screen.WaitForString(ready, 15):
            return ("not_ready" if tab.Session.Connected else "disconnected", None)
        if not tab.Session.Connected:
            return ("disconnected", None)
        screen.Send(command + "\r")
        if not screen.WaitForString(started, 15):
            return ("not_started" if tab.Session.Connected else "disconnected", None)
        output = screen.ReadString(end, duration + 60)
        if not screen.MatchIndex:
            return ("timeout" if tab.Session.Connected else "disconnected", None)
        match = re.search(re.escape(status_marker) + r"(-?\d+)\s*$", output)
        if not match:
            return ("unknown", None)
        return ("completed", int(match.group(1)))
    finally:
        screen.Synchronous = previous_sync
        screen.IgnoreEscape = previous_ignore_escape


def VerifyCaptureFile(capture_file):
    """Require a PCAPNG section header and let TShark validate the file."""
    try:
        with open(capture_file, "rb") as capture:
            if capture.read(4) != b"\x0a\x0d\x0d\x0a":
                return "The file is empty or does not have a PCAPNG section header."
    except (IOError, OSError) as error:
        return "Unable to read the capture file: " + str(error)
    code, output, error = RunProcess([TSHARK_EXE, "-r", capture_file, "-q"])
    if code != 0:
        return "TShark could not read the capture file:\n" + DecodeOutput(error)
    return None


def OpenInWireshark(capture_file):
    if not os.path.isfile(WIRESHARK_EXE):
        crt.Dialog.MessageBox(
            "Capture completed, but Wireshark was not found:\n" +
            WIRESHARK_EXE + "\n\nCapture file:\n" + capture_file,
            "TShark",
            0
        )
        return

    try:
        subprocess.Popen([WIRESHARK_EXE, capture_file])
    except Exception as error:
        crt.Dialog.MessageBox(
            "Unable to launch Wireshark:\n" + str(error) +
            "\n\nCapture file:\n" + capture_file,
            "TShark",
            0
        )


def CapturePackets(session_parts):
    if not CheckNpcap():
        return
    interfaces = GetInterfaces()
    if not interfaces:
        return

    selected_interface = SelectInterface(interfaces)
    if selected_interface is None:
        return

    selected_filter = SelectCaptureFilter()
    if selected_filter is None:
        return

    duration = GetDuration()
    if duration is None:
        return

    interface_number, interface_name = selected_interface
    filter_name, capture_filter = selected_filter
    capture_file = MakeCapturePath(interface_name, session_parts)

    if not capture_file:
        return

    message = (
        "Capture settings\n"
        "------------------------------\n"
        "Interface: " + interface_name + "\n"
        "Filter: " + filter_name + "\n"
        "Duration: " + str(duration) + " seconds\n\n"
        "Output file:\n" + capture_file +
        "\n\nStart capture?"
    )

    tab = GetTSharkTab()
    if tab is None:
        return
    try:
        tab.Activate()
    except Exception as error:
        crt.Dialog.MessageBox(
            "Unable to activate the TShark tab:\n" + str(error),
            "TShark Capture Error",
            0
        )
        return

    message += (
        "\n\nConfirm the TShark tab is at an idle PowerShell prompt "
        "with no command partially entered. The script will send a readiness probe."
    )
    if crt.Dialog.MessageBox(message, "Confirm TShark Capture", 4) != 6:
        return

    args = [
        TSHARK_EXE,
        "-i", interface_number,
        "-a", "duration:" + str(duration),
        "-w", capture_file
    ]

    if capture_filter:
        args.extend(["-f", capture_filter])

    try:
        status, exit_code = RunCaptureInTab(tab, args, duration)
    except Exception as error:
        crt.Dialog.MessageBox(
            "Unable to run or monitor the capture in the TShark tab:\n" +
            str(error) + "\n\nCheck the terminal; the capture may still be running.",
            "TShark Capture Error",
            0
        )
        return

    if status != "completed" or exit_code != 0:
        if status == "completed":
            if exit_code == -1:
                message = "PowerShell could not start or complete TShark."
            else:
                message = "TShark returned exit code: " + str(exit_code) + "."
            message += " Check the TShark terminal."
        else:
            message = (
                "Capture status: " + status + ". Check the TShark terminal; "
                "the capture may still be running."
            )
        message += "\n\nOutput path:\n" + capture_file
        crt.Dialog.MessageBox(message, "TShark Capture Error", 0)
        return

    validation_error = VerifyCaptureFile(capture_file)
    if validation_error:
        crt.Dialog.MessageBox(
            "TShark returned successfully, but the capture could not be verified.\n\n" +
            validation_error + "\n\nOutput path:\n" + capture_file,
            "TShark Capture Error",
            0
        )
        return

    result = crt.Dialog.MessageBox(
        "Capture completed.\n\n"
        "Interface: " + interface_name + "\n"
        "Filter: " + filter_name + "\n"
        "File:\n" + capture_file +
        "\n\nOpen this capture in Wireshark?",
        "TShark Capture Complete",
        4
    )

    if result == 6:
        OpenInWireshark(capture_file)


def OpenExistingCapture():
    capture_file = crt.Dialog.Prompt(
        "Enter the full path to a PCAP or PCAPNG file:",
        "Open Capture in Wireshark",
        CAPTURE_DIR + "\\",
        False
    )

    if not capture_file:
        return

    capture_file = capture_file.strip().strip('"')
    if not os.path.isfile(capture_file):
        crt.Dialog.MessageBox(
            "Capture file not found:\n" + capture_file,
            "TShark",
            0
        )
        return

    OpenInWireshark(capture_file)


def Main():
    try:
        session_parts = GetSessionPathParts(crt.GetScriptTab().Session)
    except Exception:
        session_parts = None
    if not os.path.isfile(TSHARK_EXE):
        crt.Dialog.MessageBox(
            "TShark executable not found:\n" + TSHARK_EXE,
            "TShark Error",
            0
        )
        return

    if not os.path.isdir(CAPTURE_DIR):
        try:
            os.makedirs(CAPTURE_DIR)
        except OSError as error:
            if not os.path.isdir(CAPTURE_DIR):
                crt.Dialog.MessageBox(
                    "Unable to create capture directory:\n" +
                    CAPTURE_DIR + "\n\n" + str(error),
                    "TShark Error",
                    0
                )
                return

    choice = PromptChoice(
        "TShark Capture v" + SCRIPT_VERSION,
        "Choose an action:",
        [
            "Capture packets to PCAPNG",
            "Open an existing PCAP / PCAPNG",
            "Exit"
        ],
        1
    )

    if choice == 0:
        CapturePackets(session_parts)
    elif choice == 1:
        OpenExistingCapture()


Main()
