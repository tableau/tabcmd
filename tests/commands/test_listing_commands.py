import argparse
import csv
import datetime
import io
from unittest.mock import MagicMock, patch

from tableauserverclient.server.exceptions import EndpointUnavailableError

from tabcmd.commands.site.list_command import ListCommand
from tabcmd.commands.site.list_sites_command import ListSiteCommand

import unittest
from unittest import mock

mock_args = argparse.Namespace()
mock_logger = mock.MagicMock()

fake_item = mock.MagicMock()
fake_item.name = "fake-name"
fake_item.id = "fake-id"
fake_item.extract_encryption_mode = "ENFORCED"
fake_item.owner_id = "fake-owner"
fake_item.content_url = "fake-url"

fake_view = mock.MagicMock()
fake_view.name = "fake-view"

getter = MagicMock()
getter.get = MagicMock("get", return_value=([fake_item], 1))
getter.all = MagicMock("all", return_value=[fake_item])


@mock.patch("tabcmd.commands.auth.session.Session.create_session")
@mock.patch("tableauserverclient.Server")
class ListingTests(unittest.TestCase):
    @staticmethod
    def _set_up_session(mock_session, mock_server):
        mock_session.return_value = mock_server
        assert mock_session is not None
        mock_session.assert_not_called()
        global mock_args
        mock_args = argparse.Namespace(logging_level="DEBUG")
        # set values for things that should always have a default
        # should refactor so this can be automated
        mock_args.continue_if_exists = False
        mock_args.project_name = None
        mock_args.parent_project_path = None
        mock_args.parent_path = None
        mock_args.timeout = None
        mock_args.username = None
        mock_args.name = True
        mock_args.owner = None
        mock_args.address = None
        mock_args.machine = False
        mock_args.get_extract_encryption_mode = False
        mock_args.details = False

    def test_list_sites(self, mock_server, mock_session):
        ListingTests._set_up_session(mock_session, mock_server)
        mock_server.sites = getter
        out_value = ListSiteCommand.run_command(mock_args)

    def test_list_content(self, mock_server, mock_session):
        ListingTests._set_up_session(mock_session, mock_server)
        mock_server.flows = getter
        mock_args.content = "flows"
        out_value = ListCommand.run_command(mock_args)

    def test_list_wb_details(self, mock_server, mock_session):
        ListingTests._set_up_session(mock_session, mock_server)
        mock_server.workbooks = getter
        mock_server.workbooks.populate_views = MagicMock()
        fake_item.views = [fake_view]
        mock_args.content = "workbooks"
        mock_session.return_value = mock_server
        mock_args.details = True
        out_value = ListCommand.run_command(mock_args)

    def test_list_datasources(self, mock_server, mock_session):
        ListingTests._set_up_session(mock_session, mock_server)
        mock_server.datasources = getter
        mock_args.content = "datasources"
        mock_session.return_value = mock_server
        mock_args.details = True
        out_value = ListCommand.run_command(mock_args)

    def test_list_projects(self, mock_server, mock_session):
        ListingTests._set_up_session(mock_session, mock_server)
        mock_server.projects = getter
        mock_args.content = "projects"
        mock_session.return_value = mock_server
        mock_args.details = True
        out_value = ListCommand.run_command(mock_args)


