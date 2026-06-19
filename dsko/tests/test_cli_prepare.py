import argparse
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, mock_open, patch

# Third-party imports
import pytest
from ase.io import read
from ase.io.jsonio import read_json

# Local imports
from dsko.cli.prepare import CLICommand, extract_system_inputs
from dsko.common.decoding_mask import DecodingMask
from dsko.common.system_input import SystemInput

INPUTS_DIR = Path(__file__).parent / "inputs"


class TestCLICommand(unittest.TestCase):
    def test_add_arguments(self):
        parser = MagicMock()
        CLICommand.add_arguments(parser)

        # Verify parser.add_argument was called with the expected arguments
        self.assertEqual(parser.add_argument.call_count, 2)
        # Verify first call: -c option for config
        args, kwargs = parser.add_argument.call_args_list[0]
        self.assertEqual(args[0], '-c')
        self.assertEqual(kwargs['dest'], 'config')
        # Verify second call: --show option
        args, kwargs = parser.add_argument.call_args_list[1]
        self.assertEqual(args[0], '--show')
        self.assertEqual(kwargs['dest'], 'show')
        self.assertIs(kwargs['default'], False)

    def test_run_file_not_found(self):
        args = MagicMock()
        args.config = "nonexistent_file.yaml"

        with self.assertRaises(FileNotFoundError):
            CLICommand.run(args)

    def test_run_with_valid_input(self):
        atoms = read(INPUTS_DIR / 'structures/wz_ZnO.vasp')
        bs = read_json(INPUTS_DIR / 'band_structures/bs_wz_ZnO.json')
        N_val_e = 36
        system_input = SystemInput(
            structure=atoms,
            N_val_electrons=N_val_e,
            band_structure=bs,
            decoding_mask=DecodingMask([['G_0', 'G_1']]),
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_file_path = Path(temp_dir) / "config.yaml"
            temp_file_path.touch()  # Create the empty file
            args = MagicMock()
            args.config = temp_file_path
            args.show = False

            # Mock extract_system_inputs to return our mock system
            with patch('dsko.cli.prepare.extract_system_inputs', return_value=[system_input]):
                # Run the command
                CLICommand.run(args)

                # Assert the figure was saved
                self.assertTrue((temp_file_path.parent / f'dm_{system_input.name}.png').exists())


class TestExtractSystemInputs(unittest.TestCase):
    def setUp(self):
        # Create a patcher for SystemInput.from_args
        self.from_args_patcher = patch('dsko.cli.prepare.SystemInput.from_args')
        self.mock_from_args = self.from_args_patcher.start()
        # Configure the mock to return a mock SystemInput object
        self.mock_from_args.side_effect = lambda **kwargs: Mock(spec=SystemInput, **kwargs)

    def tearDown(self):
        self.from_args_patcher.stop()

    def test_basic_functionality(self):
        # Create input_args using argparse.Namespace
        input_args = argparse.Namespace(
            systems=['system1', 'system2'], system1={'param1': 'value1'}, system2={'param2': 'value2'}
        )

        # Call the function
        result = extract_system_inputs(input_args)

        # Check the result
        self.assertEqual(len(result), 2)
        self.mock_from_args.assert_any_call(param1='value1', name='system1')
        self.mock_from_args.assert_any_call(param2='value2', name='system2')

    def test_config_loading(self):
        # Create input_args with a config attribute
        input_args = argparse.Namespace(config='config.yaml')

        yaml_content = """
        systems:
          - system1
        system1:
          param1: value1
        """

        yaml_parsed = {'systems': ['system1'], 'system1': {'param1': 'value1'}}

        # Mock Path.exists to return True
        with patch('pathlib.Path.exists', return_value=True):
            # Mock open to return a file-like object with YAML content
            with patch('builtins.open', mock_open(read_data=yaml_content)):
                # Mock safe_load to return the parsed YAML
                with patch('yaml.safe_load', return_value=yaml_parsed):
                    # Call the function
                    result = extract_system_inputs(input_args)

                    # Check the result
                    self.assertEqual(len(result), 1)
                    self.mock_from_args.assert_called_once_with(param1='value1', name='system1')

    def test_missing_systems_key(self):
        # Create input_args without a systems attribute
        input_args = argparse.Namespace()

        # Call the function and expect an assertion error
        with self.assertRaises(AssertionError) as context:
            extract_system_inputs(input_args)

        self.assertEqual(str(context.exception), 'The inputs are not specified!')

    def test_missing_system_input(self):
        # Create input_args with a systems attribute but missing system input
        input_args = argparse.Namespace(systems=['system1'])

        # Call the function and expect an assertion error
        with self.assertRaises(AssertionError) as context:
            extract_system_inputs(input_args)

        self.assertEqual(str(context.exception), 'The input system1 is not specified!')

    def test_config_not_found(self):
        # Create input_args with a config attribute pointing to a non-existent file
        input_args = argparse.Namespace(config='nonexistent.yaml', systems=['system1'], system1={'param1': 'value1'})

        # Mock Path.exists to return False
        with patch('pathlib.Path.exists', return_value=False):
            # Call the function
            result = extract_system_inputs(input_args)

            # Check the result
            self.assertEqual(len(result), 1)
            self.mock_from_args.assert_called_once_with(param1='value1', name='system1')


if __name__ == '__main__':
    pytest.main()
