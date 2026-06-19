import hsd
import numpy as np

KSPACING = 0.05


def GENERAL_PARAMS(
    ShellResolvedScc: bool = True,
    SCCTolerance: float = 1.0e-8,
    fermi_temperature: float = 0.0001,
):
    assert SCCTolerance > 0, 'SCCTolerance must be positive'
    assert fermi_temperature > 0, 'Fermi temperature must be positive'

    return {
        'Hamiltonian_': 'DFTB',
        'Hamiltonian_Filling_': 'Fermi',
        'Hamiltonian_Filling_Temperature': fermi_temperature,  # T in atomic units
        'Hamiltonian_ForceEvaluation': 'dynamics',
        'Hamiltonian_MaxSCCIterations': 500,
        # filling and mixer flags are optional
        'Hamiltonian_Mixer_': 'Broyden',
        'Hamiltonian_Mixer_MixingParameter': 0.1,
        # 'Hamiltonian_Dispersion' : 'LennardJones{Parameters = UFFParameters{}}',	## no dispersion
        'Hamiltonian_PolynomialRepulsive': 'SetForAll {YES}',
        'Hamiltonian_SCC': 'YES',
        'Hamiltonian_SCCTolerance': SCCTolerance,
        'Hamiltonian_ShellResolvedScc': 'Yes' if ShellResolvedScc else 'No',
        'Options_': '',
        'Options_WriteResultsTag': 'Yes',  # Default:No
        'Options_WriteDetailedOut': 'Yes',
        # Parser options
        'ParserOptions_': '',
        'ParserOptions_IgnoreUnprocessedNodes': 'Yes',
        'ParserOptions_ParserVersion': 10,
    }


def get_additional_params(type: str):
    '''
    type: 'band' or 'static' or 'opt_geometry'
    '''

    params = {}

    if type == 'scf':
        params.update(
            {
                'Hamiltonian_MaxSCCIterations': 500,
                'Hamiltonian_ReadInitialCharges': 'No',
                'Analysis_': '',
                'Analysis_PrintForces': 'Yes',
                # For older versions too
                'Analysis_CalculateForces': 'Yes',
            }
        )  # Static calculation
    elif type == 'band':
        params.update(
            {
                'Hamiltonian_ReadInitialCharges': 'Yes',
                'Hamiltonian_MaxSCCIterations': 1,
                'Hamiltonian_SCCTolerance': 1e6,
                'Options_SkipChargeTest': 'Yes',
            }
        )
    else:
        raise ValueError('type must be band or static or opt_geometry')
    return params


def get_spin_params(
    spin_constants: dict[str, float],
    relax_spins: bool = True,
    initial_spins: list[float] = [],
):
    spin_polarization = {
        'Colinear': {
            'RelaxTotalSpin': 'Yes' if relax_spins else 'No',
        }
    }
    if initial_spins:
        spin_polarization['Colinear'].update({'InitialSpins': {'AllAtomSpins': initial_spins}})

    params = {
        'Hamiltonian_SpinPolarisation': hsd.dump_string(spin_polarization),
        'Hamiltonian_ShellResolvedSpin': 'Yes',
    }
    params['Hamiltonian_SpinConstants_'] = ''
    for el, sc in spin_constants.items():
        params[f'Hamiltonian_SpinConstants_{el}'] = f"{{ {' '.join([str(x) for x in np.array(sc).flatten()])} }}"
    return params
