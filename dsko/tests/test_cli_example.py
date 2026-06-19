import argparse
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from dsko.cli.example import CLICommand
from dsko.examples import EXAMPLES, EXAMPLES_DIR


class TestCLICommand(unittest.TestCase):
    def test_add_arguments(self):
        """Test that add_arguments adds the expected arguments to the parser"""
        parser = argparse.ArgumentParser()
        CLICommand.add_arguments(parser)

        # Convert parser actions to a dict for easier checking
        actions = {action.dest: action for action in parser._actions}

        # Check that the 'list' argument was added
        self.assertIn('list', actions)
        self.assertEqual(actions['list'].option_strings, ['--list'])
        self.assertIsInstance(actions['list'], argparse._StoreTrueAction)

        # Check that the 'example_id' argument was added
        self.assertIn('example_id', actions)
        self.assertEqual(actions['example_id'].option_strings, ['-e'])

    def test_run_list(self):
        """Test run method with --list flag"""
        args = argparse.Namespace(list=True, example_id=None)

        # Capture stdout
        f = io.StringIO()
        with redirect_stdout(f):
            CLICommand.run(args)

        # Get the output
        output = f.getvalue()

        # Check that the output contains the headers
        self.assertIn('ID', output)
        self.assertIn('Description', output)

    def test_run_copy_example(self):
        """Test run method with -e flag to copy an example"""
        # Get the first example ID from EXAMPLES
        first_example_id = '01'
        example_dirname = EXAMPLES[int(first_example_id) - 1][0]

        # Save original values
        original_cwd = os.getcwd()

        # Create a temporary destination directory
        with tempfile.TemporaryDirectory() as dest_dirname:
            dest_dir = Path(dest_dirname)

            try:
                # Set up test environment
                os.chdir(dest_dir)

                # Set up args to copy the example
                args = argparse.Namespace(list=False, example_id=first_example_id)

                # Capture stdout
                f = io.StringIO()
                with redirect_stdout(f):
                    CLICommand.run(args)

                # Verify the file was copied
                for file in (EXAMPLES_DIR / example_dirname).glob("*"):
                    copied_file = dest_dir / file.name
                    self.assertTrue(copied_file.exists())

                # Verify the output message
                output = f.getvalue()
                self.assertIn(f'Example {example_dirname}', output)

            finally:
                os.chdir(original_cwd)

    def test_run_invalid_example_id(self):
        """Test run method with an invalid example ID"""
        args = argparse.Namespace(list=False, example_id="999999")  # Use a non-existent ID

        with self.assertRaises(ValueError) as context:
            CLICommand.run(args)

        self.assertIn("not available", str(context.exception))

    def test_run_non_integer_example_id(self):
        """Test run method with a non-integer example ID"""
        args = argparse.Namespace(list=False, example_id="abc")  # Use a non-integer ID

        with self.assertRaises(ValueError) as context:
            CLICommand.run(args)

        self.assertIn("should be an integer", str(context.exception))

    def test_run_negative_example_id(self):
        """Test run method with a negative example ID"""
        args = argparse.Namespace(list=False, example_id="-1")  # Use a negative ID

        with self.assertRaises(AssertionError) as context:
            CLICommand.run(args)

        self.assertIn("should be a positive integer", str(context.exception))


if __name__ == '__main__':
    unittest.main()