class ListCommandFunctionalTests(unittest.TestCase):
    """Test that ListCommand properly uses localized strings in different scenarios"""

    @patch("tabcmd.commands.site.list_command._")
    @patch("tabcmd.commands.auth.session.Session")
    @patch("tabcmd.execution.logger_config.log")
    def test_show_header_with_all_options(self, mock_log, mock_session, mock_translate):
        """Test header generation with all display options enabled"""

        # Mock the translation function to return the actual English strings
        def translate_side_effect(key):
            translations = {
                "tabcmd.listing.header.id": "ID",
                "tabcmd.listing.header.name": "NAME",
                "tabcmd.listing.header.owner": "OWNER",
                "tabcmd.listing.header.url": "URL",
                "tabcmd.listing.header.children": "CHILDREN",
            }
            return translations.get(key, key)

        mock_translate.side_effect = translate_side_effect

        mock_args = argparse.Namespace(name=True, owner=True, address=True, details=True)

        # Test workbooks (should include all headers)
        header = ListCommand.show_header(mock_args, "workbooks")
        self.assertIn("ID", header)
        self.assertIn("NAME", header)
        self.assertIn("OWNER", header)
        self.assertIn("URL", header)
        self.assertIn("CHILDREN", header)

        # Test datasources (should include URL but not CHILDREN)
        header = ListCommand.show_header(mock_args, "datasources")
        self.assertIn("ID", header)
        self.assertIn("NAME", header)
        self.assertIn("OWNER", header)
        self.assertIn("URL", header)
        self.assertNotIn("CHILDREN", header)

        # Test projects (should not include URL or CHILDREN)
        header = ListCommand.show_header(mock_args, "projects")
        self.assertIn("ID", header)
        self.assertIn("NAME", header)
        self.assertIn("OWNER", header)
        self.assertNotIn("URL", header)
        self.assertNotIn("CHILDREN", header)

    @patch("tabcmd.commands.site.list_command._")
    @patch("tabcmd.commands.auth.session.Session")
    @patch("tabcmd.execution.logger_config.log")
    def test_show_header_minimal_options(self, mock_log, mock_session, mock_translate):
        """Test header generation with minimal options"""
        # Mock the translation function
        mock_translate.return_value = "ID"

        mock_args = argparse.Namespace(name=False, owner=False, address=False, details=False)

        header = ListCommand.show_header(mock_args, "workbooks")
        self.assertEqual(header, "ID")

    @patch("tabcmd.commands.site.list_command._")
    @patch("tableauserverclient.Server")
    def test_format_children_listing_workbooks(self, mock_server, mock_translate):
        """Test children listing format for workbooks"""
        # Mock the translation function
        mock_translate.return_value = "VIEWS: ["

        mock_args = argparse.Namespace(details=True)

        # Mock workbook item with views - create proper mock objects with string names
        view1 = MagicMock()
        view1.name = "View1"
        view2 = MagicMock()
        view2.name = "View2"

        mock_item = MagicMock()
        mock_item.views = [view1, view2]

        # Mock server populate_views method
        mock_server.workbooks.populate_views = MagicMock()

        result = ListCommand.format_children_listing(mock_args, mock_server, "workbooks", mock_item)

        self.assertIn("VIEWS: ", result)
        self.assertIn("View1", result)
        self.assertIn("View2", result)
        mock_server.workbooks.populate_views.assert_called_once_with(mock_item)

    @patch("tableauserverclient.Server")
    def test_format_children_listing_non_workbooks(self, mock_server):
        """Test children listing returns empty for non-workbook content types"""
        mock_args = argparse.Namespace(details=True)
        mock_item = MagicMock()

        result = ListCommand.format_children_listing(mock_args, mock_server, "datasources", mock_item)
        self.assertEqual(result, "")

        result = ListCommand.format_children_listing(mock_args, mock_server, "projects", mock_item)
        self.assertEqual(result, "")

    @patch("tableauserverclient.Server")
    def test_format_children_listing_no_details(self, mock_server):
        """Test children listing returns empty when details=False"""
        mock_args = argparse.Namespace(details=False)
        mock_item = MagicMock()

        result = ListCommand.format_children_listing(mock_args, mock_server, "workbooks", mock_item)
        self.assertEqual(result, "")


class LocalizedStringKeysTests(unittest.TestCase):
    """Test that ListCommand calls the correct localization keys"""

    @patch("tabcmd.commands.site.list_command._")
    def test_show_header_datasources_with_url(self, mock_translate):
        """Test that datasources headers include URL when address=True"""
        mock_translate.return_value = "TRANSLATED"

        mock_args = argparse.Namespace(
            name=True, owner=True, address=True, details=True  # With address=True, datasources should show URL
        )

        ListCommand.show_header(mock_args, "datasources")

        # Verify that URL key IS called for datasources (but not CHILDREN)
        expected_calls = [
            mock.call("tabcmd.listing.header.id"),
            mock.call("tabcmd.listing.header.name"),
            mock.call("tabcmd.listing.header.owner"),
            mock.call("tabcmd.listing.header.url"),  # Should be called for datasources too
            # Note: tabcmd.listing.header.children should NOT be called (only for workbooks)
        ]
        mock_translate.assert_has_calls(expected_calls, any_order=True)

        # Verify CHILDREN key was not called (only for workbooks)
        all_calls = [call[0][0] for call in mock_translate.call_args_list]
        self.assertNotIn("tabcmd.listing.header.children", all_calls)

    def test_show_header_structure_without_mocking(self):
        """Test the basic structure of show_header without mocking translations"""
        mock_args = argparse.Namespace(name=False, owner=False, address=False, details=False)

        # This should return just the ID header (even if it's the localization key)
        header = ListCommand.show_header(mock_args, "workbooks")

        # The result should be a single string (not contain commas when no options are set)
        self.assertNotIn(",", header)
        self.assertTrue(isinstance(header, str))
        self.assertGreater(len(header), 0)


