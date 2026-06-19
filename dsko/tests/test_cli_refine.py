import unittest
from copy import copy
from pathlib import Path
from unittest.mock import Mock, patch

from dsko.cli.refine import (
    DEFAULT_OUT_FILE,
    CLICommand,
    merge_skgen_inputs,
    tighten_grid,
)


class TestMergeSkgenInputs(unittest.TestCase):
    def setUp(self):
        # Create sample dictionaries for testing
        self.orig_dict = {
            'AtomParameters': {
                'H': {'param1': 1.0, 'param2': 2.0},
                'C': {'param1': 3.0, 'param2': 4.0},
            },
            'OnecenterParameters': {
                'H': {'onecenter1': 10.0},
                'C': {'onecenter1': 20.0},
            },
            'TwoCenterParameters': {
                '$special': {'value': 'special'},
                'H-H': {'existing': 'value'},
                '$SkTwocnt_300_150': {'IntegrationPoints': [300, 150]},
            },
        }

        self.res_dict = {
            'AtomParameters': {
                'H': {'param3': 5.0, 'param4': 6.0},
                'O': {'param1': 7.0, 'param2': 8.0},
            },
            'OnecenterParameters': {
                'H': {'onecenter2': 30.0},
                'O': {'onecenter1': 40.0},
            },
            'TwoCenterParameters': {
                '$EqGrid': {'EquidistantGrid': {'GridStart': 0.2, 'GridSeparation': 0.02}},
                'H-O': {'some': 'params'},
                '$SkTwocnt_300_150': {'IntegrationPoints': [300, 150]},
            },
        }

    def test_atom_parameters_merged(self):
        """Test that AtomParameters are correctly merged"""
        result = merge_skgen_inputs(self.orig_dict, copy(self.res_dict))

        # Check that orig_dict parameters are added to res_dict
        self.assertEqual(result['AtomParameters']['H']['param1'], 1.0)
        self.assertEqual(result['AtomParameters']['H']['param2'], 2.0)
        self.assertEqual(result['AtomParameters']['H']['param3'], 5.0)
        self.assertEqual(result['AtomParameters']['H']['param4'], 6.0)

        # Check that orig_dict elements not in res_dict are added
        self.assertIn('C', result['AtomParameters'])
        self.assertEqual(result['AtomParameters']['C']['param1'], 3.0)
        self.assertEqual(result['AtomParameters']['C']['param2'], 4.0)

        # Check that res_dict unique elements are preserved
        self.assertIn('O', result['AtomParameters'])
        self.assertEqual(result['AtomParameters']['O']['param1'], 7.0)
        self.assertEqual(result['AtomParameters']['O']['param2'], 8.0)

    def test_onecenter_parameters_merged(self):
        """Test that OnecenterParameters are correctly merged"""
        result = merge_skgen_inputs(self.orig_dict, copy(self.res_dict))

        # Check that orig_dict parameters are added to res_dict
        self.assertEqual(result['OnecenterParameters']['H']['onecenter1'], 10.0)
        self.assertEqual(result['OnecenterParameters']['H']['onecenter2'], 30.0)

        # Check that orig_dict elements not in res_dict are added
        self.assertIn('C', result['OnecenterParameters'])
        self.assertEqual(result['OnecenterParameters']['C']['onecenter1'], 20.0)

        # Check that res_dict unique elements are preserved
        self.assertIn('O', result['OnecenterParameters'])
        self.assertEqual(result['OnecenterParameters']['O']['onecenter1'], 40.0)

    def test_twocenter_parameters_with_reference_key(self):
        """Test that TwocenterParameters are correctly handled with reference key present"""
        result = merge_skgen_inputs(self.orig_dict, copy(self.res_dict))

        # Check that special keys (starting with $) are preserved
        self.assertIn('$EqGrid', result['TwoCenterParameters'])
        self.assertIn('$SkTwocnt_300_150', result['TwoCenterParameters'])

        # Check that all element combinations get parameters
        expected_combinations = ['H-H', 'H-C', 'H-O', 'C-C', 'C-O', 'O-O']
        for combo in expected_combinations:
            self.assertIn(combo, result['TwoCenterParameters'])
            self.assertEqual(result['TwoCenterParameters'][combo]['Grid'], '$EqGrid')
            self.assertEqual(result['TwoCenterParameters'][combo]['Calculator'], '$SkTwocnt_300_150')

    @patch('builtins.print')
    def test_twocenter_parameters_without_reference_key(self, mock_print):
        """Test that TwocenterParameters are correctly handled without reference key"""
        # Remove reference key from res_dict
        res_dict_no_ref = copy(self.res_dict)
        res_dict_no_ref['TwoCenterParameters'] = {
            '$EqGrid': {'EquidistantGrid': {'GridStart': 0.2, 'GridSeparation': 0.02}},
            'H-O': {'some': 'params'},
        }

        result = merge_skgen_inputs(self.orig_dict, res_dict_no_ref)

        # Check that warning was printed
        mock_print.assert_called_once_with("Warning: Reference 2-center parameters $SkTwocnt_300_150 not found")

        # Check that default ref_2c_params is used
        expected_ref = {'Sktwocnt': {'IntegrationPoints': [400, 200]}}
        expected_combinations = ['H-H', 'H-C', 'H-O', 'C-C', 'C-O', 'O-O']
        for combo in expected_combinations:
            self.assertIn(combo, result['TwoCenterParameters'])
            self.assertEqual(result['TwoCenterParameters'][combo]['Grid'], '$EqGrid')
            self.assertEqual(
                result['TwoCenterParameters'][combo]['Calculator']['Sktwocnt']['IntegrationPoints'],
                expected_ref['Sktwocnt']['IntegrationPoints'],
            )

    def test_all_element_combinations(self):
        """Test that all element combinations are included"""
        # Create dictionaries with more elements
        orig_dict = {
            'AtomParameters': {'H': {}, 'C': {}, 'N': {}},
            'OnecenterParameters': {'H': {}, 'C': {}, 'N': {}},
            'TwoCenterParameters': {'$SkTwocnt_300_150': {}},
        }

        res_dict = {
            'AtomParameters': {'O': {}, 'S': {}},
            'OnecenterParameters': {'O': {}, 'S': {}},
            'TwoCenterParameters': {'$EqGrid': {}, '$SkTwocnt_300_150': {}},
        }

        result = merge_skgen_inputs(orig_dict, res_dict)

        expected_combinations = [
            'H-H',
            'H-C',
            'H-N',
            'H-O',
            'H-S',
            'C-C',
            'C-N',
            'C-O',
            'C-S',
            'N-N',
            'N-O',
            'N-S',
            'O-O',
            'O-S',
            'S-S',
        ]

        for combo in expected_combinations:
            self.assertIn(combo, result['TwoCenterParameters'])


