import argparse
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import yaml

from dsko.cli.optimize import DEFAULT_OUT_DIR, CLICommand, prepare_args


class TestCLICommand(unittest.TestCase):
    def test_add_arguments(self):
        """Test that add_arguments adds the correct arguments to a parser"""
        parser = argparse.ArgumentParser()
        CLICommand.add_arguments(parser)

        # Convert parser to namespace with default values
        args = parser.parse_args([])

        # Check the default values
        self.assertTrue(hasattr(args, 'config'))
        self.assertIsNone(args.config)
        self.assertTrue(hasattr(args, 'verbose'))
        self.assertFalse(args.verbose)
        self.assertTrue(hasattr(args, 'outdir'))
        self.assertEqual(args.outdir, DEFAULT_OUT_DIR)

    def test_run_file_not_found(self):
        """Test that run raises FileNotFoundError when config file doesn't exist"""
        args = Mock()
        args.config = "nonexistent_file.yaml"

        with patch('pathlib.Path.exists', return_value=False):
            with pytest.raises(FileNotFoundError):
                CLICommand.run(args)

    def test_run_success(self):
        """Test that run executes the optimization process correctly"""
        # Setup mock arguments and config file
        args = Mock()
        with tempfile.NamedTemporaryFile(suffix='.yaml') as temp_file:
            args.config = temp_file.name

            # Create a mock prepare_args function to return a prepared args dict
            mock_args = {
                'outdir': Path('/tmp/test'),
                'optimizer': {'type': 'BO', 'n_iters': 10},
                'system_inputs': [],
                'targets': [{'wf_conf': True}],
                'dftb': {'skgenerator': 'test'},
            }

            with patch('dsko.cli.optimize.prepare_args', return_value=mock_args):
                # Mock dependent classes and methods
                mock_dftb_params_optimizer = Mock()
                mock_dftb_params_optimizer.cost_names = ["cost1"]
                mock_dftb_params_optimizer.targets = ["target1"]
                mock_dftb_params_optimizer.run.return_value = (1.0, [0.5])

                mock_ioengine = Mock()
                mock_ioengine.read_all_results.return_value = Mock()
                mock_ioengine.read_all_results().best_folder.return_value = Path('/tmp/best')

                mock_optimizer = Mock()

                with patch('dsko.cli.optimize.DftbParamsOptimizer', return_value=mock_dftb_params_optimizer):
                    with patch('dsko.cli.optimize.IOEngine', return_value=mock_ioengine):
                        with patch('dsko.cli.optimize.get_optimizer', return_value=lambda **kwargs: mock_optimizer):
                            with patch('dsko.cli.optimize.Path.exists', return_value=True):
                                with patch('dsko.cli.optimize.shutil.copytree'):
                                    # Execute the function
                                    CLICommand.run(args)

                                    # Verify the function executed as expected
                                    mock_dftb_params_optimizer.set_optimizer.assert_called_once_with(mock_optimizer)
                                    mock_dftb_params_optimizer.set_ioEngine.assert_called_once_with(mock_ioengine)
                                    mock_dftb_params_optimizer.run.assert_called_once()
                                    mock_dftb_params_optimizer.plot_results.assert_called_once()


class TestPrepareArgs(unittest.TestCase):
    def test_prepare_args_basic(self):
        """Test basic argument preparation"""
        with tempfile.NamedTemporaryFile(suffix='.yaml') as config_file:
            # Create a minimal valid config
            config = {
                'systems': ['system1'],
                'system1': {'path': '/path/to/system1', 'reference': '/path/to/reference'},
                'targets': [{'wf_conf': True}],
                'optimizer': {'type': 'BO'},
                'dftb': {'skgenerator': 'test'},
            }

            yaml.dump(config, open(config_file.name, 'w'))

            # Create input args
            input_args = Mock()
            input_args.config = config_file.name
            input_args.outdir = str(Path('/tmp/test'))

            with patch('pathlib.Path.exists', return_value=True):
                with patch('pathlib.Path.mkdir'):
                    with patch('dsko.cli.optimize.SystemInput.from_args', return_value=Mock()):
                        with patch('dsko.cli.optimize.shutil.copy'):
                            args = prepare_args(input_args)

                            self.assertIn('system_inputs', args)
                            self.assertIn('targets', args)
                            self.assertIn('optimizer', args)
                            self.assertIn('dftb', args)
                            self.assertEqual(args['outdir'], Path('/tmp/test'))

    def test_prepare_args_with_reference(self):
        """Test argument preparation with reference parameters"""
        with (
            tempfile.NamedTemporaryFile(suffix='.yaml') as config_file,
            tempfile.NamedTemporaryFile(suffix='.json') as ref_params_file,
        ):
            # Create reference params file
            json.dump({}, open(ref_params_file.name, 'w'))

            # Create config with reference
            config = {
                'systems': ['system1'],
                'system1': {'path': '/path/to/system1', 'reference': '/path/to/reference'},
                'targets': [{'wf_conf': True}],
                'optimizer': {'type': 'BO'},
                'dftb': {'skgenerator': 'test'},
                'reference': {'params': ref_params_file.name},
            }

            yaml.dump(config, open(config_file.name, 'w'))

            # Create input args
            input_args = Mock()
            input_args.config = config_file.name
            input_args.outdir = str(Path('/tmp/test'))

            with patch('pathlib.Path.exists', return_value=True):
                with patch('pathlib.Path.mkdir'):
                    with patch('dsko.cli.optimize.SystemInput.from_args', return_value=Mock()):
                        with patch('dsko.cli.optimize.DftbAtomsParameters.from_dict', return_value=Mock()):
                            with patch('dsko.cli.optimize.shutil.copy'):
                                args = prepare_args(input_args)

                                self.assertIn('reference', args)
                                self.assertIn('weights', args['reference'])
                                self.assertIsNone(args['reference']['weights'])

    def test_prepare_args_with_invalid_inputs(self):
        """Test argument preparation with invalid inputs"""
        with tempfile.NamedTemporaryFile(suffix='.yaml') as config_file:
            # Create an invalid config (missing targets)
            config = {
                'systems': ['system1'],
                'system1': {'structure': '/path/to/system1', 'N_val_electrons': 3},
                'optimizer': {'type': 'BO'},
                'dftb': {'skgenerator': 'test'},
            }

            yaml.dump(config, open(config_file.name, 'w'))

            # Create input args
            input_args = Mock()
            input_args.config = config_file.name
            input_args.outdir = str(Path('/tmp/test'))

            with patch('pathlib.Path.exists', return_value=True):
                with patch('pathlib.Path.mkdir'):
                    with patch('dsko.cli.optimize.SystemInput.from_args', return_value=Mock()):
                        with pytest.raises(AssertionError, match="The targets are not specified!"):
                            prepare_args(input_args)


if __name__ == '__main__':
    unittest.main()
