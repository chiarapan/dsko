from pathlib import Path

EXAMPLES_DIR = Path(__file__).parent

# path, description
EXAMPLES = [
    (
        '01_Zn',
        'Simplest example with Zn, where we optimize only wf confinement, which has a form of power law function',
    ),
    (
        '02_Zn_O',
        'Simplest example with Zn and O species. There wf and density confinements are the objects of optimization.\
        Both of them have a form of Woods-Saxon functions.',
    ),
    (
        '03_several_systems',
        'Example with several input systems. The same as `example 02`, but with additional input structure.',
    ),
    (
        '04_spin_polarized_Zn',
        'Example with spin-polarized Zn. Structure is the same as in `example 01`,\
        but band structure is spin-polarized. Thus, few new parameters are added to the input file.',
    ),
    (
        '05_Zn_with_bounds',
        'Example with Zn, where we optimize only wf confinement and bounds to the parameters values are set.',
    ),
    (
        '06_Zn_with_reference',
        'Example with Zn, where we optimize parameters that are as close as possible to the reference values.\
        it does take into account only values that are set in the target values.',
    ),
    (
        '07_mio_Zn_extended',
        'Example with Zn, where we optimize wf and density confinements, but also taking the values for O from MIO set.',
    ),
    ('08_extended_basis_Si', 'Example with Si, where we set extended basis set - we take into account 3d orbital.'),
    ('09_bo_optimization', 'Example with Zn, the same as EX01 but using Bayesian optimization.'),
    ('10_bs_and_dos_Si', 'Example with Si, optimization both BS and total DOS during the calculation'),
]
