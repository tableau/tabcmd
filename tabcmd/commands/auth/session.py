import getpass
import json
import logging
import os

import requests
import tableauserverclient as TSC
import urllib3
from urllib3.exceptions import InsecureRequestWarning
from urllib.parse import urlparse, urlunparse

from tabcmd.version import version
from tabcmd.commands.constants import Errors
from tabcmd.execution.localize import _
from tabcmd.execution.logger_config import log

from typing import Dict, Any, Optional


class Session:
    """
    Session class handles all authentication related work
    """

    TOKEN_CRED_TYPE = "token"
    PASSWORD_CRED_TYPE = "password"

    TOKEN_CRED_TYPE = "token"
    PASSWORD_CRED_TYPE = "password"

    def __init__(self):
        self.username: Optional[str] = None
        # we don't store the password
        self.user_id: Optional[str] = None
        self.auth_token: Optional[str] = None
        self.token_name: Optional[str] = None
        self.token_value: Optional[str] = None
        self.password_file: Optional[str] = None
        self.token_file: Optional[str] = None
        self.site_name: Optional[str] = None  # The site name, e.g 'alpodev'
        self.site_id: Optional[str] = None  # The site id, e.g 'abcd-1234-1234-1244-1234'
        self.server_url: Optional[str] = None
        self.last_command: Optional[str] = None  # for when we have to renew the session then re-try
        self.last_login_using: Optional[str] = None

        self.no_prompt: bool = False
        self.certificate: Optional[str] = None
        self.no_certcheck: bool = False
        self.no_proxy: bool = False
        self.proxy: Optional[str] = None
        self.timeout: Optional[int] = None

        self.logging_level: str = "info"
        self.logger = log(__name__, self.logging_level)  # instantiate here mostly for tests
        self._read_from_json()
        self.tableau_server: Optional[TSC.Server] = None  # this one is an object that doesn't get persisted in the file

    # called before we connect to the server
    # generally, we don't want to overwrite stored data with nulls
    def _update_session_data(self, args):
        # user id and site id are never passed in as args
        # last_login_using and tableau_server are internal data
        # self.command = args.???
        server_base_url = self._get_server_base_url(args.server) if args.server else None
        new_site_name = args.site_name or ("" if args.server is not None else self.site_name)
        # saved login details belong to the saved server and site: don't send them to a different one
        if server_base_url and self.server_url and not self._is_same_server(server_base_url, self.server_url):
            self._clear_saved_login()
        elif Session._normalise_site_name(new_site_name) != Session._normalise_site_name(self.site_name):
            self._clear_saved_login()
        self.username = args.username or self.username or ""
        self.username = self.username.lower()
        self.server_url = server_base_url or self.server_url or "http://localhost"
        self.server_url = self.server_url.lower()
        if args.server is not None:
            self.site_name = None
        self.site_name = args.site_name or self.site_name or ""
        # site content URLs are case-sensitive, so the name is kept as given
        if self.site_name.lower() == "default":
            self.site_name = ""
        self.logging_level = args.logging_level or self.logging_level
        self.password_file = args.password_file or self.password_file
        self.token_file = args.token_file or self.token_file
        self.token_name = args.token_name or self.token_name
        self.token_value = args.token_value or self.token_value

        self.no_prompt = args.no_prompt  # have to set this on every call?
        self.certificate = args.certificate or self.certificate
        self.no_certcheck = args.no_certcheck  # have to set this on every call?
        self.no_proxy = args.no_proxy  # have to set this on every call?
        self.proxy = args.proxy or self.proxy
        self.timeout = self.timeout_as_integer(self.logger, args.timeout, self.timeout)

    @staticmethod
    def _is_same_server(server_base_url: str, saved_server_url) -> bool:
        # an unreadable saved value counts as a different server
        if not isinstance(saved_server_url, str):
            return False
        saved = urlparse(saved_server_url)
        saved_base_url = urlunparse((saved.scheme or "https", saved.netloc or saved.path.split("/")[0], "", "", "", ""))
        return server_base_url.lower() == saved_base_url.lower()

    @staticmethod
    def _normalise_site_name(site_name) -> str:
        site_name = site_name.strip() if isinstance(site_name, str) else ""
        return "" if site_name.lower() == "default" else site_name

    def _clear_saved_login(self):
        self.username = None
        self.user_id = None
        self.auth_token = None
        self.token_name = None
        self.token_value = None
        self.token_file = None
        self.password_file = None
        self.site_name = None
        self.site_id = None
        self.last_login_using = None

    @staticmethod
    def timeout_as_integer(logger, option_1, option_2):
        result = None
        if option_1:
            try:
                result = int(option_1)
            except Exception as anyE:
                result = 0
        if option_2 and (not result or result <= 0):
            try:
                result = int(option_2)
            except Exception as anyE:
                result = 0
        if not option_1 and not option_2:
            logger.debug(_("setsetting.status").format("timeout", "None"))
        elif not result or result <= 0:
            logger.warning(_("sessionoptions.errors.bad_timeout").format("--timeout", result))
        return result or 0

    @staticmethod
    def _read_password_from_file(filename, logger=None):
        _logger = logger or logging.getLogger(__name__)
        credential = None
        try:
            with open(str(filename), "r") as file_contents:
                reader = file_contents.readlines()
                for row in reader:
                    credential = row
        except IOError as e:
            Errors.exit_with_error(
                _logger,
                message=_("session.errors.password_file_not_found").format(filename),
                exception=e,
            )
        return credential

    def _allow_prompt(self):
        try:
            return not self.no_prompt
        except Exception:
            return True

    def _create_new_credential(self, password, credential_type):
        if password is None:
            if self.password_file:
                if not os.path.isfile(self.password_file):
                    Errors.exit_with_error(
                        self.logger,
                        message=_("session.errors.password_file_not_found").format(self.password_file),
                    )
                password = Session._read_password_from_file(self.password_file, self.logger)
                if not password:
                    Errors.exit_with_error(self.logger, _("session.errors.missing_arguments").format(""))
            elif self._allow_prompt():
                password = getpass.getpass(_("session.password"))
            else:
                Errors.exit_with_error(self.logger, _("session.errors.script_no_password"))

        if credential_type == Session.PASSWORD_CRED_TYPE and self.username and password:
            credentials = TSC.TableauAuth(self.username, password, site_id=self.site_name)
            self.last_login_using = "username"
            return credentials
        elif credential_type == Session.TOKEN_CRED_TYPE and self.token_name:
            credentials = self._create_new_token_credential()
            return credentials
        else:
            Errors.exit_with_error(self.logger, _("session.errors.missing_arguments").format(""))

    def _create_new_token_credential(self):
        if self.token_value:
            token = self.token_value
        elif self.token_file:
            if not os.path.isfile(self.token_file):
                Errors.exit_with_error(
                    self.logger,
                    message=_("session.errors.token_file_not_found").format(self.token_file),
                )
            token = Session._read_password_from_file(self.token_file, self.logger)
            if not token:
                Errors.exit_with_error(self.logger, _("session.errors.missing_arguments").format("token"))
        elif self._allow_prompt():
            token = getpass.getpass("Token:")
        else:
            Errors.exit_with_error(self.logger, _("session.errors.missing_arguments").format("token"))

        if self.token_name and token:
            credentials = TSC.PersonalAccessTokenAuth(self.token_name, token, site_id=self.site_name)
            self.last_login_using = "token"
            return credentials
        else:
            Errors.exit_with_error(self.logger, _("session.errors.missing_arguments").format("token name"))

    def _open_connection_with_opts(self) -> TSC.Server:
        self.logger.debug("Setting up request options")
        http_options: Dict[str, Any] = {"headers": {"User-Agent": "Tabcmd/{}".format(version)}}

        if self.no_certcheck:
            http_options["verify"] = False
            urllib3.disable_warnings(category=InsecureRequestWarning)

        """
           Do we want to do the same format check as old tabcmd?
           For now I think we can trust requests to handle a bad proxy
           Pattern pattern = Pattern.compile("([^:]*):([0-9]*)");           
           if not matches:
               throw new ReportableException(m_i18n.getString("sessionoptions.errors.bad_proxy_format", proxyArg));
        """
        if self.proxy:
            self.logger.debug("Setting proxy: {}".format(self.proxy))
            # requests picks the proxy by the URL scheme, so https servers (e.g. Tableau Cloud) need their own key
            proxies = {"http": self.proxy, "https": self.proxy}
            http_options["proxies"] = proxies
        if self.no_proxy:
            # override any proxy that was set
            http_options["proxies"] = None

        if self.timeout:
            http_options["timeout"] = self.timeout

        if self.certificate:
            http_options["cert"] = self.certificate

        try:
            self.logger.debug(http_options)
            # this is the only place we open a connection to the server
            # so the request options are all set for the session now
            tableau_server = TSC.Server(self.server_url, http_options=http_options)

        except Exception as e:
            self.logger.debug(
                "Connection args: server {}, site {}, proxy {}/no-proxy {}, cert {}".format(
                    self.server_url, self.site_name, self.proxy, self.no_proxy, self.certificate
                )
            )
            Errors.exit_with_error(self.logger, "Failed to connect to server", e)

        self.logger.debug("Finished setting up connection")
        return tableau_server

    def _verify_server_connection_unauthed(self):
        if not self.tableau_server:
            Errors.exit_with_error(self.logger, "No server connection available")

        assert self.tableau_server is not None  # Type hint for mypy
        try:
            self.tableau_server.use_server_version()
        except requests.exceptions.ReadTimeout as timeout_error:
            Errors.exit_with_error(
                self.logger,
                message="Timed out after {} seconds attempting to connect to server".format(self.timeout),
                exception=timeout_error,
            )
        except requests.exceptions.RequestException as requests_error:
            Errors.exit_with_error(
                self.logger, message="Error attempting to connect to the server", exception=requests_error
            )
        except Exception as e:
            Errors.exit_with_error(self.logger, exception=e)

    def _create_new_connection(self) -> TSC.Server:
        self._print_server_info()
        self.logger.info(_("session.connecting"))
        try:
            self.tableau_server = self._open_connection_with_opts()
        except Exception as e:
            Errors.exit_with_error(self.logger, "Failed to connect to server", exception=e)

        if not self.tableau_server:
            Errors.exit_with_error(self.logger, "Failed to create server connection")

        assert self.tableau_server is not None  # Type hint for mypy
        return self.tableau_server

    def _read_existing_state(self):
        if self._json_exists():
            self._read_from_json()

    def _print_server_info(self):
        self.logger.info("  Server: {}".format(self.server_url))
        if self.proxy:
            self.logger.info("  Proxy: {}".format(self.proxy))
        if self.username:
            self.logger.info("  Username: {}".format(self.username))
        if self.certificate:
            self.logger.info("  Certificate: {}".format(self.certificate))
        else:
            self.logger.info("  Token Name: {}".format(self.token_name))
        site_display_name = self.site_name or "Default Site"
        self.logger.info(_("dataconnections.classes.tableau_server_site") + ": {}".format(site_display_name))

    # side-effect: sets self.username
    def _validate_existing_signin(self):
        # when do these two messages show up? self.logger.info(_("session.auto_site_login"))
        try:
            if self.tableau_server and self.tableau_server.is_signed_in() and self.user_id:
                server_user = self.tableau_server.users.get_by_id(self.user_id).name
                if not self.username:
                    self.logger.debug("Fetched user details from server")
                    self.username = server_user

                return self.tableau_server
        except TSC.ServerResponseError as e:
            self.logger.info(_("publish.errors.unexpected_server_response").format(e))
        except Exception as e:
            self.logger.info(_("errors.internal_error.request.message").format(e))
        return None

    # server connection created, not yet logged in
    def _sign_in(self, tableau_auth) -> TSC.Server:
        if not self.tableau_server:
            Errors.exit_with_error(self.logger, "No server connection available for sign in")

        self.logger.info(_("session.login"))
        self.logger.debug(_("session.login") + (self.server_url or ""))
        self.logger.debug(_("listsites.output").format("", self.username or self.token_name, self.site_name))
        assert self.tableau_server is not None  # Type hint for mypy
        try:
            self.tableau_server.auth.sign_in(tableau_auth)  # it's the same call for token or user-pass
        except Exception as e:
            Errors.exit_with_error(self.logger, exception=e)
        try:
            self.site_id = self.tableau_server.site_id
            self.user_id = self.tableau_server.user_id
            self.auth_token = self.tableau_server._auth_token
            success = self._validate_existing_signin()
        except Exception as e:
            Errors.exit_with_error(self.logger, exception=e)
        if success:
            self.logger.info(_("common.output.succeeded"))
        else:
            Errors.exit_with_error(self.logger, message="Sign in failed")

        return self.tableau_server

    def _get_saved_credentials(self):
        if self.last_login_using == "username":
            credentials = self._create_new_credential(None, Session.PASSWORD_CRED_TYPE)
        elif self.last_login_using == "token":
            credentials = self._create_new_token_credential()
        else:
            return None

        return credentials

    def _restore_saved_session(self) -> Optional[TSC.Server]:
        # Fixes #463: without this, tabcmd <cmd> after a successful `tabcmd login`
        # falls into _get_saved_credentials() -> getpass.getpass() and hangs silently
        # in any non-TTY context. Reattach to the token saved in tableau_auth.json instead.
        if not (self.auth_token and self.site_id and self.user_id and self.server_url):
            return None
        try:
            server = self._open_connection_with_opts()
        except Exception as e:
            # Log the exception class only; the message can include the request URL and
            # in some code paths downstream would echo request bodies. Class name is
            # enough for a fallback-diagnostic breadcrumb.
            self.logger.debug("Could not open connection to reuse saved session ({})".format(type(e).__name__))
            return None
        server._set_auth(self.site_id, self.user_id, self.auth_token)
        try:
            # use_server_version negotiates the REST API version TSC hard-codes into
            # subsequent endpoint URLs; required, not merely informational.
            server.use_server_version()
            # Probe a user-scoped endpoint so an expired token surfaces here rather
            # than later inside a publish() body.
            server.users.get_by_id(self.user_id)
        except Exception as e:
            # See note above: exception class only, no str(e).
            self.logger.debug("Saved auth token no longer valid ({}); will re-authenticate".format(type(e).__name__))
            return None
        # Match tabcmd classic's on-reuse banner (Continuing previous session + server info)
        # so users retain visual confirmation of which server/site each subcommand hits.
        self.logger.info(_("session.continuing_session"))
        self._print_server_info()
        self.tableau_server = server
        return server

    # external entry point:
    def create_session(self, args, logger):
        signed_in_object = None
        # pull out cached info from json, then overwrite with new args if available
        self._read_existing_state()
        self._update_session_data(args)
        self.logging_level = args.logging_level or self.logging_level
        self.logger = logger or log(self.__class__.__name__, self.logging_level)

        credentials = None
        if args.password or args.password_file:
            self._end_session()
            # we don't save the password anywhere, so we pass it along directly
            credentials = self._create_new_credential(args.password, Session.PASSWORD_CRED_TYPE)
        elif args.token_value or args.token_file:
            self._end_session()
            credentials = self._create_new_token_credential()
        elif args.username and not self.tableau_server:
            # username given but no password/token and no active session: prompt for password
            credentials = self._create_new_credential(None, Session.PASSWORD_CRED_TYPE)
        else:  # no login arguments given - look for saved info
            # maybe we're already signed in!
            if self.tableau_server:
                self.logger.info(_("session.continuing_session"))
                signed_in_object = self._validate_existing_signin()

            # Reattach to the token saved on disk by an earlier `tabcmd login`
            # before falling back to _get_saved_credentials, which would prompt
            # for a password we don't have. Fixes #463.
            if not signed_in_object:
                signed_in_object = self._restore_saved_session()

            if not signed_in_object:
                credentials = self._get_saved_credentials()

        if credentials and not signed_in_object:
            self.logger.debug("Signin details found:")
            self.tableau_server = self._create_new_connection()
            self._verify_server_connection_unauthed()
            signed_in_object = self._sign_in(credentials)

        if not signed_in_object:
            message = "Run 'tabcmd login -h' for details on required arguments"
            Errors.exit_with_error(self.logger, _("session.errors.missing_arguments").format(message))
        if args.no_cookie:
            self._remove_json()
        else:
            self._save_session_to_json()
        return signed_in_object

    def end_session_and_clear_data(self):
        self._end_session()
        self.logger.info(_("session.logout"))
        self._clear_data()

    def _end_session(self):
        if self.tableau_server:
            self.tableau_server.auth.sign_out()
            self.tableau_server = None

    def _clear_data(self):
        self._remove_json()
        self.username = None
        self.user_id = None
        self.auth_token = None
        self.token_name = None
        self.token_value = None
        self.site_name = None
        self.site_id = None
        self.server_url = None
        self.last_login_using = None
        self.password_file = None
        self.token_file = None

        self.last_command = None
        self.tableau_server = None

        self.certificate = None
        self.no_certcheck = False
        self.no_proxy = False
        self.proxy = None
        self.timeout = None
        self.no_prompt = False

    # json file functions ----------------------------------------------------
    # These should be moved into a separate class
    def _get_file_path(self):
        home_path = os.path.expanduser("~")
        file_path = os.path.join(home_path, "tableau_auth.json")
        return file_path

    def _read_from_json(self):
        if not self._json_exists():
            return
        file_path = self._get_file_path()
        content = None
        try:
            with open(str(file_path), "r") as file_contents:
                data = json.load(file_contents)
                if data is None or data == {}:
                    return
                content = data["tableau_auth"]
                if content is None:
                    return
                self._save_data_from_json(content)
        except json.JSONDecodeError as e:
            self._wipe_bad_json(e, "Error reading data from session file")
        except IOError as e:
            self._wipe_bad_json(e, "Error reading session file")
        except AttributeError as e:
            self._wipe_bad_json(e, "Error parsing session details from file")
        except Exception as e:
            self._wipe_bad_json(e, "Unexpected error reading session details from file")

    def _save_data_from_json(self, content):
        try:
            auth = content[0]
            if auth is None:
                self._wipe_bad_json(ValueError(), "Empty session file")
            self.auth_token = auth["auth_token"]
            self.server_url = auth["server"]
            self.site_name = auth["site_name"]
            self.site_id = auth["site_id"]
            self.username = auth["username"]
            self.user_id = auth["user_id"]
            self.token_name = auth["personal_access_token_name"]
            self.token_value = auth["personal_access_token"]
            self.last_login_using = auth["last_login_using"]
            self.password_file = auth["password_file"]
            self.token_file = auth["token_file"]
            self.no_prompt = auth["no_prompt"]
            self.no_certcheck = auth["no_certcheck"]
            self.certificate = auth["certificate"]
            self.no_proxy = auth["no_proxy"]
            self.proxy = auth["proxy"]
            self.timeout = auth["timeout"]
        except AttributeError as e:
            self._wipe_bad_json(e, "Unrecognized attribute in session file")
        except Exception as e:
            self._wipe_bad_json(e, "Failed to load session file")

    def _wipe_bad_json(self, e, message):
        self.logger.debug(message + ": " + e.__str__())
        self.logger.info(_("session.new_session"))
        self._remove_json()

    def _json_exists(self):
        # todo: make this location configurable
        home_path = os.path.expanduser("~")
        file_path = os.path.join(home_path, "tableau_auth.json")
        return os.path.exists(file_path)

    def _save_session_to_json(self):
        try:
            data = self._serialize_for_save()
            self._save_file(data)
        except Exception as e:
            self._wipe_bad_json(e, "Failed to save session file")

    def _save_file(self, data: Dict[str, Any]) -> None:
        file_path = self._get_file_path()
        with open(str(file_path), "w") as f:
            json.dump(data, f)

    def _serialize_for_save(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"tableau_auth": []}
        data["tableau_auth"].append(
            {
                "auth_token": self.auth_token,
                "server": self.server_url,
                "username": self.username,
                "user_id": self.user_id,
                "site_name": self.site_name,
                "site_id": self.site_id,
                "personal_access_token_name": self.token_name,
                "personal_access_token": self.token_value,
                "last_login_using": self.last_login_using,
                "password_file": self.password_file,
                "token_file": self.token_file,
                "no_prompt": self.no_prompt,
                "no_certcheck": self.no_certcheck,
                "certificate": self.certificate,
                "no_proxy": self.no_proxy,
                "proxy": self.proxy,
                "timeout": self.timeout,
            }
        )
        return data

    def _remove_json(self):
        file_path = ""
        try:
            if not self._json_exists():
                return
            file_path = self._get_file_path()
            self._save_file({})
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            message = "Error clearing session data from {}: check and remove manually".format(file_path)
            self.logger.error(message)
            self.logger.error(e)

    def _get_server_base_url(self, url: str):
        try:
            parsed = urlparse(url)
            scheme = parsed.scheme or "https"

            # If netloc is empty, treat path as netloc and discard any extra path
            netloc = parsed.netloc or parsed.path.split("/")[0]  # Keep only the domain
            return urlunparse((scheme, netloc, "", "", "", ""))
        except Exception as e:
            Errors.exit_with_error(self.logger, exception=e)
