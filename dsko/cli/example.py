import re
from shutil import copy

from tabulate import tabulate

from dsko.examples import EXAMPLES, EXAMPLES_DIR


class CLICommand:
    """Show examples of the DSKO usage. Copying specific one to current folder.

    This script shows the examples of the DSKO usage. The examples are stored in the `dsko/examples` folder.
    The script can copy a specific example to the current folder.

    Usage:\n

    dsko example --list

    dsko example -e ID

        where `ID` is the number of the example
    """

    @staticmethod
    def add_arguments(parser):
        parser.add_argument('--list', action='store_true', help='print all examples and exit')
        parser.add_argument('-e', dest='example_id', help='Example ID to copy to the current directory')

    @staticmethod
    def run(args):
        if args.list:
            # Deleting useless line breaks, tabulation and spaces
            examples = [(i, re.sub(r'\s+', ' ', desc).strip()) for i, desc in EXAMPLES]
            headers = ['ID', 'Description']
            formatted_examples = tabulate(examples, headers=headers, tablefmt='simple_grid', maxcolwidths=[None, 80])
            print(formatted_examples)
            return

        elif args.example_id:
            try:
                ex_id = int(args.example_id)
            except ValueError:
                raise ValueError('Example ID should be an integer!')
            assert ex_id > 0, 'Example ID should be a positive integer!'

            for example_id, description in EXAMPLES:
                if args.example_id in example_id:
                    break
            else:
                msg = f'Example {args.example_id} is not available!\nRun `dsko example --list` to see all examples.'
                raise ValueError(msg)

            example_dir = EXAMPLES_DIR / example_id
            assert example_dir.is_dir(), f'Example {example_id} is not available!'
            for file in example_dir.iterdir():
                if file.is_file():
                    copy(file, '.')
            print(f'Example {example_id} is copied to the current directory')
            return
