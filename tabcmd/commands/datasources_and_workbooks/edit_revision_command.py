import argparse

from tableauserverclient.server.exceptions import EndpointUnavailableError

from tabcmd.commands.auth.session import Session
from tabcmd.commands.constants import Errors
from tabcmd.execution.global_options import set_ds_xor_wb_args, set_parent_project_arg, set_project_r_arg
from tabcmd.execution.localize import _
from tabcmd.execution.logger_config import log
from .datasources_and_workbooks_command import DatasourcesAndWorkbooks


def _revision_number(value):
    # The server reports success for revision 0 or lower without changing anything.
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError("Expected a revision number of 1 or more, got {!r}".format(value))
    return int(value)


class EditRevisionCommand(DatasourcesAndWorkbooks):
    """
    Command to change the notes of a workbook or data source revision.
    """

    name: str = "editrevision"
    description: str = _("editrevision.short_description")

    @staticmethod
    def define_args(edit_revision_parser):
        group = edit_revision_parser.add_argument_group(title=EditRevisionCommand.name)
        set_ds_xor_wb_args(group)
        set_project_r_arg(group)
        set_parent_project_arg(group)
        group.add_argument("--revision", type=_revision_number, help=_("editrevision.options.revision"))
        # The server replaces the notes with whatever it gets, so a request without notes would clear them.
        group.add_argument("--notes", required=True, help=_("editrevision.options.notes"))

    @classmethod
    def run_command(cls, args):
        logger = log(cls.__name__, args.logging_level)
        logger.debug(_("tabcmd.launching"))
        session = Session()
        server = session.create_session(args, logger)
        container = EditRevisionCommand.get_project_by_name_and_parent_path(
            logger, server, args.project_name, args.parent_project_path
        )
        if args.workbook:
            item = EditRevisionCommand.get_workbook_item(logger, server, args.workbook, container)
            endpoint = server.workbooks
        else:
            item = EditRevisionCommand.get_data_source_item(logger, server, args.datasource, container)
            endpoint = server.datasources

        try:
            server.assert_at_least_version("3.30", "editrevision")
            revision = args.revision
            if revision is None:
                # The server always lists the current revision first on page 1, so fetching that page is enough.
                endpoint.populate_revisions(item)
                current = [r.revision_number for r in item.revisions if r.current]
                if not current:
                    Errors.exit_with_error(logger, _("editrevision.errors.no_current_revision"))
                revision = current[0]
            logger.info(_("editrevision.status").format(revision, item.name))
            endpoint.update_revision_metadata(item, str(revision), args.notes)
            logger.info(_("common.output.succeeded"))
        except EndpointUnavailableError as e:
            Errors.exit_with_error(logger, str(e))
        except Exception as e:
            Errors.exit_with_error(logger, exception=e)
