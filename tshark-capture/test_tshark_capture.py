import os
import re
import tempfile
import types
import unittest
from unittest import mock


SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tshark-capture.py")
with open(SCRIPT, "rb") as source_file:
    SOURCE = source_file.read()
source = SOURCE.decode("utf-8")
assert source.count("\nMain()") == 1
namespace = {}
exec(compile(source.rsplit("\nMain()", 1)[0], SCRIPT, "exec"), namespace)


class Dialog:
    def __init__(self):
        self.messages = []
        self.prompts = []
        self.responses = []
        self.answers = []

    def MessageBox(self, *args):
        self.messages.append(args)
        return self.answers.pop(0) if self.answers else 0

    def Prompt(self, *args):
        self.prompts.append(args)
        return self.responses.pop(0) if self.responses else ""


class Screen:
    def __init__(self, result=0):
        self.Synchronous = False
        self.IgnoreEscape = False
        self.sent = []
        self.result = result
        self.waited = []
        self.MatchIndex = 1
        self.ready = True
        self.started = True

    def Send(self, text):
        self.sent.append(text)

    def WaitForString(self, marker, timeout):
        self.waited.append((marker, timeout))
        assert self.Synchronous
        return self.ready if marker.startswith("TSHARK_READY_") else self.started

    def ReadString(self, marker, timeout):
        self.waited.append((marker, timeout))
        token = marker[len("TSHARK_END_"):]
        return "output\nTSHARK_STATUS_" + token + ":" + str(self.result)


class Tab:
    def __init__(self, path, connected=True, result=0):
        self.Session = types.SimpleNamespace(Path=path, Connected=connected)
        self.Screen = Screen(result)
        self.activated = 0

    def Activate(self):
        self.activated += 1