class TestTightenGrid(unittest.TestCase):
    def test_tighten_grid(self):
        """Test that tighten_grid correctly modifies the grid parameters."""
        # Create a sample input dictionary
        res_dict = {'TwoCenterParameters': {'$EqGrid': {'EquidistantGrid': {'GridStart': 0.5, 'GridSeparation': 0.05}}}}

        # Call the function to modify the dictionary
        tighten_grid(res_dict)

        # Verify that the dictionary has been modified as expected
        self.assertEqual(res_dict['TwoCenterParameters']['$EqGrid']['EquidistantGrid']['GridStart'], 0.1)
        self.assertEqual(res_dict['TwoCenterParameters']['$EqGrid']['EquidistantGrid']['GridSeparation'], 0.01)

    def test_tighten_grid_missing_structure(self):
        """Test that tighten_grid handles missing nested structure gracefully."""
        # Create a sample input dictionary with missing structure
        res_dict = {'TwoCenterParameters': {}}

        # This should raise a KeyError
        with self.assertRaises(KeyError):
            tighten_grid(res_dict)


class TestCLICommand(unittest.TestCase):
    def test_add_arguments(self):
        """Test that add_arguments adds the right arguments to the parser"""
        mock_parser = Mock()
        CLICommand.add_arguments(mock_parser)

        # Check that the parser's add_argument was called with the right arguments
        calls = mock_parser.add_argument.call_args_list
        self.assertEqual(len(calls), 3)  # Three add_argument calls

        # Check the first call for inputs
        args, kwargs = calls[0]
        self.assertIn('-i', args)
        self.assertIn('--inputs', args)

        # Check the second call for refine
        args, kwargs = calls[1]
        self.assertIn('-r', args)
        self.assertIn('--refine', args)
        self.assertEqual(kwargs.get('action'), 'store_true')

        # Check the third call for output
        args, kwargs = calls[2]
        self.assertIn('-o', args)
        self.assertIn('--output', args)
        self.assertEqual(kwargs.get('default'), DEFAULT_OUT_FILE)

    @patch('dsko.cli.refine.hsd.load')
    @patch('dsko.cli.refine.hsd.dump')
    @patch('dsko.cli.refine.merge_skgen_inputs')
    @patch('dsko.cli.refine.tighten_grid')
    @patch('pathlib.Path.is_file')
    def test_run_valid_inputs(self, mock_is_file, mock_tighten_grid, mock_merge, mock_dump, mock_load):
        """Test the run method with valid inputs"""
        # Setup mocks
        mock_is_file.return_value = True
        mock_load.side_effect = [{'data1': 'value1'}, {'data2': 'value2'}]
        mock_merge.return_value = {'merged': 'data'}

        # Create mock args
        args = Mock()
        args.inputs = ['input1.hsd', 'input2.hsd']
        args.output = 'output.hsd'
        args.refine = False

        # Run the command
        CLICommand.run(args)

        # Check that the right functions were called
        mock_is_file.assert_called()
        self.assertEqual(mock_load.call_count, 2)
        mock_merge.assert_called_once()
        mock_tighten_grid.assert_called_once()
        mock_dump.assert_called_once_with({'merged': 'data'}, 'output.hsd')

    @patch('pathlib.Path.is_file')
    def test_run_file_not_found(self, mock_is_file):
        """Test the run method when a file is not found"""
        # Setup mock
        mock_is_file.return_value = False

        # Create mock args
        args = Mock()
        args.inputs = ['nonexistent.hsd']

        # Check that calling run raises FileNotFoundError
        with self.assertRaises(FileNotFoundError):
            CLICommand.run(args)

    @patch('dsko.cli.refine.hsd.load')
    @patch('dsko.cli.refine.hsd.dump')
    @patch('dsko.cli.refine.merge_skgen_inputs')
    @patch('dsko.cli.refine.tighten_grid')
    @patch('pathlib.Path.is_file')
    @patch('dsko.cli.refine.SkProgs.run_skgen')
    @patch('pathlib.Path.cwd')
    def test_run_with_refine(
        self, mock_cwd, mock_run_skgen, mock_is_file, mock_tighten_grid, mock_merge, mock_dump, mock_load
    ):
        """Test the run method with refine=True"""
        # Setup mocks
        mock_is_file.return_value = True
        test_dict = {'AtomParameters': {'H': {}, 'C': {}}}
        mock_load.return_value = test_dict
        mock_merge.return_value = test_dict
        mock_cwd.return_value = Path("/dummy/path")

        # Create mock args
        args = Mock()
        args.inputs = ['input1.hsd']
        args.output = 'output.hsd'
        args.refine = True

        # Run the command
        CLICommand.run(args)

        # Check that SkProgs.run_skgen was called
        mock_run_skgen.assert_called_once()
        # Check the arguments
        call_args = mock_run_skgen.call_args[1]
        self.assertEqual(sorted(call_args['all_elements']), ['C', 'H'])
        self.assertEqual(call_args['config_file'], Path('output.hsd'))

    def test_merge_skgen_inputs(self):
        """Test merging of skgen inputs"""
        # Create test data
        orig_dict = {
            'AtomParameters': {'H': {'param1': 'value1'}, 'C': {'param2': 'value2'}},
            'OnecenterParameters': {'H': {'param3': 'value3'}},
            'TwoCenterParameters': {'$SkTwocnt_300_150': {'config': 'value'}, 'H-C': {'old': 'data'}},
        }

        res_dict = {
            'AtomParameters': {'H': {'param4': 'value4'}, 'O': {'param5': 'value5'}},
            'OnecenterParameters': {'O': {'param6': 'value6'}},
            'TwoCenterParameters': {
                '$SkTwocnt_300_150': {'config': 'new_value'},
                'H-O': {'data': 'value'},
                'non_dollar_key': {'should': 'be_removed'},
            },
        }

        # Call the function
        result = merge_skgen_inputs(orig_dict, res_dict)

        # Check the results
        self.assertEqual(result['AtomParameters']['H'], {'param1': 'value1', 'param4': 'value4'})
        self.assertEqual(result['AtomParameters']['C'], {'param2': 'value2'})
        self.assertEqual(result['AtomParameters']['O'], {'param5': 'value5'})

        self.assertEqual(result['OnecenterParameters']['H'], {'param3': 'value3'})
        self.assertEqual(result['OnecenterParameters']['O'], {'param6': 'value6'})

        # Check that TwoCenterParameters has all combinations and non-dollar keys are removed
        self.assertIn('H-C', result['TwoCenterParameters'])
        self.assertIn('H-O', result['TwoCenterParameters'])
        self.assertIn('C-O', result['TwoCenterParameters'])
        self.assertNotIn('non_dollar_key', result['TwoCenterParameters'])

    def test_tighten_grid(self):
        """Test the tighten_grid function"""
        # Create test data
        res_dict = {'TwoCenterParameters': {'$EqGrid': {'EquidistantGrid': {'GridStart': 0.5, 'GridSeparation': 0.05}}}}

        # Call the function
        tighten_grid(res_dict)

        # Check that the grid parameters were updated correctly
        self.assertEqual(res_dict['TwoCenterParameters']['$EqGrid']['EquidistantGrid']['GridStart'], 0.1)
        self.assertEqual(res_dict['TwoCenterParameters']['$EqGrid']['EquidistantGrid']['GridSeparation'], 0.01)


if __name__ == '__main__':
    unittest.main()
