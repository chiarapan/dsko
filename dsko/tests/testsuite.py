import argparse
import sys
from multiprocessing import cpu_count
from pathlib import Path
from subprocess import Popen

from dsko.cli.main import main

testdir = Path(__file__).parent


def all_test_modules():
    for abspath in testdir.rglob('test_*.py'):
        path = abspath.relative_to(testdir)
        yield path


def test(verbose=False):
    """Run the tests programmatically.

    This is here for compatibility and perhaps convenience."""

    args = ['test']
    if verbose:
        args += ['--verbose']

    main(args=args)


def have_module(module):
    import importlib.util

    return importlib.util.find_spec(module) is not None


MULTIPROCESSING_MAX_WORKERS = 32
MULTIPROCESSING_DISABLED = 0
MULTIPROCESSING_AUTO = -1


def choose_how_many_workers(jobs):
    if jobs == MULTIPROCESSING_AUTO:
        if have_module('xdist'):
            jobs = min(cpu_count(), MULTIPROCESSING_MAX_WORKERS)
        else:
            jobs = MULTIPROCESSING_DISABLED
    return jobs


class CLICommand:
    """Run DSKO's test-suite.

    Requires the pytest package.  pytest-xdist is recommended
    in addition as the tests will then run in parallel.
    """

    @staticmethod
    def add_arguments(parser):
        parser.add_argument('--list', action='store_true', help='print all tests and exit')
        parser.add_argument(
            '-j',
            '--jobs',
            type=int,
            metavar='N',
            default=MULTIPROCESSING_AUTO,
            help='number of worker processes.  If pytest-xdist is available,'
            f' defaults to all available processors up to a maximum of {MULTIPROCESSING_MAX_WORKERS}.  '
            '0 disables multiprocessing',
        )
        parser.add_argument(
            '-v',
            '--verbose',
            action='store_true',
            help='write test outputs to stdout.  Mostly useful when inspecting a single test',
        )
        # parser.add_argument('--fast', action='store_true', help='skip slow tests')
        parser.add_argument('--coverage', action='store_true', help='measure code coverage.  Requires pytest-cov')
        parser.add_argument('--nogui', action='store_true', help='do not run graphical tests')
        parser.add_argument('tests', nargs='*', help='specify particular test files or directories')
        parser.add_argument(
            '--pytest',
            nargs=argparse.REMAINDER,
            help='forward all remaining arguments to pytest.  See pytest --help',
        )

    @staticmethod
    def run(args):
        pytest_args = []

        def add_args(*args):
            pytest_args.extend(args)

        if args.list:
            add_args('--collect-only')

        jobs = choose_how_many_workers(args.jobs)
        if jobs:
            add_args(f'--numprocesses={jobs}')

        # if args.fast:
        #     add_args('-m', 'not slow')

        if args.coverage:
            add_args(
                '--cov=dsko',
                '--cov-config=.coveragerc',
                # '--cov-report=term',
                '--cov-report=html',
            )

        if args.tests:
            for testname in args.tests:
                add_args(testname)

        if args.verbose:
            add_args('--capture=no')

        if args.pytest:
            add_args(*args.pytest)

        print('About to run pytest with these parameters:')
        for line in pytest_args:
            print('    ' + line)

        if not have_module('pytest'):
            raise ImportError('Cannot import pytest; please install pytest to run tests')

        # We run pytest through Popen rather than pytest.main().
        #
        # This is because some ASE modules were already imported and
        # would interfere with code coverage measurement.
        # (Flush so we don't get our stream mixed with the pytest output)
        sys.stdout.flush()
        proc = Popen([sys.executable, '-m', 'pytest'] + pytest_args, cwd=str(testdir))
        exitcode = proc.wait()
        sys.exit(exitcode)