def _revision(number, current=False, notes=None):
    revision = MagicMock()
    revision.revision_number = number
    revision.created_at = datetime.datetime(2026, 11, 2, 9, 15, tzinfo=datetime.timezone.utc)
    revision.user_name = "Cassie"
    revision.current = current
    revision.notes = notes
    return revision


class ListRevisionsTests(unittest.TestCase):
    @staticmethod
    def _args(**overrides):
        args = argparse.Namespace(
            logging_level="DEBUG",
            content="revisions",
            workbook=None,
            datasource=None,
            project_name="",
            parent_project_path=None,
            revision=None,
            machine=False,
        )
        for key, value in overrides.items():
            setattr(args, key, value)
        return args

    @patch.object(ListCommand, "get_project_by_name_and_parent_path")
    @patch.object(ListCommand, "get_workbook_item")
    def test_list_workbook_revisions(self, mock_get_workbook, mock_get_project):
        server = MagicMock()
        workbook = MagicMock()
        workbook.revisions = [_revision("1", notes="Initial publish"), _revision("2", current=True)]
        mock_get_workbook.return_value = workbook
        logger = MagicMock()

        ListCommand.list_revisions(self._args(workbook="Sales", project_name="Finance"), logger, server)

        mock_get_project.assert_called_once_with(logger, server, "Finance", None)
        mock_get_workbook.assert_called_once_with(logger, server, "Sales", mock_get_project.return_value)
        server.workbooks.populate_revisions.assert_called_once_with(workbook)
        server.workbooks.get_revision_metadata.assert_not_called()
        lines = [c.args[0] for c in logger.info.call_args_list]
        assert any("Initial publish" in line for line in lines)
        assert "2 total revisions" in lines[-1]

    @patch.object(ListCommand, "get_project_by_name_and_parent_path")
    @patch.object(ListCommand, "get_workbook_item")
    def test_get_one_workbook_revision(self, mock_get_workbook, mock_get_project):
        server = MagicMock()
        server.workbooks.get_revision_metadata.return_value = _revision("3", current=True, notes="Fixed profit")
        logger = MagicMock()

        ListCommand.list_revisions(self._args(workbook="Sales", revision=3), logger, server)

        server.workbooks.get_revision_metadata.assert_called_once_with(mock_get_workbook.return_value, "3")
        server.workbooks.populate_revisions.assert_not_called()
        lines = [c.args[0] for c in logger.info.call_args_list]
        assert any("Fixed profit" in line for line in lines)
        assert "1 total revisions" in lines[-1]

    @patch.object(ListCommand, "get_project_by_name_and_parent_path")
    @patch.object(ListCommand, "get_data_source_item")
    def test_list_datasource_revisions(self, mock_get_datasource, mock_get_project):
        server = MagicMock()
        datasource = MagicMock()
        datasource.revisions = [_revision("1", current=True, notes="Initial publish")]
        mock_get_datasource.return_value = datasource
        logger = MagicMock()

        ListCommand.list_revisions(self._args(datasource="Orders"), logger, server)

        mock_get_datasource.assert_called_once_with(logger, server, "Orders", mock_get_project.return_value)
        server.datasources.populate_revisions.assert_called_once_with(datasource)
        server.workbooks.populate_revisions.assert_not_called()

    @patch.object(ListCommand, "get_project_by_name_and_parent_path")
    @patch.object(ListCommand, "get_workbook_item")
    def test_list_revisions_none(self, mock_get_workbook, mock_get_project):
        server = MagicMock()
        mock_get_workbook.return_value.revisions = []
        logger = MagicMock()

        ListCommand.list_revisions(self._args(workbook="Sales"), logger, server)

        assert logger.info.call_count == 1

    def test_list_revisions_requires_target(self):
        with self.assertRaises(SystemExit):
            ListCommand.check_revision_options(self._args(), MagicMock())

    def test_revision_number_with_datasource_not_supported(self):
        with self.assertRaises(SystemExit):
            ListCommand.check_revision_options(self._args(datasource="Orders", revision=3), MagicMock())

    def test_revision_options_valid(self):
        ListCommand.check_revision_options(self._args(workbook="Sales", revision=3), MagicMock())
        ListCommand.check_revision_options(self._args(datasource="Orders"), MagicMock())

    @patch.object(ListCommand, "list_revisions")
    @patch("tabcmd.commands.site.list_command.Session")
    def test_bad_revision_options_exit_before_listing(self, mock_session, mock_list_revisions):
        with self.assertRaises(SystemExit):
            ListCommand.run_command(self._args())
        mock_list_revisions.assert_not_called()

    @patch.object(ListCommand, "get_project_by_name_and_parent_path")
    @patch.object(ListCommand, "get_workbook_item")
    def test_server_error_exits(self, mock_get_workbook, mock_get_project):
        server = MagicMock()
        server.workbooks.get_revision_metadata.side_effect = Exception("Requires 3.30")
        with self.assertRaises(SystemExit):
            ListCommand.list_revisions(self._args(workbook="Sales", revision=3), MagicMock(), server)

    @patch.object(ListCommand, "get_project_by_name_and_parent_path")
    @patch.object(ListCommand, "get_workbook_item")
    def test_old_server_error_has_no_traceback(self, mock_get_workbook, mock_get_project):
        server = MagicMock()
        message = "Workbooks is not available in API version 3.29. Requires 3.30"
        server.workbooks.get_revision_metadata.side_effect = EndpointUnavailableError(message)
        logger = MagicMock()
        with self.assertRaises(SystemExit):
            ListCommand.list_revisions(self._args(workbook="Sales", revision=3), logger, server)
        logger.error.assert_called_once_with(message)
        logger.exception.assert_not_called()

    def test_format_revision_machine(self):
        line = ListCommand.format_revision(self._args(machine=True), _revision("3", current=True, notes="Fixed profit"))
        assert line == "3,2026-11-02T09:15:00Z,Cassie,True,Fixed profit"

    def test_format_revision_machine_no_notes(self):
        line = ListCommand.format_revision(self._args(machine=True), _revision("2"))
        assert line == "2,2026-11-02T09:15:00Z,Cassie,False,"

    def test_format_revision_machine_quotes_notes(self):
        notes = 'Fixed profit, "Q3"\nand totals'
        line = ListCommand.format_revision(self._args(machine=True), _revision("3", notes=notes))
        assert next(csv.reader(io.StringIO(line))) == ["3", "2026-11-02T09:15:00Z", "Cassie", "False", notes]

    @patch("tabcmd.commands.site.list_command._")
    def test_revisions_header_machine(self, mock_translate):
        mock_translate.side_effect = lambda key: key.rsplit(".", 1)[-1].upper()
        assert (
            ListCommand.show_revisions_header(self._args(machine=True)) == "REVISION,PUBLISHED,PUBLISHER,CURRENT,NOTES"
        )
        assert ListCommand.show_revisions_header(self._args()) == "REVISION, PUBLISHED, PUBLISHER, CURRENT, NOTES"

    def test_revision_options_rejected_for_other_types(self):
        for content in ["projects", "workbooks", "datasources", "flows"]:
            for dest, value, flag in [
                ("workbook", "Sales", "--workbook"),
                ("datasource", "Orders", "--datasource"),
                ("project_name", "Finance", "--project"),
                ("parent_project_path", "Corp", "--parent-project-path"),
                ("revision", 3, "--revision"),
            ]:
                logger = MagicMock()
                with self.assertRaises(SystemExit):
                    ListCommand.check_unsupported_options(self._args(content=content, **{dest: value}), logger)
                assert flag in logger.error.call_args.args[0]

    def test_attributes_rejected_for_revisions(self):
        for attribute, flag in [
            ("name", "--name"),
            ("owner", "--owner"),
            ("details", "--details"),
            ("address", "--address"),
        ]:
            logger = MagicMock()
            with self.assertRaises(SystemExit):
                ListCommand.check_unsupported_options(self._args(workbook="Sales", **{attribute: True}), logger)
            assert flag in logger.error.call_args.args[0]

    def test_supported_options_accepted(self):
        ListCommand.check_unsupported_options(
            self._args(workbook="Sales", project_name="Finance", revision=3), MagicMock()
        )
        ListCommand.check_unsupported_options(
            self._args(content="workbooks", name=True, owner=True, details=True, address=True), MagicMock()
        )

    @patch("tabcmd.commands.site.list_command.Session")
    def test_unsupported_option_exits_before_listing(self, mock_session):
        server = mock_session.return_value.create_session.return_value
        with self.assertRaises(SystemExit):
            ListCommand.run_command(self._args(content="workbooks", project_name="Finance", revision=3))
        server.workbooks.all.assert_not_called()

    @patch("tabcmd.commands.site.list_command._")
    def test_format_revision_labels(self, mock_translate):
        mock_translate.side_effect = lambda key: key.rsplit(".", 1)[-1].upper() + ": {}"
        line = ListCommand.format_revision(self._args(), _revision("3", current=True, notes="Fixed profit"))
        assert line == (
            "REVISION: 3, PUBLISHED: 2026-11-02T09:15:00Z, PUBLISHER: Cassie, CURRENT: True, NOTES: Fixed profit"
        )
