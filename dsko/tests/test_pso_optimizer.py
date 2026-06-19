import shutil
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

from dsko.common.io import IOEngine
from dsko.common.params import DftbAtomsParameters
from dsko.optimizers.PSO import DEFAULT_HYPERPARAMS, DEFAULT_N_PARTICLES, PSO


class TestPSO(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.io_engine = MagicMock(spec=IOEngine)
        cls.io_engine.individual_costs_names = ['cost1', 'cost2']
        cls.pso = PSO(ioEngine=cls.io_engine)
        cls.pso.search_space = MagicMock()
        cls.pso.search_space.names = ['param1', 'param2']
        cls.pso.search_space.min_bounds = [0, 0]
        cls.pso.search_space.max_bounds = [1, 1]

        cls.loss_function = MagicMock()
        cls.workdir = Path('/tmp/test_pso')
        cls.workdir.mkdir(exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.workdir)

    def test_wrap_loss(self):
        loss_function = MagicMock(return_value=[1.0, 2.0])
        workdir = Path('/tmp')
        params_pool = [[0.1, 0.2], [0.3, 0.4]]

        self.pso.get_dftb_atoms_params = MagicMock(return_value=DftbAtomsParameters())
        self.pso._print_opt_step = MagicMock()
        wrapped_loss = self.pso.wrap_loss(loss_function, workdir)

        with patch('dsko.optimizers.PSO.prepare_calc_dir', return_value=workdir):
            result = wrapped_loss(params_pool)

        expected_result = np.array([3.0, 3.0])
        np.testing.assert_array_equal(result, expected_result)
        self.assertEqual(loss_function.call_count, len(params_pool))
        self.assertEqual(self.pso._print_opt_step.call_count, len(params_pool))

    @patch('dsko.optimizers.PSO.GlobalBestPSO')
    def test_optimize(self, MockGlobalBestPSO):
        mock_optimizer = MockGlobalBestPSO.return_value
        mock_optimizer.optimize.return_value = (0.0, np.zeros(len(self.pso.search_space.names)))

        best_cost, best_pos = self.pso.optimize(
            loss_function=self.loss_function,
            n_iters=10,
            n_particles=DEFAULT_N_PARTICLES,
            n_jobs=1,
            hyperparams=DEFAULT_HYPERPARAMS,
        )

        self.assertEqual(best_cost, 0.0)
        self.assertTrue(np.array_equal(best_pos, np.zeros(len(self.pso.search_space.names))))
        MockGlobalBestPSO.assert_called_once()

    @patch('dsko.optimizers.PSO.plt')
    def test_plot_results(self, mock_plt):
        self.pso.optimizer = MagicMock()
        self.pso.optimizer.cost_history = [1, 0.8, 0.6, 0.4, 0.2, 0.1]

        self.pso.plot_results(self.workdir)

        mock_plt.figure.assert_called_once()
        mock_plt.plot.assert_called_once_with(self.pso.optimizer.cost_history)
        mock_plt.xlabel.assert_called_once_with('Iterations')
        mock_plt.ylabel.assert_called_once_with('Cost (Fitness)')
        mock_plt.title.assert_called_once_with('Convergence Plot')
        mock_plt.savefig.assert_called_once_with(self.workdir / 'convergence.png')


if __name__ == '__main__':
    unittest.main()
