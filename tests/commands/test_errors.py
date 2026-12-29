import ssl
import unittest
from unittest import mock

import requests
import urllib3

from tabcmd.commands.constants import Errors


class ErrorsTests(unittest.TestCase):
    def test_connection_error_exits_with_status_1_without_the_exit_builtin(self):
        # the `exit` builtin comes from the site module and does not exist in a PyInstaller build
        with mock.patch("builtins.exit", side_effect=NameError("exit")):
            with self.assertRaises(SystemExit) as raised:
                Errors.check_common_error_codes_and_explain(mock.MagicMock(), requests.exceptions.ConnectionError("x"))
        assert raised.exception.code == 1

    def _assert_tls_hint(self, error):
        with mock.patch("sys.stdout") as stdout:
            with self.assertRaises(SystemExit) as raised:
                Errors.check_common_error_codes_and_explain(mock.MagicMock(), error)
        assert raised.exception.code == 1
        written = "".join(call.args[0] for call in stdout.write.call_args_list)
        assert ssl.OPENSSL_VERSION in written
        assert "TLS 1.3" in written

    def test_ssl_error_explains_tls_requirement(self):
        self._assert_tls_hint(ssl.SSLError(1, "[SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] handshake failure"))

    def test_requests_ssl_error_explains_tls_requirement(self):
        self._assert_tls_hint(requests.exceptions.SSLError("handshake failure"))

    def test_connection_error_wrapping_ssl_error_explains_tls_requirement(self):
        # what requests raises: ConnectionError(MaxRetryError(reason=SSLError)), "Max retries exceeded"
        reason = urllib3.exceptions.SSLError("TLSV1_ALERT_PROTOCOL_VERSION")
        retry_error = urllib3.exceptions.MaxRetryError(None, "https://example.com", reason)  # type: ignore[arg-type]
        self._assert_tls_hint(requests.exceptions.ConnectionError(retry_error))

    def test_certificate_verification_failure_is_not_a_tls_handshake_error(self):
        error = ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed")
        assert not Errors.is_tls_handshake_error(error)
        assert not Errors.is_tls_handshake_error(requests.exceptions.SSLError(error))

    def test_plain_connection_error_is_not_a_tls_handshake_error(self):
        assert not Errors.is_tls_handshake_error(requests.exceptions.ConnectionError("refused"))

    def test_logging_failure_is_written_to_stderr(self):
        logger = mock.MagicMock()
        logger.error.side_effect = RuntimeError("logging broke")
        logger.info.side_effect = RuntimeError("logging broke")
        with mock.patch("sys.stderr") as stderr, mock.patch("sys.stdout") as stdout:
            with self.assertRaises(SystemExit):
                Errors.exit_with_error(logger, message="failed")
        written = "".join(call.args[0] for call in stderr.write.call_args_list)
        assert "Error during log call from exception" in written
        assert "Exiting..." in written
        assert "Exiting..." not in "".join(call.args[0] for call in stdout.write.call_args_list)


if __name__ == "__main__":
    unittest.main()
