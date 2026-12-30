import sys


def main():
    if sys.version_info < (3, 11):
        raise ImportError(f"Tabcmd requires Python 3.11 or later. You are running Python {sys.version.split()[0]}.")

    try:
        from tabcmd.execution.tabcmd_controller import TabcmdController
    except Exception as e:
        ctx = ", caused by: {}".format(e.__context__) if e.__context__ else ""
        print("Exception thrown importing tabcmd: {}{}".format(e, ctx), file=sys.stderr)
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            print("Application is running in an executable bundle", file=sys.stderr)
            print("sys.argv[0] is", sys.argv[0], file=sys.stderr)
            print("sys.executable is", sys.executable, file=sys.stderr)
        else:
            print(
                "[Possible cause: tabcmd is installed but broken, try `pip install --force-reinstall tabcmd`]",
                file=sys.stderr,
            )
        sys.exit(1)

    try:
        parser = TabcmdController.initialize()
        TabcmdController.run(parser)
    except KeyboardInterrupt as ke:
        print("Keyboard Interrupt: exiting")
        sys.exit(1)
    except Exception as e:
        traceback_info = (
            f"at line {e.__traceback__.tb_lineno} of {__file__}" if e.__traceback__ else "traceback unavailable"
        )
        sys.stderr.writelines(
            [
                "ERROR\n",
                "Unhandled exception: {}\n".format(type(e).__name__),
                f"{traceback_info}: {e}\n",
            ]
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
