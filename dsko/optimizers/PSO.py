import multiprocessing as mp
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pyswarms.single.global_best as pyswarms_global_best
from matplotlib import pyplot as plt
from pyswarms.single.global_best import GlobalBestPSO

from dsko.common import prepare_calc_dir
from dsko.common.io import IOEngine
from dsko.optimizers import DEFAULT_N_ITERS, Optimizer

# Constants

DEFAULT_N_PARTICLES = 16
DEFAULT_HYPERPARAMS = {'c1': 0.5, 'c2': 0.3, 'w': 0.9}

_OBJECTIVE_FUNC: Callable | None = None


def _objective_func_proxy(pool):
    if _OBJECTIVE_FUNC is None:
        raise RuntimeError('PSO multiprocessing objective function is not initialized')
    return _OBJECTIVE_FUNC(pool)


# Picklable objective wrapper used by PSO.


class _PSOObjectiveFunc:
    def __init__(self, optimizer_instance, loss_function, workdir):
        self.optimizer = optimizer_instance
        self.search_space_names = optimizer_instance.search_space.names
        self.get_dftb_atoms_params = optimizer_instance.get_dftb_atoms_params
        self.loss_function = loss_function
        self.workdir = workdir

    def __call__(self, pool):
        res = []
        self.optimizer.step_counter += 1
        for params in pool:
            calc_dir = prepare_calc_dir(home=self.workdir)
            params_dict = {n: p for n, p in zip(self.search_space_names, params, strict=True)}
            dftb_params = self.get_dftb_atoms_params(params=params_dict)
            costs = self.loss_function(params=dftb_params, calc_dir=calc_dir)
            self.optimizer._print_opt_step(dftb_params, costs, calc_dir)
            res.append(np.sum(costs))
        return np.array(res)


# PSO optimizer implementation.


class PSO(Optimizer):
    '''
    Particle Swarm Optimization algorithm.
    '''

    name = 'PSO'

    def __init__(self, ioEngine: IOEngine, **kwargs):
        super().__init__(ioEngine=ioEngine)

    def wrap_loss(self, loss_function: Callable, workdir, **kwargs) -> Callable:
        return _PSOObjectiveFunc(self, loss_function, workdir)

    def optimize(
        self,
        loss_function,
        n_iters: int = DEFAULT_N_ITERS,
        n_particles: int = DEFAULT_N_PARTICLES,
        n_jobs: int | None = None,
        hyperparams: dict | None = DEFAULT_HYPERPARAMS,
        **kwargs,
    ):
        '''
        Optimize the objective function with the given initial parameters.

        Parameters:
        -----------
        loss_function (callable):
            The objective function to optimize.
        workdir (Path):
            The working directory.
        n_iters (int):
            The number of iterations.
        n_particles (int):
            The number of particles in the swarm
        n_jobs (int):
            The number of jobs to run in parallel.
        hyperparams (dict):
            Particle swarm hyperparameters c1, c2, w; see https://ieeexplore.ieee.org/document/699146
        kwargs:
            Additional keyword arguments.

        Returns:
            dict: The optimized parameters.
        '''

        assert hyperparams['c1'] > 0, 'c1 should be a positive constant'
        assert hyperparams['c2'] > 0, 'c2 should be a positive constant'
        assert hyperparams['w'] > 0, 'w should be a positive constant'

        # Set-up hyperparameters
        self.optimizer = GlobalBestPSO(
            n_particles=n_particles,
            dimensions=len(self.search_space),
            options=hyperparams,
            bounds=(
                np.array(self.search_space.min_bounds),
                np.array(self.search_space.max_bounds),
            ),
        )

        n_processes = n_jobs if n_jobs is not None and n_jobs > 1 else None
        objective_func = loss_function
        original_mp_module = None

        if n_processes is not None:
            try:
                fork_context = mp.get_context('fork')
            except ValueError:
                fork_context = None

            if fork_context is not None:
                global _OBJECTIVE_FUNC
                _OBJECTIVE_FUNC = loss_function
                objective_func = _objective_func_proxy
                original_mp_module = pyswarms_global_best.mp
                pyswarms_global_best.mp = fork_context

        try:
            best_cost, best_pos = self.optimizer.optimize(
                objective_func=objective_func, iters=n_iters, n_processes=n_processes
            )
        except TypeError as e:
            if n_processes is not None and original_mp_module is None and 'cannot pickle' in str(e):
                raise RuntimeError(
                    'PSO parallel execution failed because the objective function state is not picklable. '
                    'Use a fork-capable platform/runtime or make the objective picklable.'
                ) from e
            raise
        finally:
            if original_mp_module is not None:
                pyswarms_global_best.mp = original_mp_module
                _OBJECTIVE_FUNC = None
        return best_cost, best_pos

    def plot_results(self, workdir: Path):
        plt.clf()
        plt.figure()
        plt.plot(self.optimizer.cost_history)
        plt.xlabel('Iterations')
        plt.ylabel('Cost (Fitness)')
        plt.title('Convergence Plot')
        plt.savefig(workdir / 'convergence.png')
