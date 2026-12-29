import csv
import io

from tableauserverclient.datetime_helpers import format_datetime
from tableauserverclient.server.exceptions import EndpointUnavailableError

from tabcmd.commands.auth.session import Session
from tabcmd.commands.constants import Errors
from tabcmd.commands.server import Server
from tabcmd.execution.global_options import set_parent_project_arg, set_project_arg
from tabcmd.execution.localize import _
from tabcmd.execution.logger_config import PLAIN, log


class ListCommand(Server):
    """
    Command to return a list of content the user can access
    """

    name: str = "list"
    description: str = _("tabcmd.listing.short_description")

    # Options that only apply to "list revisions", and attributes that it does not support.
    REVISION_OPTIONS = {
        "workbook": "--workbook",
        "datasource": "--datasource",
        "project_name": "--project",
        "parent_project_path": "--parent-project-path",
        "revision": "--revision",
    }
    ATTRIBUTE_OPTIONS = {"name": "--name", "owner": "--owner", "details": "--details", "address": "--address"}

    @staticmethod
    def define_args(list_parser):
        args_group = list_parser.add_argument_group(title=ListCommand.name)
        args_group.add_argument(
            "content",
            choices=["projects", "workbooks", "datasources", "flows", "revisions"],
            help=_("tabcmd.options.select_type"),
        )

        format_group = list_parser.add_mutually_exclusive_group()
        # TODO: should this be saved directly to csv?
        format_group.add_argument("--machine", action="store_true", help=_("tabcmd.listing.help.machine"))

        data_group = list_parser.add_argument_group(title=_("tabcmd.listing.group.attributes"))
        # data_group.add_argument("-i", "--id", action="store_true", help="Show item id") # default true
        data_group.add_argument("-n", "--name", action="store_true", help=_("tabcmd.listing.help.name"))  # default true
        data_group.add_argument("-o", "--owner", action="store_true", help=_("tabcmd.listing.help.owner"))
        data_group.add_argument("-d", "--details", action="store_true", help=_("tabcmd.listing.help.details"))
        data_group.add_argument("-a", "--address", action="store_true", help=_("tabcmd.listing.help.address"))

        # No short options: -d is already used by --details.
        revisions_group = list_parser.add_argument_group(title=_("tabcmd.listing.group.revisions"))
        target_group = revisions_group.add_mutually_exclusive_group()
        target_group.add_argument("--workbook", help=_("tabcmd.options.workbook"))
        target_group.add_argument("--datasource", help=_("tabcmd.options.datasource"))
        set_project_arg(revisions_group)
        set_parent_project_arg(revisions_group)
        revisions_group.add_argument("--revision", type=int, metavar="N", help=_("tabcmd.listing.help.revision"))

    @classmethod
    def run_command(cls, args):
        logger = log(__name__, args.logging_level)
        logger.debug(_("tabcmd.launching"))
        session = Session()
        server = session.create_session(args, logger)
        content_type = args.content

        try:
            logger.info(_("tabcmd.listing.header").format(content_type, session.username))
            ListCommand.check_unsupported_options(args, logger)

            if content_type == "revisions":
                ListCommand.check_revision_options(args, logger)
                ListCommand.list_revisions(args, logger, server)
                return

            if content_type == "projects":
                items = server.projects.all()
            elif content_type == "workbooks":
                items = server.workbooks.all()
            elif content_type == "datasources":
                items = server.datasources.all()
            elif content_type == "flows":
                items = server.flows.all()

            if not items or len(items) == 0:
                logger.info(_("tabcmd.listing.none"))
                exit(0)

            logger.info(ListCommand.show_header(args, content_type), extra=PLAIN)
            for item in items:
                if args.machine:
                    id = item.id
                    name = ", " + item.name if args.name else ""
                    owner = ", " + item.owner_id if args.owner else ""
                    url = ""
                    if args.address and content_type in ["workbooks", "datasources"]:
                        url = ", " + item.content_url
                    children = (
                        ", " + ListCommand.format_children_listing(args, server, content_type, item)
                        if args.details
                        else ""
                    )

                else:
                    id = _("tabcmd.listing.label.id").format(item.id)
                    name = ", " + _("tabcmd.listing.label.name").format(item.name) if args.name else ""
                    owner = ", " + _("tabcmd.listing.label.owner").format(item.owner_id) if args.owner else ""

                    url = ""
                    if args.address and content_type in ["workbooks", "datasources"]:
                        url = ", " + item.content_url
                    children = (
                        ListCommand.format_children_listing(args, server, content_type, item) if args.details else ""
                    )

                logger.info("{0}{1}{2}{3}{4}".format(id, name, owner, url, children), extra=PLAIN)

            # TODO: do we want this line if it is csv output?
            logger.info(_("tabcmd.listing.summary").format(len(items), content_type))
        except Exception as e:
            Errors.exit_with_error(logger, exception=e)

    @staticmethod
    def check_unsupported_options(args, logger):
        if args.content == "revisions":
            option = ListCommand.first_option_used(args, ListCommand.ATTRIBUTE_OPTIONS)
            if option:
                Errors.exit_with_error(
                    logger, _("tabcmd.listing.errors.revisions.attribute_not_supported").format(option)
                )
        else:
            option = ListCommand.first_option_used(args, ListCommand.REVISION_OPTIONS)
            if option:
                Errors.exit_with_error(logger, _("tabcmd.listing.errors.revisions.revisions_only").format(option))

    @staticmethod
    def first_option_used(args, options):
        for dest, flag in options.items():
            value = getattr(args, dest, None)
            if value is not None and value is not False and value != "":
                return flag
        return None

    @staticmethod
    def check_revision_options(args, logger):
        if not args.workbook and not args.datasource:
            Errors.exit_with_error(logger, _("tabcmd.error.datasource_or_workbook_required"))
        if args.datasource and args.revision is not None:
            Errors.exit_with_error(logger, _("tabcmd.listing.errors.revisions.revision_datasource"))

    @staticmethod
    def list_revisions(args, logger, server):
        try:
            container = ListCommand.get_project_by_name_and_parent_path(
                logger, server, args.project_name, args.parent_project_path
            )
            if args.workbook:
                item = ListCommand.get_workbook_item(logger, server, args.workbook, container)
                if args.revision is None:
                    server.workbooks.populate_revisions(item)
                    revisions = item.revisions
                else:
                    revisions = [server.workbooks.get_revision_metadata(item, str(args.revision))]
            else:
                item = ListCommand.get_data_source_item(logger, server, args.datasource, container)
                server.datasources.populate_revisions(item)
                revisions = item.revisions

            if not revisions:
                logger.info(_("tabcmd.listing.none"))
                return

            logger.info(ListCommand.show_revisions_header(args), extra=PLAIN)
            for revision in revisions:
                logger.info(ListCommand.format_revision(args, revision), extra=PLAIN)
            logger.info(_("tabcmd.listing.summary").format(len(revisions), "revisions"))
        except EndpointUnavailableError as e:
            # The server's REST API version is too old: show TSC's message without a traceback.
            Errors.exit_with_error(logger, str(e))
        except Exception as e:
            Errors.exit_with_error(logger, exception=e)

    @staticmethod
    def show_revisions_header(args):
        headers = [
            _("tabcmd.listing.header.revision"),
            _("tabcmd.listing.header.published"),
            _("tabcmd.listing.header.publisher"),
            _("tabcmd.listing.header.current"),
            _("tabcmd.listing.header.notes"),
        ]
        return ListCommand.to_csv_row(headers) if args.machine else ", ".join(headers)

    @staticmethod
    def format_revision(args, revision):
        published = format_datetime(revision.created_at) if revision.created_at else ""
        publisher = revision.user_name or ""
        notes = revision.notes or ""
        if args.machine:
            return ListCommand.to_csv_row([revision.revision_number, published, publisher, revision.current, notes])
        return ", ".join(
            [
                _("tabcmd.listing.label.revision").format(revision.revision_number),
                _("tabcmd.listing.label.published").format(published),
                _("tabcmd.listing.label.publisher").format(publisher),
                _("tabcmd.listing.label.current").format(revision.current),
                _("tabcmd.listing.label.notes").format(notes),
            ]
        )

    @staticmethod
    def to_csv_row(values):
        # csv quotes fields that contain commas, quotes or newlines, so notes stay in one field.
        buffer = io.StringIO()
        csv.writer(buffer, lineterminator="").writerow(values)
        return buffer.getvalue()

    @staticmethod
    def format_children_listing(args, server, content_type, item):
        if args.details:
            if content_type == "workbooks":
                server.workbooks.populate_views(item)
                child_items = item.views[:10]
                children = ", " + _("tabcmd.listing.label.views") + ", ".join(map(lambda x: x.name, child_items))
                return children
        return ""

    @staticmethod
    def show_header(args, content_type):
        id = _("tabcmd.listing.header.id")
        name = ", " + _("tabcmd.listing.header.name") if args.name else ""
        owner = ", " + _("tabcmd.listing.header.owner") if args.owner else ""
        url = (
            ", " + _("tabcmd.listing.header.url")
            if args.address and content_type in ["workbooks", "datasources"]
            else ""
        )
        children = ", " + _("tabcmd.listing.header.children") if args.details and content_type == "workbooks" else ""
        return "{0}{1}{2}{3}{4}".format(id, name, owner, url, children)
