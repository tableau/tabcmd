import argparse
import unittest
import unittest.mock as mock
from tabcmd.execution.logger_config import *
from tabcmd.execution.tabcmd_controller import TabcmdController


class ExecutionTests(unittest.TestCase):
    @mock.patch("sys.argv", [""])
    def test_launch(self):
        parser = TabcmdController.initialize()
        TabcmdController.run(parser, ["help"])

    def test_version_output_includes_openssl_version(self):
        import io
        import ssl
        from contextlib import redirect_stdout

        parser = TabcmdController.initialize()
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            parser.parse_args(["--version"])
        assert ssl.OPENSSL_VERSION in out.getvalue()

    @mock.patch.dict("os.environ", {"COLUMNS": "40"})
    def test_version_output_is_not_wrapped(self):
        import io
        import ssl
        from contextlib import redirect_stdout

        parser = TabcmdController.initialize()
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            parser.parse_args(["--version"])
        assert "OpenSSL: " + ssl.OPENSSL_VERSION in out.getvalue()

    def test_initialize(self):
        TabcmdController.initialize()

    @mock.patch("sys.argv", "")
    def test_no_inputs_exits(self):
        fake_parser = mock.MagicMock(argparse.ArgumentParser)
        with self.assertRaises(SystemExit):
            TabcmdController.run(fake_parser, None)

    def test_invalid_command_exits(self):
        parser = TabcmdController.initialize()
        # alerts and exits during parse_args
        with self.assertRaises(SystemExit):
            TabcmdController.run(parser, ["boo", "--language", "fr"])

    def test_launch_languages_succeeds(self):
        parser = TabcmdController.initialize()
        # fails to connect to server...
        with self.assertRaises(SystemExit):
            TabcmdController.run(parser, ["listsites", "--language", "fr"])

    def test_config_logger(self):
        configure_log("log_name", "DEBUG")
        configure_log("log_name", "INFO")
        configure_log("log_name", "ERROR")

    def test_get_logger(self):
        log("testing", "DEBUG")
