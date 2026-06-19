import argparse
import sys
import unittest
from io import StringIO
from unittest.mock import MagicMock, patch

from dsko.cli.main import main


class TestMain(unittest.TestCase):
    @patch('dsko.cli.main.argparse.ArgumentParser.parse_args')
    @patch('dsko.cli.main.import_module')
    def test_main_version(self, mock_import_module, mock_parse_args):
        mock_parse_args.return_value = argparse.Namespace(command=None, version=True)
        with self.assertRaises(SystemExit) as cm:
            main()
        self.assertEqual(cm.exception.code, 0)

    @patch('dsko.cli.main.argparse.ArgumentParser.parse_args')
    @patch('dsko.cli.main.import_module')
    def test_main_help(self, mock_import_module, mock_parse_args):
        mock_parse_args.return_value = argparse.Namespace(command='help', help_command=None)
        with patch('sys.stdout', new_callable=MagicMock()):
            with self.assertRaises(SystemExit) as cm:
                main()
            self.assertEqual(cm.exception.code, 0)

    @patch('dsko.cli.main.argparse.ArgumentParser.parse_args')
    @patch('dsko.cli.main.import_module')
    def test_main_subcommand_help(self, mock_import_module, mock_parse_args):
        mock_parse_args.return_value = argparse.Namespace(command='help', help_command='example')
        mock_cmd = MagicMock()
        mock_cmd.CLICommand.__doc__ = "Example command"
        mock_import_module.return_value = mock_cmd
        with patch('sys.stdout', new_callable=MagicMock()):
            with self.assertRaises(SystemExit) as cm:
                main()
            self.assertEqual(cm.exception.code, 0)

    @patch('dsko.cli.main.argparse.ArgumentParser.parse_args')
    @patch('dsko.cli.main.import_module')
    def test_main_unknown_command(self, mock_import_module, mock_parse_args):
        mock_parse_args.return_value = argparse.Namespace(command='unknown')
        with patch('sys.stdout', new_callable=MagicMock()):
            with self.assertRaises(SystemExit) as cm:
                main()
            self.assertEqual(cm.exception.code, 0)

    @patch('dsko.cli.main.argparse.ArgumentParser.parse_args')
    @patch('dsko.cli.main.import_module')
    def test_main_generate_with_params_json(self, mock_import_module, mock_parse_args):
        mock_parse_args.return_value = argparse.Namespace(
            command='generate',
            type=None,
            species=None,
            params_json='x',
            config=None,
        )
        mock_cmd = MagicMock()
        mock_cmd.CLICommand.__doc__ = 'Mock command'
        mock_import_module.return_value = mock_cmd

        main()

        mock_cmd.CLICommand.run.assert_called_once_with(mock_parse_args.return_value)

    @patch('dsko.cli.main.argparse.ArgumentParser.parse_args')
    @patch('dsko.cli.main.import_module')
    def test_main_generate_with_config(self, mock_import_module, mock_parse_args):
        mock_parse_args.return_value = argparse.Namespace(
            command='generate',
            type=None,
            species=None,
            params_json=None,
            config='input.yaml',
        )
        mock_cmd = MagicMock()
        mock_cmd.CLICommand.__doc__ = 'Mock command'
        mock_import_module.return_value = mock_cmd

        main()

        mock_cmd.CLICommand.run.assert_called_once_with(mock_parse_args.return_value)


class TestCLIWithoutArgs(unittest.TestCase):
    def test_main_run_without_parameters(self):
        # Capture stdout to verify help message
        original_stdout = sys.stdout
        sys.stdout = StringIO()

        # Temporarily modify sys.argv to simulate 'dsko run' without parameters
        original_argv = sys.argv
        sys.argv = ['dsko', 'run']

        try:
            # Running main() should exit with code 0 when required parameters are missing
            with self.assertRaises(SystemExit) as cm:
                main()
            self.assertEqual(cm.exception.code, 0)

            # Check that help message was printed to stdout
            output = sys.stdout.getvalue()
            self.assertIn("usage: dsko run", output.lower())
            self.assertGreater(len(output), 0)

        finally:
            # Restore original stdout and argv
            sys.stdout = original_stdout
            sys.argv = original_argv

    def test_cli_example_without_parameters(self):
        # Capture stdout to verify help message
        original_stdout = sys.stdout
        sys.stdout = StringIO()

        # Temporarily modify sys.argv to simulate 'dsko example' without parameters
        original_argv = sys.argv
        sys.argv = ['dsko', 'example']

        try:
            # Running main() should exit with code 0 when required parameters are missing
            with self.assertRaises(SystemExit) as cm:
                main()
            self.assertEqual(cm.exception.code, 0)

            # Check that help message was printed to stdout
            output = sys.stdout.getvalue()
            self.assertIn("usage: dsko example", output.lower())
            self.assertGreater(len(output), 0)

        finally:
            # Restore original stdout and argv
            sys.stdout = original_stdout
            sys.argv = original_argv

    def test_cli_prepare_without_parameters(self):
        # Capture stdout to verify help message
        original_stdout = sys.stdout
        sys.stdout = StringIO()

        # Temporarily modify sys.argv to simulate 'dsko prepare' without parameters
        original_argv = sys.argv
        sys.argv = ['dsko', 'prepare']

        try:
            # Running main() should exit with code 0 when required parameters are missing
            with self.assertRaises(SystemExit) as cm:
                main()
            self.assertEqual(cm.exception.code, 0)

            # Check that help message was printed to stdout
            output = sys.stdout.getvalue()
            self.assertIn("usage: dsko prepare", output.lower())
            self.assertGreater(len(output), 0)

        finally:
            # Restore original stdout and argv
            sys.stdout = original_stdout
            sys.argv = original_argv

    def test_cli_refine_without_parameters(self):
        # Capture stdout to verify help message
        original_stdout = sys.stdout
        sys.stdout = StringIO()

        # Temporarily modify sys.argv to simulate 'dsko refine' without parameters
        original_argv = sys.argv
        sys.argv = ['dsko', 'refine']

        try:
            # Running main() should exit with code 0 when required parameters are missing
            with self.assertRaises(SystemExit) as cm:
                main()
            self.assertEqual(cm.exception.code, 0)

            # Check that help message was printed to stdout
            output = sys.stdout.getvalue()
            self.assertIn("usage: dsko refine", output.lower())
            self.assertGreater(len(output), 0)

        finally:
            # Restore original stdout and argv
            sys.stdout = original_stdout
            sys.argv = original_argv

    def test_cli_generate_without_parameters(self):
        # Capture stdout to verify help message
        original_stdout = sys.stdout
        sys.stdout = StringIO()

        # Temporarily modify sys.argv to simulate 'dsko generate' without parameters
        original_argv = sys.argv
        sys.argv = ['dsko', 'generate']

        try:
            # Running main() should exit with code 0 when required parameters are missing
            with self.assertRaises(SystemExit) as cm:
                main()
            self.assertEqual(cm.exception.code, 0)

            # Check that help message was printed to stdout
            output = sys.stdout.getvalue()
            self.assertIn("usage: dsko generate", output.lower())
            self.assertGreater(len(output), 0)

        finally:
            # Restore original stdout and argv
            sys.stdout = original_stdout
            sys.argv = original_argv


if __name__ == '__main__':
    unittest.main()
