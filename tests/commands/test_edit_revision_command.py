import argparse
import unittest
from unittest import mock
from unittest.mock import patch

from tableauserverclient.server.exceptions import EndpointUnavailableError

from tabcmd.commands.datasources_and_workbooks import edit_revision_command
from tabcmd.commands.datasources_and_workbooks.edit_revision_command import EditRevisionCommand


def _args(**kwargs):
    defaults = dict(
        logging_level="info",
        workbook=None,
        datasource=None,
        project_name="Finance",
        parent_project_path=None,
        revision=None,
        notes="Rolled back bad filter",
    )
    defaults.update(kwargs)
    return argparse.Namespace(**defaults)


def _revision(number, current):
    revision = mock.MagicMock()
    revision.revision_number = number
    revision.current = current
    return revision


@patch.object(EditRevisionCommand, "get_project_by_name_and_parent_path")
@patch.object(EditRevisionCommand, "get_data_source_item")
@patch.object(EditRevisionCommand, "get_workbook_item")
@patch.object(edit_revision_command, "Session")
class EditRevisionCommandTests(unittest.TestCase):
    def _run(self, mock_session, args):
        server = mock.MagicMock(unsafe=True)
        mock_session.return_value.create_session.return_value = server
        logger = mock.MagicMock()
        with patch.object(edit_revision_command, "log", return_value=logger):
            EditRevisionCommand.run_command(args)
        return server, logger

    def test_workbook_given_revision(self, mock_session, mock_get_wb, mock_get_ds, mock_get_project):
        server, _ = self._run(mock_session, _args(workbook="Sales", revision=3))

        server.workbooks.populate_revisions.assert_not_called()
        server.workbooks.update_revision_metadata.assert_called_once_with(
            mock_get_wb.return_value, "3", "Rolled back bad filter"
        )

    def test_datasource_defaults_to_current_revision(self, mock_session, mock_get_wb, mock_get_ds, mock_get_project):
        datasource = mock_get_ds.return_value
        datasource.revisions = [_revision("1", False), _revision("2", True)]

        server, _ = self._run(mock_session, _args(datasource="Sales", notes=""))

        server.datasources.update_revision_metadata.assert_called_once_with(datasource, "2", "")

    def test_no_current_revision_exits(self, mock_session, mock_get_wb, mock_get_ds, mock_get_project):
        mock_get_wb.return_value.revisions = [_revision("1", False)]

        with self.assertRaises(SystemExit):
            self._run(mock_session, _args(workbook="Sales"))

        mock_session.return_value.create_session.return_value.workbooks.update_revision_metadata.assert_not_called()

    def test_old_server_exits_without_traceback(self, mock_session, mock_get_wb, mock_get_ds, mock_get_project):
        msg = "update_revision_metadata is not available in API version 3.29. Requires 3.30"
        logger = mock.MagicMock()
        server = mock.MagicMock(unsafe=True)
        server.assert_at_least_version.side_effect = EndpointUnavailableError(msg)
        mock_session.return_value.create_session.return_value = server

        with patch.object(edit_revision_command, "log", return_value=logger), self.assertRaises(SystemExit):
            EditRevisionCommand.run_command(_args(workbook="Sales", revision=3))

        logger.error.assert_called_once_with(msg)
        logger.exception.assert_not_called()
        status = edit_revision_command._("editrevision.status").format(3, mock_get_wb.return_value.name)
        self.assertNotIn(mock.call(status), logger.info.call_args_list)
        server.workbooks.update_revision_metadata.assert_not_called()
