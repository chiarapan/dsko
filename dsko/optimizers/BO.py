from collections.abc import Callable
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from skopt import gp_minimize, load
from skopt.callbacks import CheckpointSaver
from skopt.plots import plot_convergence, plot_evaluations, plot_objective
from skopt.space import Real
from skopt.utils import use_named_args

from dsko.common import prepare_calc_dir
from dsko.common.io import IOEngine
from dsko.common.params import DftbAtomsParameters
from dsko.optimizers import DEFAULT_N_ITERS, DEFAULT_N_JOBS, Optimizer

# Constants
DEFAULT_CHECKPOINT_FILE = 'checkpoint.pkl'


class BayesianOptimization(Optimizer):
    '''
    Bayesian optimization of the parameters of a DFTB Hamiltonian for a set of elements and structures,
    by minimizing the difference between the DFTB and DFT band structures.
    '''

    def __init__(self, ioEngine: IOEngine, **kwargs):
        '''
        Parameters:
        -----------
        all_elements: List[str]
            List of all elements in the structures.
        elements: List[str]
            List of elements to be optimized.
        targets: List[str]
            List of parameters to be optimized.
        ioEngine: IOEngine
            Object to write the optimization proceedings to.
        '''

        super().__init__(ioEngine=ioEngine)

    def _prepare_search_space(self):
        '''
        Returns:
        --------
        search_space: List[skopt.space.Dimension]
            List of the search space dimensions.
        defaults: List[float]
            List of the default values for the search space dimensions.
        '''

        search_space = []
        for name, _, min, max in self.search_space:
            search_space.append(Real(name=name, low=min, high=max, prior='uniform'))
        return search_space

    def wrap_loss(self, loss_function: Callable, workdir, **kwargs) -> Callable:
        search_space = self._prepare_search_space()

        @use_named_args(search_space)
        def loss_func_wrapper(**params):
            self.step_counter += 1
            calc_dir = prepare_calc_dir(home=workdir)
            dftb_params: DftbAtomsParameters = self.get_dftb_atoms_params(params=params)

            costs: list[float] = loss_function(params=dftb_params, calc_dir=calc_dir)
            self._print_opt_step(dftb_params, costs, calc_dir)
            return np.sum(costs)

        return loss_func_wrapper

    def optimize(self, loss_function, n_iters: int = DEFAULT_N_ITERS, n_jobs: int = DEFAULT_N_JOBS, **kwargs):
        '''
        Bayesian Optimization of the parameters of a DFTB Hamiltonian
        for a set of elements and structures, by minimizing the difference between
        the DFTB and DFT band structures.

        Parameters:
        -----------
        loss_function: LossFunction
            Object containing the DFTB and DFT band structures.

        Returns:
        --------
        res: OptimizeResult
            Object containing the optimization results.
        '''

        search_space = self._prepare_search_space()

        compress_level = 9
        checkpoint_file = self.ioEngine.outdir / DEFAULT_CHECKPOINT_FILE
        if checkpoint_file.exists():
            res = load(checkpoint_file)
            x0 = res.x_iters
            y0 = res.func_vals
        else:
            x0 = self.search_space.defaults
            y0 = None

        checkpoint_saver = CheckpointSaver(checkpoint_file, compress=compress_level, store_objective=False)

        res = gp_minimize(
            func=loss_function,
            dimensions=search_space,
            n_calls=n_iters,
            acq_func='EI',
            x0=x0,
            y0=y0,
            n_jobs=n_jobs,
            callback=[checkpoint_saver],
        )
        self.res = res
        return res.fun, res.x

    def plot_results(self, workdir: Path):
        '''Plot the result of the optimization.'''
        # plot_convergence(self.res)
        # plot_evaluations(self.res)
        # plot_gaussian_process(self.res)
        # plot_objective(self.res)
        # plot_objective_2D(self.res)

        # ============================================================================ #
        # Plotting

        plt.clf()
        plot_convergence(self.res)
        plt.savefig(workdir / 'convergence.png', dpi=300)
        plt.clf()

        eval = plot_evaluations(self.res, bins=20)
        eval.figure.savefig(workdir / 'eval.png', dpi=300, bbox_inches='tight')

        obj = plot_objective(self.res, sample_source='result')
        obj.figure.savefig(workdir / 'obj.png', dpi=300, bbox_inches='tight')
