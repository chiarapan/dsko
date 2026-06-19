import argparse
import textwrap
from importlib import import_module

from dsko import __version__

commands = [
    ('example', 'dsko.cli.example'),
    ('precheck', 'dsko.cli.precheck'),
    ('refine', 'dsko.cli.refine'),
    ('run', 'dsko.cli.optimize'),
    ('prepare', 'dsko.cli.prepare'),
    ('generate', 'dsko.cli.generate'),
]


def main(prog='dsko', description='DSKO command line tool.', version=__version__, commands=commands, args=None):
    parser = argparse.ArgumentParser(prog=prog, description=description, formatter_class=Formatter)
    parser.add_argument('--version', action='version', version=f'{prog}-{version}')

    subparsers = parser.add_subparsers(title='Sub-commands', dest='command')

    subparser = subparsers.add_parser('help', description='Help', help='Help for sub-command.')
    subparser.add_argument('help_command', nargs='?', metavar='sub-command', help='Provide help for sub-command.')

    functions = {}
    parsers = {}
    for command, module_name in commands:
        cmd = import_module(module_name).CLICommand
        docstring = cmd.__doc__
        if docstring is None:
            short = cmd.short_description
            long = getattr(cmd, 'description', short)
        else:
            parts = docstring.split('\n', 1)
            if len(parts) == 1:
                short = docstring
                long = docstring
            else:
                short, body = parts
                long = short + '\n' + textwrap.dedent(body)

        subparser = subparsers.add_parser(command, help=short, description=long, formatter_class=Formatter)
        cmd.add_arguments(subparser)
        functions[command] = cmd.run
        parsers[command] = subparser

    args = parser.parse_args(args)

    if not args.command:
        parser.print_help()
        raise SystemExit(0)
    elif args.command in ['run', 'prepare']:
        if args.config is None:
            parsers[args.command].print_help()
            raise SystemExit(0)
    elif args.command == 'example':
        if not args.list and args.example_id is None:
            parsers[args.command].print_help()
            raise SystemExit(0)
    elif args.command == 'refine':
        if args.inputs is None:
            parsers[args.command].print_help()
            raise SystemExit(0)
    elif args.command == 'generate':
        has_legacy_mode = args.type is not None and args.species is not None
        has_params_mode = getattr(args, 'params_json', None) is not None
        has_config_mode = getattr(args, 'config', None) is not None
        if not has_legacy_mode and not has_params_mode and not has_config_mode:
            parsers[args.command].print_help()
            raise SystemExit(0)

    if args.command == 'help':
        if args.help_command is None:
            parser.print_help()
        else:
            parsers[args.help_command].print_help()
        raise SystemExit(0)
    else:
        function = functions.get(args.command)
        if function:
            function(args)
        else:
            parser.print_help()
            raise SystemExit(0)


class Formatter(argparse.HelpFormatter):
    """Improved help formatter."""

    def _fill_text(self, text, width, indent):
        assert indent == ''
        out = ''
        blocks = text.split('\n\n')
        for block in blocks:
            if block[0] == '*':
                # List items:
                for item in block[2:].split('\n* '):
                    out += textwrap.fill(item, width=width - 2, initial_indent='* ', subsequent_indent='  ') + '\n'
            elif block[0] == ' ':
                # Indented literal block:
                out += block + '\n'
            else:
                # Block of text:
                out += textwrap.fill(block, width=width) + '\n'
            out += '\n'
        return out[:-1]


if __name__ == '__main__':
    main()
