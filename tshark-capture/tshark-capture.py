# $language = "python"
# $interface = "1.0"
#
# TShark Capture
# Captures packets to PCAPNG files and optionally opens them in Wireshark.
# Run from SecureCRT on Windows.

import datetime
import os
import re
import subprocess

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
            stderr=subprocess.PIPE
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
    except Exception:
        return None

    if duration < 1 or duration > 86400:
        return None

    return duration


def GetSessionPathParts():
    """Return sanitized SecureCRT session folders and session name."""
    try:
        session_path = crt.Session.Path
    except Exception:
        session_path = None

    if not session_path:
        crt.Dialog.MessageBox(
            "SecureCRT did not provide a session path. Open a named session "
            "and run the script again.",
            "TShark Capture",
            0
        )
        return None

    session_path = session_path.replace("/", "\\")
    is_absolute_path = bool(re.match(r"^(?:[A-Za-z]:|\\\\)", session_path))
    if is_absolute_path:
        path_parts = [part for part in session_path.split("\\") if part]
        sessions_index = None
        for index in range(len(path_parts)):
            if path_parts[index].lower() == "sessions":
                sessions_index = index
        if sessions_index is None or sessions_index + 1 >= len(path_parts):
            crt.Dialog.MessageBox(
                "Unable to determine the SecureCRT session name from:\n" +
                session_path,
                "TShark Capture",
                0
            )
            return None
        path_parts = path_parts[sessions_index + 1:]
        if path_parts[-1].lower().endswith(".ini"):
            path_parts[-1] = path_parts[-1][:-4]
    else:
        path_parts = [part for part in session_path.split("\\") if part]

    if not path_parts:
        crt.Dialog.MessageBox(
            "SecureCRT did not provide a usable session name.",
            "TShark Capture",
            0
        )
        return None

    safe_parts = []
    for part in path_parts:
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", part).rstrip(" .")
        if not safe:
            safe = "Session"
        if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)", safe, re.I):
            safe = "_" + safe
        safe_parts.append(safe)

    return (safe_parts[:-1], safe_parts[-1])


def SanitizeAdapterName(adapter_name):
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", adapter_name).rstrip(" .")
    if not safe:
        safe = "Adapter"
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)", safe, re.I):
        safe = "_" + safe
    return safe


def MakeCapturePath(adapter_name):
    session_parts = GetSessionPathParts()
    if session_parts is None:
        return None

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


def CapturePackets():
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
        crt.Dialog.MessageBox(
            "Invalid duration. Enter a whole number from 1 to 86400.",
            "TShark",
            0
        )
        return

    interface_number, interface_name = selected_interface
    filter_name, capture_filter = selected_filter
    capture_file = MakeCapturePath(interface_name)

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

    crt.Dialog.MessageBox(
        "Capture is starting.\n\n"
        "TShark will run for up to " + str(duration) + " seconds.\n"
        "The script will wait for the capture to finish.",
        "TShark Capture",
        0
    )

    code, output, error = RunProcess(args)

    if code != 0:
        crt.Dialog.MessageBox(
            "TShark capture failed.\n"
            "Exit code: " + str(code) + "\n\n" +
            DecodeOutput(error) + "\n" + DecodeOutput(output),
            "TShark Capture Error",
            0
        )
        return

    if not os.path.isfile(capture_file):
        crt.Dialog.MessageBox(
            "TShark returned successfully, but the capture file was not found:\n" +
            capture_file,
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

    while True:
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

        if choice is None or choice == 2:
            return
        elif choice == 0:
            CapturePackets()
        elif choice == 1:
            OpenExistingCapture()


Main()
