import uuid
from pathlib import Path

import numpy as np
from ase import Atoms
from ase.units import kB

ALL_DFTB_MODELS = ['dftb2', 'dftb3']


def calc_fold_id() -> str:
    return f'params_{uuid.uuid4().hex[:8]}'


def prepare_calc_dir(home: Path = Path.cwd()) -> Path:
    '''
    Prepare folder for the dftb calculation generation.
    The folder will be created in the `calc_fold`, where DFTB calculation will be performed.

    Parameters:
    -----------
    calc_dir: Path
        Path to the future DFTB calculation directory.

    Returns:
    --------
    Path
        Path to the folder where `skf` files will be generated.
    '''

    assert home.is_dir(), f'The path {home} is not a directory!'
    calc_dir = home / 'calc_folds' / calc_fold_id()
    calc_dir = calc_dir.resolve()
    calc_dir.mkdir(parents=True, exist_ok=True)

    return calc_dir


def boltzmann_factor(structures: list[Atoms], option: str = 'uniform'):
    '''
    Parameters:
        structures: a list of ase.Atoms
        option: can be 'boltzmann', 'uniform' or 'identical'
    Output:
        bolt_f: a list of boltzmann factor of each structure
    '''
    T = 3000  # temperature in K
    N_STRUCTURES = len(structures)
    if option == 'boltzmann':
        energies = [struc.get_total_energy() / len(struc) for struc in structures]
        E_min = np.array(energies).min()
        w_equ = [np.exp(-(E - E_min) / (kB * T)) for E in energies]
        bolt_f = w_equ / sum(w_equ)
    elif option == 'uniform':
        bolt_f = [1 / N_STRUCTURES] * N_STRUCTURES
    elif option == 'identical':
        bolt_f = [1] * N_STRUCTURES
    else:
        raise ValueError('option should be "boltzmann", "uniform" or "identical"')
    return bolt_f
