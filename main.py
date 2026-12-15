"""FacilityCheck 진입점: 인자가 있으면 명령줄, 없으면 화면."""
import sys


def main() -> int:
    if len(sys.argv) > 1:
        from checker.cli import main as cli_main
        return cli_main(sys.argv[1:])
    from checker.gui.app import main as gui_main
    gui_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
