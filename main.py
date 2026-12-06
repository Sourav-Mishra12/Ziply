import argparse


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='Ziply selective ZIP creator')
    parser.add_argument('folder', nargs='?', help='Source folder to open on startup')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    from ui import main as run_ui
    run_ui(args.folder)


if __name__ == '__main__':
    main()
