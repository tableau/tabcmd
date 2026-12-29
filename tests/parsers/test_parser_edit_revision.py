from tabcmd.commands.datasources_and_workbooks.edit_revision_command import EditRevisionCommand
from .common_setup import *

commandname = "editrevision"


class EditRevisionParserTest(ParserTest):
    @classmethod
    def setUpClass(cls):
        cls.parser_under_test = initialize_test_pieces(commandname, EditRevisionCommand)

    def test_edit_revision_parser(self):
        mock_args = [commandname, "--workbook", "Sales", "-r", "Finance", "--revision", "3", "--notes", ""]
        args = self.parser_under_test.parse_args(mock_args)
        assert args.workbook == "Sales", args
        assert args.project_name == "Finance", args
        assert args.revision == 3, args
        assert args.notes == "", args

    def test_edit_revision_parser_revision_not_positive(self):
        mock_args = [commandname, "--workbook", "Sales", "--revision", "0", "--notes", "x"]
        with self.assertRaises(SystemExit):
            self.parser_under_test.parse_args(mock_args)

    def test_edit_revision_parser_notes_missing(self):
        mock_args = [commandname, "--datasource", "Sales"]
        with self.assertRaises(SystemExit):
            self.parser_under_test.parse_args(mock_args)
