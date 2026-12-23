import logging
import unittest
import tableauserverclient as TSC
from tableauserverclient.server.exceptions import EndpointUnavailableError
from ..assets import mock_data
from unittest.mock import *
from unittest import mock
from tabcmd.commands.datasources_and_workbooks.publish_command import PublishCommand
from tabcmd.commands.datasources_and_workbooks import publish_command

from ..assets.mock_data import set_up_mock_args, set_up_mock_file, set_up_mock_path, set_up_mock_server

mock_args = set_up_mock_args()
mock_logger = mock.MagicMock()


# mock the module as it is imported *when used*
@patch("tabcmd.commands.datasources_and_workbooks.publish_command.Session", autospec=True)
@patch("tabcmd.commands.datasources_and_workbooks.publish_command.glob.glob", return_value=["one.twbx", "two.hyper"])
@patch("tabcmd.commands.datasources_and_workbooks.publish_command.os.path", autospec=True)
class PublishCommandTests(unittest.TestCase):
    def test_publish(self, mock_path, mock_glob, mock_session):
        # TODO move to init method
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)

        mock_args.overwrite = False
        mock_args.filename = "existing_file.twbx"
        mock_args.project_name = "project-name"
        mock_args.parent_project_path = "projects"
        mock_args.name = ""
        mock_args.tabbed = True
        mock_args.db_username = None
        mock_args.oauth_username = None
        mock_args.append = False
        mock_args.replace = False
        mock_args.thumbnail_username = None
        mock_args.thumbnail_group = None
        mock_args.skip_connection_check = False
        mock_args.revision_notes = None
        PublishCommand.run_command(mock_args)
        mock_session.internal_server.workbooks.publish.assert_called()

    def test_publish_workbook_sends_revision_notes(self, mock_path, mock_glob, mock_session):
        server = mock.MagicMock()
        mock_args.name = "wb"
        mock_args.tabbed = False
        mock_args.thumbnail_group = None
        mock_args.skip_connection_check = False
        mock_args.revision_notes = "Q4 targets"
        PublishCommand.publish_workbook_file(
            mock_args, mock_logger, server, "project-id", "wb.twbx", TSC.Server.PublishMode.CreateNew, None
        )
        published_item = server.workbooks.publish.call_args.args[0]
        self.assertEqual(published_item.revision_notes, "Q4 targets")

    def test_publish_datasource_sends_revision_notes(self, mock_path, mock_glob, mock_session):
        server = mock.MagicMock()
        mock_args.name = "ds"
        mock_args.use_tableau_bridge = False
        mock_args.revision_notes = "Q4 targets"
        PublishCommand.publish_datasource_file(
            mock_args, mock_logger, server, "project-id", "ds.tdsx", TSC.Server.PublishMode.CreateNew, None
        )
        published_item = server.datasources.publish.call_args.args[0]
        self.assertEqual(published_item.revision_notes, "Q4 targets")

    def test_publish_revision_notes_on_old_server_exits_without_traceback(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        set_up_mock_path(mock_path)
        mock_args.project_name = "project-name"
        mock_args.parent_project_path = "projects"
        mock_args.db_username = None
        mock_args.oauth_username = None
        mock_args.overwrite = False
        mock_args.append = False
        mock_args.replace = False
        msg = "revision_notes is not available in API version 3.29. Requires 3.30"
        for extension, method in [
            ("twbx", "publish_workbook_file"),
            ("hyper", "publish_datasource_file"),
        ]:
            with self.subTest(method):
                mock_args.filename = "existing_file." + extension
                mock_path.splitext = lambda x, ext=extension: ["file", ext]
                logger = mock.MagicMock()
                with (
                    patch.object(publish_command, "log", return_value=logger),
                    patch.object(PublishCommand, method, side_effect=EndpointUnavailableError(msg)),
                ):
                    with self.assertRaises(SystemExit):
                        PublishCommand.run_command(mock_args)
                logger.error.assert_called_once_with(msg)
                logger.exception.assert_not_called()

    def test_publish_with_creds(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)

        mock_args.overwrite = False
        mock_args.append = True
        mock_args.replace = False

        mock_args.filename = "existing_file.twbx"
        mock_args.project_name = "project-name"
        mock_args.parent_project_path = "projects"
        mock_args.name = ""
        mock_args.tabbed = True

        mock_args.db_username = "username"
        mock_args.db_password = "oauth_u"
        mock_args.db_server = "db.example.com"
        mock_args.save_db_password = True
        mock_args.oauth_username = None
        mock_args.embed = False

        mock_args.thumbnail_username = None
        mock_args.thumbnail_group = None
        mock_args.skip_connection_check = False
        mock_args.revision_notes = None

        PublishCommand.run_command(mock_args)
        mock_session.internal_server.workbooks.publish.assert_called()

        call_kwargs = mock_session.internal_server.workbooks.publish.call_args.kwargs
        connections = call_kwargs["connections"]
        self.assertEqual(len(connections), 1)
        self.assertEqual(connections[0].server_address, "db.example.com")

    def test_publish_with_db_username_missing_db_server_exits(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)

        mock_args.overwrite = False
        mock_args.append = True
        mock_args.replace = False

        mock_args.filename = "existing_file.twbx"
        mock_args.project_name = "project-name"
        mock_args.parent_project_path = "projects"
        mock_args.name = ""
        mock_args.tabbed = True

        mock_args.db_username = "username"
        mock_args.db_password = "password"
        mock_args.db_server = None
        mock_args.save_db_password = True
        mock_args.oauth_username = None
        mock_args.embed = False

        mock_args.thumbnail_username = None
        mock_args.thumbnail_group = None
        mock_args.skip_connection_check = False
        mock_args.revision_notes = None

        with self.assertRaises(SystemExit):
            PublishCommand.run_command(mock_args)
        mock_session.internal_server.workbooks.publish.assert_not_called()

    def test_publish_with_oauth_username_missing_db_server_exits(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)

        mock_args.overwrite = False
        mock_args.append = True
        mock_args.replace = False

        mock_args.filename = "existing_file.twbx"
        mock_args.project_name = "project-name"
        mock_args.parent_project_path = "projects"
        mock_args.name = ""
        mock_args.tabbed = True

        mock_args.db_username = None
        mock_args.db_password = None
        mock_args.db_server = None
        mock_args.save_db_password = False
        mock_args.oauth_username = "oauth_user"
        mock_args.save_oauth = True
        mock_args.embed = False

        mock_args.thumbnail_username = None
        mock_args.thumbnail_group = None
        mock_args.skip_connection_check = False
        mock_args.revision_notes = None

        with self.assertRaises(SystemExit):
            PublishCommand.run_command(mock_args)
        mock_session.internal_server.workbooks.publish.assert_not_called()

    def test_publish_folder_with_missing_db_server_exits_before_any_publish(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)
        mock_path.isfile = lambda x: False
        mock_glob.return_value = ["one.tdsx", "two.twbx"]

        mock_args.filename = "directory"
        mock_args.filetype = None
        mock_args.db_username = "username"
        mock_args.oauth_username = None
        mock_args.db_server = None

        with self.assertRaises(SystemExit):
            PublishCommand.run_command(mock_args)

        mock_session.create_session.assert_not_called()
        mock_session.internal_server.workbooks.publish.assert_not_called()

    def test_publish_with_oauth_creds(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)

        mock_args.overwrite = False
        mock_args.append = True
        mock_args.replace = False

        mock_args.filename = "existing_file.twbx"
        mock_args.project_name = "project-name"
        mock_args.parent_project_path = "projects"
        mock_args.name = ""
        mock_args.tabbed = True

        mock_args.db_username = None
        mock_args.db_password = None
        mock_args.save_db_password = False
        mock_args.oauth_username = "oauth_user"
        mock_args.save_oauth = True
        mock_args.db_server = "db.example.com"
        mock_args.embed = False

        mock_args.thumbnail_username = None
        mock_args.thumbnail_group = None
        mock_args.skip_connection_check = False
        mock_args.revision_notes = None

        PublishCommand.run_command(mock_args)
        mock_session.internal_server.workbooks.publish.assert_called()

        call_kwargs = mock_session.internal_server.workbooks.publish.call_args.kwargs
        connections = call_kwargs["connections"]
        self.assertEqual(len(connections), 1)
        self.assertEqual(connections[0].server_address, "db.example.com")

    def test_publish_datasource_with_db_username_no_db_server(self, mock_path, mock_glob, mock_session):
        # Datasource publishes send credentials via _add_credentials_element on the TSC side,
        # which does not require server_address. --db-server must not be required here.
        set_up_mock_server(mock_session)
        # set_up_mock_server only wires .workbooks on the mocked server (TSC.Server class-spec
        # doesn't expose instance attributes from __init__); wire .datasources by hand.
        mock_session.internal_server.datasources = mock.MagicMock()
        mock_path = set_up_mock_path(mock_path)
        # set_up_mock_path hardcodes splitext -> [_, 'twbx']; override so extension routing
        # actually sees a datasource here.
        mock_path.splitext = lambda x: ["file", "tdsx"]

        mock_args.overwrite = False
        mock_args.append = True
        mock_args.replace = False

        mock_args.filename = "existing_file.tdsx"
        mock_args.project_name = "project-name"
        mock_args.parent_project_path = "projects"
        mock_args.name = ""
        mock_args.tabbed = True

        mock_args.db_username = "username"
        mock_args.db_password = "password"
        mock_args.db_server = None
        mock_args.save_db_password = True
        mock_args.oauth_username = None
        mock_args.embed = False
        mock_args.use_tableau_bridge = False

        mock_args.thumbnail_username = None
        mock_args.thumbnail_group = None
        mock_args.skip_connection_check = False
        mock_args.revision_notes = None

        PublishCommand.run_command(mock_args)
        mock_session.internal_server.datasources.publish.assert_called()
        mock_session.internal_server.workbooks.publish.assert_not_called()

    # regression test: the --description value must actually end up on the WorkbookItem
    # that gets published, not just be parsed into args (see PR #448 review feedback)
    def test_publish_with_description_sets_workbook_description(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)

        mock_args.overwrite = False
        mock_args.filename = "existing_file.twbx"
        mock_args.project_name = "project-name"
        mock_args.parent_project_path = "projects"
        mock_args.name = ""
        mock_args.tabbed = True
        mock_args.db_username = None
        mock_args.oauth_username = None
        mock_args.append = False
        mock_args.replace = False
        mock_args.thumbnail_username = None
        mock_args.thumbnail_group = None
        mock_args.skip_connection_check = False
        mock_args.description = "My workbook description"

        PublishCommand.run_command(mock_args)

        published_workbook = mock_session.internal_server.workbooks.publish.call_args[0][0]
        self.assertEqual(published_workbook.description, "My workbook description")

    # same regression, but for the datasource publish path (publish_command.py line ~198).
    # calls publish_datasource_file directly: run_command dispatches by file extension via
    # the class-patched os.path, which these tests also stub out, so it can't be relied on
    # to route a .tdsx through the datasource branch here.
    def test_publish_with_description_sets_datasource_description(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)

        mock_server = mock_session.internal_server
        mock_server.datasources = MagicMock()
        mock_server.datasources.publish = MagicMock(return_value=mock_data.create_fake_item())

        mock_args.name = ""
        mock_args.use_tableau_bridge = False
        mock_args.description = "My datasource description"

        PublishCommand.publish_datasource_file(
            args=mock_args,
            logger=mock_logger,
            server=mock_server,
            project_id="fake-project-id",
            str_filename="existing_file.tdsx",
            publish_mode=TSC.Server.PublishMode.CreateNew,
            credentials=None,
        )

        published_datasource = mock_server.datasources.publish.call_args[0][0]
        self.assertEqual(published_datasource.description, "My datasource description")

    def test_publish_workbook_file_empty_description_is_preserved(self, mock_path, mock_glob, mock_session):
        server = mock.MagicMock()
        args = mock.MagicMock(
            thumbnail_group=None, thumbnail_username=None, name="wb", tabbed=False, skip_connection_check=False
        )
        args.description = ""
        PublishCommand.publish_workbook_file(args, mock_logger, server, "proj-id", "f.twbx", "Overwrite", None)
        assert server.workbooks.publish.call_args[0][0].description == ""

    def test_publish_workbook_file_no_description(self, mock_path, mock_glob, mock_session):
        server = mock.MagicMock()
        args = mock.MagicMock(
            thumbnail_group=None, thumbnail_username=None, name="wb", tabbed=False, skip_connection_check=False
        )
        args.description = None
        PublishCommand.publish_workbook_file(args, mock_logger, server, "proj-id", "f.twbx", "CreateNew", None)
        assert server.workbooks.publish.call_args[0][0].description is None

    def test_publish_datasource_file_empty_description_is_preserved(self, mock_path, mock_glob, mock_session):
        server = mock.MagicMock()
        args = mock.MagicMock(use_tableau_bridge=False)
        args.name = "ds"
        args.description = ""
        PublishCommand.publish_datasource_file(args, mock_logger, server, "proj-id", "f.tdsx", "Overwrite", None)
        assert server.datasources.publish.call_args[0][0].description == ""

    def test_get_files_to_publish_twbx(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)
        mock_args.filename = "existing.twbx"
        expected = ["existing.twbx"]
        actual = PublishCommand.get_files_to_publish(mock_args, logging)
        assert actual == expected

    # if the filename given is a directory, publish all relevant files in the directory to the server
    def test_get_files_to_publish_folder(self, mock_path, mock_glob, mock_session):
        set_up_mock_server(mock_session)
        mock_path = set_up_mock_path(mock_path)
        mock_path.isfile = lambda x: False  # this time it is a directory

        mock_args.filename = "directory"
        mock_args.filetype = None
        expected = ["directory/one.twbx", "directory/two.hyper"]
        actual = PublishCommand.get_files_to_publish(mock_args, logging)
        assert actual == expected

    def test_default_publish_mode(self, mock_path, mock_glob, mock_session):
        mock_args.replace = False
        mock_args.append = False
        mock_args.overwrite = False

        publish_mode = publish_command.PublishCommand.get_publish_mode(mock_args, mock_logger)
        self.assertEqual(publish_mode, TSC.Server.PublishMode.CreateNew)

    def test_replace_publish_mode(self, mock_path, mock_glob, mock_session):
        mock_args.replace = True
        mock_args.append = False
        mock_args.overwrite = False

        publish_mode = publish_command.PublishCommand.get_publish_mode(mock_args, mock_logger)
        self.assertEqual(publish_mode, TSC.Server.PublishMode.Replace)

    def test_append_publish_mode(self, mock_path, mock_glob, mock_session):
        mock_args.replace = False
        mock_args.append = True
        mock_args.overwrite = False

        publish_mode = publish_command.PublishCommand.get_publish_mode(mock_args, mock_logger)
        self.assertEqual(publish_mode, TSC.Server.PublishMode.Append)

    def test_overwrite_publish_mode(self, mock_path, mock_glob, mock_session):
        mock_args.replace = False
        mock_args.append = False
        mock_args.overwrite = True

        publish_mode = publish_command.PublishCommand.get_publish_mode(mock_args, mock_logger)
        self.assertEqual(publish_mode, TSC.Server.PublishMode.Overwrite)

    def test_invalid_combination_of_modes(self, mock_path, mock_glob, mock_session):
        mock_args.replace = True
        mock_args.append = True
        mock_args.overwrite = False

        with self.assertRaises(SystemExit):
            publish_command.PublishCommand.get_publish_mode(mock_args, mock_logger)
