import unittest

from tabcmd.commands.site.list_command import ListCommand
from .common_setup import *

commandname = "list"


class ListParserTest(ParserTest):
    @classmethod
    def setUpClass(cls):
        cls.parser_under_test = initialize_test_pieces(commandname, ListCommand)

    def test_list_parser_workbooks(self):
        args = self.parser_under_test.parse_args([commandname, "workbooks"])
        assert args.content == "workbooks"
        assert args.workbook is None
        assert args.datasource is None
        assert args.revision is None

    def test_list_parser_revisions_workbook(self):
        mock_args = [commandname, "revisions", "--workbook", "Sales", "--project", "Finance"]
        args = self.parser_under_test.parse_args(mock_args)
        assert args.content == "revisions"
        assert args.workbook == "Sales"
        assert args.project_name == "Finance"
        assert args.revision is None

    def test_list_parser_revisions_datasource_parent_path(self):
        mock_args = [commandname, "revisions", "--datasource", "Orders", "--parent-project-path", "Top/Mid"]
        args = self.parser_under_test.parse_args(mock_args)
        assert args.datasource == "Orders"
        assert args.parent_project_path == "Top/Mid"

    def test_list_parser_revision_number(self):
        mock_args = [commandname, "revisions", "--workbook", "Sales", "--revision", "3"]
        args = self.parser_under_test.parse_args(mock_args)
        assert args.revision == 3

    def test_list_parser_revision_not_a_number(self):
        mock_args = [commandname, "revisions", "--workbook", "Sales", "--revision", "latest"]
        with self.assertRaises(SystemExit):
            self.parser_under_test.parse_args(mock_args)

    def test_list_parser_workbook_and_datasource(self):
        mock_args = [commandname, "revisions", "--workbook", "Sales", "--datasource", "Orders"]
        with self.assertRaises(SystemExit):
            self.parser_under_test.parse_args(mock_args)

    def test_list_parser_details_still_short_d(self):
        args = self.parser_under_test.parse_args([commandname, "workbooks", "-d"])
        assert args.details is True
