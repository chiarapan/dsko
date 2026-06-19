import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from skopt.space import Real

from dsko.common.params import DftbAtomsParameters
from dsko.common.search_space import SearchSpace
from dsko.optimizers.BO import BayesianOptimization


class TestBayesianOptimization(unittest.TestCase):
    def test_init(self):
        """Test that initialization works properly"""
        mock_ioengine = Mock()
        bo = BayesianOptimization(ioEngine=mock_ioengine)
        self.assertEqual(bo.ioEngine, mock_ioengine)

    def test_prepare_search_space(self):
        """Test that the search space is created correctly"""
        mock_ioengine = Mock()
        bo = BayesianOptimization(ioEngine=mock_ioengine)

        # Mock the search_space attribute
        bo.search_space = SearchSpace(['param1', 'param2'], [0.5, 0.0], [0.1, -2.0], [1.0, 2.0])

        search_space = bo._prepare_search_space()

        self.assertEqual(len(search_space), 2)
        self.assertIsInstance(search_space[0], Real)
        self.assertEqual(search_space[0].name, 'param1')
        self.assertEqual(search_space[0].low, 0.1)
        self.assertEqual(search_space[0].high, 1.0)

        self.assertIsInstance(search_space[1], Real)
        self.assertEqual(search_space[1].name, 'param2')
        self.assertEqual(search_space[1].low, -2.0)
        self.assertEqual(search_space[1].high, 2.0)

    def test_wrap_loss(self):
        """Test the loss function wrapper"""
        mock_ioengine = Mock()
        bo = BayesianOptimization(ioEngine=mock_ioengine)

        # Mock methods and attributes
        bo.search_space = SearchSpace(['param1'], [0.5], [0.1], [1.0])
        bo._prepare_search_space = Mock(return_value=[Real(name='param1', low=0.1, high=1.0)])
        # bo._get_params_from_point = Mock(return_value={'param1': 0.5})
        bo._print_opt_step = Mock()
        bo.get_dftb_atoms_params = Mock(return_value=DftbAtomsParameters())

        # Create a mock loss function
        mock_loss_function = Mock(return_value=[1.0])

        # Create a temporary directory for testing
        with tempfile.TemporaryDirectory() as tmpdirname:
            wrapped_loss = bo.wrap_loss(mock_loss_function, workdir=tmpdirname)

            # Test the wrapped loss function
            with patch('dsko.optimizers.BO.prepare_calc_dir', return_value=Path(tmpdirname)):
                result = wrapped_loss([0.5])  # Call with a list of parameter values

                # Check that the loss function was called
                mock_loss_function.assert_called_once()
                # bo._get_params_from_point.assert_called_once()
                bo._print_opt_step.assert_called_once()
                self.assertEqual(result, 1.0)  # Sum of the costs

    def test_optimize_new_run(self):
        """Test optimization with no existing checkpoint"""
        mock_ioengine = Mock()
        mock_ioengine.outdir = Path(tempfile.mkdtemp())

        bo = BayesianOptimization(ioEngine=mock_ioengine)

        # Mock methods and attributes
        bo._prepare_search_space = Mock(return_value=[Real(name='param1', low=0.1, high=1.0)])
        bo.search_space = MagicMock()
        bo.search_space.defaults = [0.5]

        # Mock the gp_minimize function
        mock_result = Mock()
        mock_result.fun = 1.0
        mock_result.x = [0.7]

        with (
            patch('dsko.optimizers.BO.gp_minimize', return_value=mock_result),
            patch('pathlib.Path.exists', return_value=False),
        ):
            mock_loss_function = Mock()
            result = bo.optimize(mock_loss_function, n_iters=10, n_jobs=1)

            self.assertEqual(result, (1.0, [0.7]))
            self.assertEqual(bo.res, mock_result)

    def test_optimize_with_checkpoint(self):
        """Test optimization with an existing checkpoint"""
        mock_ioengine = Mock()
        tmp_dir = tempfile.mkdtemp()
        mock_ioengine.outdir = Path(tmp_dir)

        bo = BayesianOptimization(ioEngine=mock_ioengine)

        # Mock methods and attributes
        bo._prepare_search_space = Mock(return_value=[Real(name='param1', low=0.1, high=1.0)])

        # Mock checkpoint loading
        mock_res = Mock()
        mock_res.x_iters = [[0.3], [0.4]]
        mock_res.func_vals = [2.0, 1.5]

        mock_result = Mock()
        mock_result.fun = 1.0
        mock_result.x = [0.7]

        with (
            patch('dsko.optimizers.BO.load', return_value=mock_res),
            patch('dsko.optimizers.BO.gp_minimize', return_value=mock_result),
            patch('pathlib.Path.exists', return_value=True),
        ):
            mock_loss_function = Mock()
            result = bo.optimize(mock_loss_function, n_iters=10, n_jobs=1)

            self.assertEqual(result, (1.0, [0.7]))
            self.assertEqual(bo.res, mock_result)

    def test_plot_results(self):
        """Test plotting optimization results"""
        mock_ioengine = Mock()
        bo = BayesianOptimization(ioEngine=mock_ioengine)

        # Create a mock result
        bo.res = Mock()

        # Create a temporary directory for testing
        with tempfile.TemporaryDirectory() as tmpdirname:
            workdir = Path(tmpdirname)

            # Mock the plotting functions
            with (
                patch('dsko.optimizers.BO.plot_convergence') as mock_plot_convergence,
                patch('dsko.optimizers.BO.plot_evaluations') as mock_plot_evaluations,
                patch('dsko.optimizers.BO.plot_objective') as mock_plot_objective,
                patch('matplotlib.pyplot.savefig') as mock_savefig,
                patch('matplotlib.pyplot.clf'),
            ):
                # Mock figure objects for the plot functions
                mock_eval_figure = Mock()
                mock_eval = Mock()
                mock_eval.figure = mock_eval_figure
                mock_plot_evaluations.return_value = mock_eval

                mock_obj_figure = Mock()
                mock_obj = Mock()
                mock_obj.figure = mock_obj_figure
                mock_plot_objective.return_value = mock_obj

                # Call the plot_results method
                bo.plot_results(workdir)

                # Check that all the plotting functions were called
                mock_plot_convergence.assert_called_once_with(bo.res)
                mock_plot_evaluations.assert_called_once()
                mock_plot_objective.assert_called_once()
                self.assertGreaterEqual(mock_savefig.call_count, 1)
