from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from dsko.common.io import IOEngine
from dsko.common.params import DftbAtomsParameters
from dsko.common.search_space import SearchSpace

DEFAULT_N_ITERS = 100
DEFAULT_N_JOBS = 8


def get_optimizer(name: str):
    if name == 'bayesian' or name == 'bo':
        from dsko.optimizers.BO import BayesianOptimization

        return BayesianOptimization
    elif name == 'pso':
        from dsko.optimizers.PSO import PSO

        return PSO
    else:
        raise NotImplementedError(f'The optimizer {name} is not implemented yet!')


class Optimizer(ABC):
    '''
    Abstract class for all optimizers to inherit from.
    '''

    def __init__(self, ioEngine: IOEngine, **kwargs):
        '''
        General constructor for all optimizers.

        Parameters:
        ----------
            ioEngine (IOEngine): Input-output engine.
        '''
        self.ioEngine: IOEngine = ioEngine
        self.step_counter = 0

    def _print_opt_step(self, dftb_params: DftbAtomsParameters, costs: list[float], calc_dir: Path):
        print(f'Step {self.step_counter}:')
        print(f'Calculation folder: {calc_dir.name}')
        print(f'Total cost: {np.around(np.sum(costs), 5)}')
        print('Costs:')
        for name, cost in zip(self.ioEngine.individual_costs_names, costs, strict=True):
            print(f'{name}: {np.around(cost, 5)}')
        print('----------------------------------')
        self.ioEngine.write(self.step_counter, dftb_params, costs, calc_dir)

    def set_search_space(self, search_space: SearchSpace):
        '''
        Set the search space for the optimizer.

        Args:
            search_space (SearchSpace): The search space.
        '''
        self.search_space: SearchSpace = search_space

    @abstractmethod
    def wrap_loss(self, loss_function: Callable, **kwargs) -> Callable:
        '''
        Wrap the loss function to be used by the optimizer.
        '''
        pass

    @abstractmethod
    def plot_results(self, *args, **kwargs):
        '''
        Plot the results of the optimization.
        '''
        pass

    @abstractmethod
    def optimize(self, loss_function, **kwargs) -> Any:
        '''
        Optimize the objective function with the given initial parameters.

        Args:
            loss_function (callable): The loss function to optimize.
            kwargs (dict): The initial parameters to start the optimization from.

        Returns:
            dict: The optimized parameters.
        '''
        pass
