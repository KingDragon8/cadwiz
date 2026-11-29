"""Verify full release evidence immediately before an explicit publish command."""
import argparse
import subprocess

from verify_release_certificate import validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from pathlib import Path
    parser.add_argument('certificate', type=Path)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('An explicit publication command is required after --')
    try:
        validate(args.certificate)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('PUBLICATION BLOCKED: ' + str(error))
        return 1
    return subprocess.run(command, shell=False).returncode


if __name__ == '__main__':
    raise SystemExit(main())