class CRT:
    def __init__(self, session, tabs=()):
        self.Session = session
        self.tabs = list(tabs)
        self.Dialog = Dialog()

    def GetTabCount(self):
        return len(self.tabs)

    def GetScriptTab(self):
        return types.SimpleNamespace(Session=self.Session)

    def GetActiveTab(self):
        return self.tabs[-1]

    def GetTab(self, index):
        return self.tabs[index - 1]


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.origin = types.SimpleNamespace(Path="Routers\\West\\Router 01")
        self.tab = Tab("TShark")
        self.crt = CRT(self.origin, [Tab(self.origin.Path), self.tab])
        namespace["crt"] = self.crt
        namespace["CAPTURE_DIR"] = self.temp.name
        self.patches = []

    def tearDown(self):
        for patch in reversed(self.patches):
            patch.stop()

    def patch(self, key, value):
        patch = mock.patch.dict(namespace, {key: value})
        patch.start()
        self.patches.append(patch)

    def test_session_paths(self):
        get = namespace["GetSessionPathParts"]
        for path, expected in [
            ("Router01", ([], "Router01")),
            ("Routers\\West\\Router 01", (["Routers", "West"], "Router 01")),
            (r"C:\Config\Sessions\Routers\Router01.ini", (["Routers"], "Router01")),
            (r"C:\Config\Sessions\Sessions\Router01.ini", (["Sessions"], "Router01")),
            ("CON\\AUX.txt", (["_CON"], "_AUX.txt")),
            ("", None), ("  ", None), ("Default", None), ("\\\\", None), ("Routers\\", None),
            (r"C:\Config\Other\Router.ini", None),
            (r"C:\Config\Sessions\.ini", None),
        ]:
            with self.subTest(path=path):
                self.origin.Path = path
                self.assertEqual(get(), expected)
        self.assertIsNone(get(types.SimpleNamespace()))
        class BadSession:
            @property
            def Path(self):
                raise RuntimeError("unavailable")
        self.assertIsNone(get(BadSession()))

    def test_fallback_names(self):
        make = namespace["MakeCapturePath"]
        for response, hostname, prefix in [
            ("WAN:Test", "Host One", "WAN_Test_"),
            ("", "Host One", "Host One_"),
            (None, "Host One", "Host One_"),
            ("CON", "Host One", "_CON_"),
            ("", "", "Capture_"),
        ]:
            with self.subTest(response=response, hostname=hostname):
                self.crt.Dialog.responses = [response]
                with mock.patch.dict(os.environ, {"COMPUTERNAME": hostname}):
                    result = make("Ethernet", None)
                self.assertEqual(os.path.dirname(result), self.temp.name)
                self.assertTrue(os.path.basename(result).startswith(prefix))
        self.crt.Dialog.responses = [""]
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertTrue(os.path.basename(make("Ethernet", None)).startswith("Capture_"))
        self.assertEqual(self.crt.Dialog.prompts[-1][2], "Capture")

    def test_hostname_environment(self):
        get_hostname = namespace["GetHostname"]
        for value, expected in [("Workstation", "Workstation"), ("", "Capture"), ("  ", "Capture")]:
            with self.subTest(value=value), mock.patch.dict(os.environ, {"COMPUTERNAME": value}):
                self.assertEqual(get_hostname(), expected)
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_hostname(), "Capture")

    def test_directory_error_and_collision(self):
        make = namespace["MakeCapturePath"]
        parts = (["Site One"], "Router01")
        first = make("Ethernet / 2", parts)
        self.assertTrue(first.endswith("_Ethernet _ 2.pcapng"))
        with open(first, "w") as existing:
            existing.write("unchanged")
        second = make("Ethernet / 2", parts)
        self.assertTrue(second.endswith("_Ethernet _ 2_2.pcapng"))
        blocked = os.path.join(self.temp.name, "file")
        with open(blocked, "w") as handle:
            handle.write("x")
        namespace["CAPTURE_DIR"] = blocked
        self.assertIsNone(make("Ethernet", parts))
        self.assertIn("Unable to create capture directory", self.crt.Dialog.messages[-1][0])

    def test_selects_existing_tshark_tab(self):
        get = namespace["GetTSharkTab"]
        self.assertIs(get(), self.tab)
        self.crt.tabs = [self.tab]
        self.crt.Session = self.tab.Session
        self.assertIs(get(), self.tab)
        self.tab.Session.Connected = False
        self.assertIsNone(get())
        self.assertIn("No connected", self.crt.Dialog.messages[-1][0])
        self.crt.tabs = [Tab("Other\\TShark")]
        self.assertIsNone(get())
        self.crt.tabs = [Tab("TShark.")]
        self.assertIsNone(get())
        self.crt.tabs = [Tab(r"C:\Config\Sessions\TShark.ini")]
        self.assertIs(get(), self.crt.tabs[0])
        self.crt.tabs = [Tab("TShark"), Tab("TShark")]
        self.assertIsNone(get())
        self.assertIn("More than one", self.crt.Dialog.messages[-1][0])

    def test_terminal_command_and_completion_status(self):
        run = namespace["RunCaptureInTab"]
        args = [r"C:\Program Files\Wireshark\tshark.exe", "-i", "2",
                "-a", "duration:60", "-w", r"C:\LOGS CRT\O'Brien.pcapng",
                "-f", "port 53"]
        self.assertEqual(run(self.tab, args, 60), ("completed", 0))
        sent = self.tab.Screen.sent[1]
        self.assertIn("'C:\\Program Files\\Wireshark\\tshark.exe'", sent)
        self.assertIn("'C:\\LOGS CRT\\O''Brien.pcapng'", sent)
        self.assertIn("'-i' '2' '-a' 'duration:60'", sent)
        self.assertIn("'-f' 'port 53'", sent)
        marker, timeout = self.tab.Screen.waited[-1]
        self.assertEqual(timeout, 120)
        self.assertNotIn(marker, sent)
        self.assertFalse(self.tab.Screen.Synchronous)
        self.assertFalse(self.tab.Screen.IgnoreEscape)
        self.tab.Screen.result = 2
        self.assertEqual(run(self.tab, args, 60), ("completed", 2))
        self.tab.Screen.MatchIndex = 0
        self.assertEqual(run(self.tab, args, 60), ("timeout", None))
        self.tab.Screen.ready = False
        self.assertEqual(run(self.tab, args, 60), ("not_ready", None))
        self.tab.Session.Connected = False
        self.assertEqual(run(self.tab, args, 60), ("disconnected", None))

    def test_interface_discovery_decodes_bytes(self):
        self.patch("TSHARK_EXE", __file__)
        self.patch("RunProcess", lambda args: (0, b"1. Ethernet\n2. Wi-Fi\n", b""))
        self.assertEqual(namespace["GetInterfaces"](), [("1", "Ethernet"), ("2", "Wi-Fi")])

    def test_missing_tshark(self):
        self.patch("TSHARK_EXE", os.path.join(self.temp.name, "missing.exe"))
        self.assertEqual(namespace["GetInterfaces"](), [])
        self.assertIn("not found", self.crt.Dialog.messages[-1][0])

    def test_npcap_preflight(self):
        check = namespace["CheckNpcap"]
        runner = mock.Mock(return_value=(0, b"        STATE : 4 RUNNING\n", b""))
        self.patch("RunProcess", runner)
        self.assertTrue(check())
        self.assertEqual(runner.call_args.args[0][-2:], ["query", "npcap"])
        runner.return_value = (0, b"        STATE : 1 STOPPED\n", b"")
        self.assertFalse(check())
        self.assertIn("not reported as running", self.crt.Dialog.messages[-1][0])
        runner.return_value = (1060, b"service does not exist", b"")
        self.assertFalse(check())
        self.assertIn("Unable to query", self.crt.Dialog.messages[-1][0])

    def test_pcapng_verification(self):
        path = os.path.join(self.temp.name, "capture.pcapng")
        verify = namespace["VerifyCaptureFile"]
        self.assertIn("Unable to read", verify(path))
        with open(path, "wb") as stream:
            stream.write(b"")
        self.assertIn("empty", verify(path))
        with open(path, "wb") as stream:
            stream.write(b"bad!")
        self.assertIn("PCAPNG", verify(path))
        with open(path, "wb") as stream:
            stream.write(b"\x0a\x0d\x0d\x0a" + b"bad")
        runner = mock.Mock(return_value=(2, b"", b"truncated"))
        self.patch("RunProcess", runner)
        self.assertIn("truncated", verify(path))
        runner.return_value = (0, b"", b"")
        self.assertIsNone(verify(path))
        self.assertEqual(runner.call_args.args[0][1:], ["-r", path, "-q"])

    def test_wireshark_launch_and_error(self):
        self.patch("WIRESHARK_EXE", __file__)
        with mock.patch.object(namespace["subprocess"], "Popen") as popen:
            namespace["OpenInWireshark"]("a.pcapng")
            popen.assert_called_once_with([__file__, "a.pcapng"])
            popen.side_effect = OSError("launch failed")
            namespace["OpenInWireshark"]("a.pcapng")
            self.assertIn("launch failed", self.crt.Dialog.messages[-1][0])

    def test_disconnect_and_invalid_marker(self):
        run = namespace["RunCaptureInTab"]
        self.tab.Screen.ReadString = lambda marker, timeout: "unexpected"
        self.assertEqual(run(self.tab, ["tshark"], 1), ("unknown", None))
        self.tab.Screen.MatchIndex = 0
        def disconnected(marker, timeout):
            self.tab.Session.Connected = False
            return ""
        self.tab.Screen.ReadString = disconnected
        self.assertEqual(run(self.tab, ["tshark"], 1), ("disconnected", None))
        self.assertFalse(self.tab.Screen.Synchronous)

    def test_npcap_failure_stops_capture(self):
        self.patch("CheckNpcap", lambda: False)
        discovery = mock.Mock()
        self.patch("GetInterfaces", discovery)
        namespace["CapturePackets"](([], "Router01"))
        discovery.assert_not_called()

    def test_interface_discovery_hides_windows_console(self):
        process = mock.Mock(returncode=0)
        process.communicate.return_value = (b"", b"")
        with mock.patch.object(namespace["os"], "name", "nt"):
            with mock.patch.object(namespace["subprocess"], "Popen", return_value=process) as popen:
                self.assertEqual(namespace["RunProcess"](["tshark", "-D"]), (0, b"", b""))
        self.assertEqual(popen.call_args.kwargs["creationflags"], 0x08000000)
        self.assertNotIn("shell", popen.call_args.kwargs)

    def test_capture_flow_and_failure(self):
        self.patch("CheckNpcap", lambda: True)
        self.patch("GetInterfaces", lambda: [("2", "Ethernet")])
        self.patch("SelectInterface", lambda interfaces: interfaces[0])
        self.patch("SelectCaptureFilter", lambda: ("DNS", "port 53"))
        self.patch("GetDuration", lambda: 60)
        capture = os.path.join(self.temp.name, "file.pcapng")
        with open(capture, "w"):
            pass
        received_parts = []
        self.patch("MakeCapturePath", lambda name, parts: received_parts.append(parts) or capture)
        self.patch("VerifyCaptureFile", lambda path: None)
        opened = []
        self.patch("OpenInWireshark", lambda path: opened.append(path))
        self.crt.Dialog.answers = [6, 6]
        parts = namespace["GetSessionPathParts"]()
        namespace["CapturePackets"](parts)
        self.assertEqual(received_parts, [(["Routers", "West"], "Router 01")])
        self.assertEqual(opened, [capture])
        self.assertEqual(self.tab.activated, 1)
        sent = self.tab.Screen.sent[1]
        self.assertIn("'-i' '2'", sent)
        self.assertIn("'-a' 'duration:60'", sent)
        self.assertIn("'-w' '" + capture + "'", sent)
        self.assertIn("'-f' 'port 53'", sent)
        self.tab.Screen.result = 2
        self.crt.Dialog.answers = [6]
        namespace["CapturePackets"](parts)
        self.assertIn("exit code: 2", self.crt.Dialog.messages[-1][0])
        self.assertEqual(opened, [capture])
        self.tab.Screen.MatchIndex = 0
        self.crt.Dialog.answers = [6]
        namespace["CapturePackets"](parts)
        self.assertIn("may still be running", self.crt.Dialog.messages[-1][0])
        self.assertEqual(opened, [capture])
        self.crt.tabs = []
        self.crt.Dialog.answers = []
        count = len(self.tab.Screen.sent)
        namespace["CapturePackets"](parts)
        self.assertEqual(len(self.tab.Screen.sent), count)
        self.assertIn("No connected", self.crt.Dialog.messages[-1][0])

    def test_cancel_confirmation_does_not_send(self):
        self.patch("CheckNpcap", lambda: True)
        self.patch("GetInterfaces", lambda: [("2", "Ethernet")])
        self.patch("SelectInterface", lambda interfaces: interfaces[0])
        self.patch("SelectCaptureFilter", lambda: ("All traffic", ""))
        self.patch("GetDuration", lambda: 60)
        self.crt.Dialog.answers = [7]
        namespace["CapturePackets"](([], "Router01"))
        self.assertEqual(self.tab.Screen.sent, [])

    def test_duration_validation(self):
        self.crt.Dialog.responses = ["60", "0", "86401", "oops", ""]
        self.assertEqual(namespace["GetDuration"](), 60)
        self.assertIsNone(namespace["GetDuration"]())
        self.assertIsNone(namespace["GetDuration"]())
        self.assertIsNone(namespace["GetDuration"]())
        count = len(self.crt.Dialog.messages)
        self.assertIsNone(namespace["GetDuration"]())
        self.assertEqual(count, len(self.crt.Dialog.messages))

    def test_filter_selection_and_existing_capture(self):
        self.crt.Dialog.responses = ["2"]
        self.assertEqual(namespace["SelectCaptureFilter"](), ("DNS", "port 53"))
        path = os.path.join(self.temp.name, "old capture.pcapng")
        with open(path, "wb"):
            pass
        opened = []
        self.patch("OpenInWireshark", lambda name: opened.append(name))
        self.crt.Dialog.responses = ['"' + path + '"']
        namespace["OpenExistingCapture"]()
        self.assertEqual(opened, [path])

    def test_single_action_and_cancellation(self):
        self.patch("TSHARK_EXE", __file__)
        calls = []
        self.patch("CapturePackets", lambda parts: calls.append(parts))
        self.patch("PromptChoice", lambda *args: 0)
        namespace["Main"]()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0], (["Routers", "West"], "Router 01"))
        self.patch("PromptChoice", lambda *args: None)
        namespace["Main"]()
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
