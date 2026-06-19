import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

from dsko.common.io import IOEngine
from dsko.common.params import DftbAtomsParameters
from dsko.common.search_space import SearchSpace
from dsko.optimizers import Optimizer, get_optimizer


class TmpOptimizer(Optimizer):
    def wrap_loss(self, loss_function, **kwargs):
        raise NotImplementedError('This method must be implemented in the child class!')

    def plot_results(self, *args, **kwargs):
        raise NotImplementedError('This method must be implemented in the child class!')

    def optimize(self, loss_function, **kwargs):
        raise NotImplementedError('This method must be implemented in the child class!')


class TestGetOptimizer(unittest.TestCase):
    def test_get_optimizer_bayesian(self):
        optimizer_class = get_optimizer('bayesian')
        self.assertEqual(optimizer_class.__name__, 'BayesianOptimization')

    def test_get_optimizer_pso(self):
        optimizer_class = get_optimizer('pso')
        self.assertEqual(optimizer_class.__name__, 'PSO')

    def test_get_optimizer_not_implemented(self):
        with self.assertRaises(NotImplementedError):
            get_optimizer('non_existent_optimizer')


class TestOptimizerMethods(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ioEngine = MagicMock(spec=IOEngine)
        cls.optimizer = TmpOptimizer(cls.ioEngine)
        cls.optimizer.step_counter = 99
        cls.ioEngine.individual_costs_names = ['cost1', 'cost2', 'cost3']

    def test_print_opt_step(self):
        dftb_params = MagicMock(spec=DftbAtomsParameters)
        costs = [1.0, 2.0, 3.0]
        calc_dir = Path('/fake/path')

        with patch('builtins.print') as mocked_print:
            self.optimizer._print_opt_step(dftb_params, costs, calc_dir)
            mocked_print.assert_any_call('Calculation folder: path')
            mocked_print.assert_any_call('Total cost: 6.0')
            mocked_print.assert_any_call('Costs:')
            for name, cost in zip(self.ioEngine.individual_costs_names, costs, strict=True):
                mocked_print.assert_any_call(f'{name}: {np.around(cost, 5)}')
            mocked_print.assert_any_call('----------------------------------')

        self.ioEngine.write.assert_called_once_with(self.optimizer.step_counter, dftb_params, costs, calc_dir)

    def test_set_search_space(self):
        search_space = MagicMock(spec=SearchSpace)
        self.optimizer.set_search_space(search_space)
        self.assertEqual(self.optimizer.search_space, search_space)

    def test_wrap_loss(self):
        with self.assertRaises(NotImplementedError):
            self.optimizer.wrap_loss(None)

    def test_plot_results(self):
        with self.assertRaises(NotImplementedError):
            self.optimizer.plot_results()

    def test_optimize(self):
        with self.assertRaises(NotImplementedError):
            self.optimizer.optimize(None)


if __name__ == '__main__':
    unittest.main()
