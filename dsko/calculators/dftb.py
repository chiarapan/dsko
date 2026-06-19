import shutil
from pathlib import Path

import hsd
import numpy as np
from ase import Atoms
from ase.calculators.calculator import kptdensity2monkhorstpack
from ase.calculators.dftb import Dftb
from ase.spectrum.band_structure import BandStructure
from ase.spectrum.doscollection import DOSCollection
from ase.spectrum.dosdata import RawDOSData

from dsko.calculators import GENERAL_PARAMS, get_additional_params, get_spin_params
from dsko.common import ALL_DFTB_MODELS
from dsko.common.params import DftbAtomsParameters
from dsko.common.system_input import SystemInput
from dsko.common.utils import round_to_unit_cell

# CONSTANTS
## Number of k-points in the band structure
NPOINTS = 200
DEGAUSS = 0.3


DFTB_OUTFILES_TO_COPY = ['dftb_in.hsd', 'band.out', 'geo_end.gen', 'charges.bin']


def _check_version():
    import shlex

    from ase.calculators.genericfileio import read_stdout

    tmp_calc = Dftb(atoms=Atoms('H'), directory=Path.cwd())
    split_command = shlex.split(tmp_calc.command)

    def parse_version(stdout):
        import re

        match_release_version = re.search(r'DFTB\+ release (\d+\.\d+)', stdout)
        match_dev_version = re.search(r'DFTB\+\s+development\s+version.*base:\s*(\d+\.\d+)', stdout)
        assert match_release_version is not None or match_dev_version is not None, 'Cannot parse DFTB+ version'
        return match_release_version.group(1) if match_release_version else match_dev_version.group(1)

    stdout = read_stdout(split_command)
    return parse_version(stdout)


def _check_bandpath(path):
    '''
    Check if the path is correct

    '''

    special_pts = path.special_points
    sp_pts_names = [key for key in special_pts if len(key) == 1]
    kpts = round_to_unit_cell(path.kpts)

    found_kpts = []
    for sp_pt_name, sp_pt_coord in special_pts.items():
        # Skipping the special points with the same name
        if len(sp_pt_name) > 1:
            continue
        for kpt in kpts:
            if np.allclose(round_to_unit_cell(sp_pt_coord), kpt, atol=1e-3):
                found_kpts.append(sp_pt_name)
                break
    return len(found_kpts) == len(sp_pts_names)


def calc_band(
    system_input: SystemInput,
    dftb_atoms_params: DftbAtomsParameters,
    npoints: int = NPOINTS,
    dftb_model: str = 'dftb2',
    calc_dir: Path = Path.cwd(),
    skf_dir: Path | None = None,
    out_dir: Path | None = None,
    name: str | None = None,
    ShellResolvedSCC: bool = True,
    SCCTolerance: float = 1e-6,
    fermi_temperature: float = 1e-4,
    **kwargs,
):
    '''
    Band calculation for a given structure

    Parameters
    ----------
    system_input : SystemInput
        Object that contains the structure, band structure, number of valence electrons, etc.
    atoms_params : DftbAtomsParameters
        Structure with parameters for each element
    npoints : int
        Number of points in the band path
    dftb_model : str
        DFTB model
    calc_dir : Path
        Path to the calculation folder
    skf_dir : Path
        Path to the folder with .skf files
    out_dir : Path
        Path to the output folder
    name : Optional[str]
        Name of the structure
    '''

    assert npoints > 0, 'Number of points should be positive'
    assert SCCTolerance > 0, 'SCC tolerance should be positive'
    assert fermi_temperature > 0, 'Fermi temperature should be positive'
    assert ShellResolvedSCC in [True, False], 'ShellResolvedSCC should be True or False'

    structure = system_input.structure.copy()
    bandpath = structure.cell.bandpath(npoints=npoints)
    assert _check_bandpath(bandpath), 'Please, check carefully the path for the band structure'

    assert dftb_model in ALL_DFTB_MODELS, f'Unknown DFTB model {dftb_model}. Check it carefully.'

    if skf_dir is None:
        skf_dir = calc_dir
    if out_dir is None:
        out_dir = calc_dir
    if name is None:
        name = system_input.name

    calc_dir.mkdir(parents=True, exist_ok=True)

    skf_dir = Path(skf_dir)
    skf_dir = skf_dir.readlink() if skf_dir.is_symlink() else skf_dir.resolve()
    assert skf_dir.is_dir(), 'Please, check carefully path to the directory with .skf files'

    outdir = Path(out_dir)
    outdir.mkdir(parents=True, exist_ok=True)

    params = GENERAL_PARAMS(
        fermi_temperature=fermi_temperature, ShellResolvedScc=ShellResolvedSCC, SCCTolerance=SCCTolerance
    )

    # SKF parameters
    params.update(
        {
            'slako_dir': str(skf_dir) + '/',
            'Hamiltonian_SlaterKosterFiles_Prefix': str(skf_dir) + '/',
            'Hamiltonian_SlaterKosterFiles_Separator': '"-"',
            # 'run_manyDftb_steps': False,
            'Hamiltonian_SlaterKosterFiles_Suffix': '".skf"',
        }
    )

    # Angular momentum parameters
    am_params = {'Hamiltonian_MaxAngularMomentum_': ''}
    for el, p in dftb_atoms_params:
        am_params[f'Hamiltonian_MaxAngularMomentum_{el}'] = p.max_am
    params.update(am_params)

    # DOS and PDOS parameters only for the elements in the structure
    regions = []
    for el in set(structure.get_chemical_symbols()):
        regions.append({'Atoms': el, 'Label': f'dos_{el}', 'ShellResolved': 'Yes'})
    pdos_params = {'Analysis_ProjectStates': f"{{\n{hsd.dump_string({'Region': regions})}}}"}
    params.update(pdos_params)

    # Hubbard parameters for DFTB3 model
    if dftb_model == 'dftb3':
        dftb3_params = {
            'Hamiltonian_ThirdOrderFull': 'Yes',
            'Hamiltonian_HubbardDerivs_': '',
        }
        dftb3_params.update({f'Hamiltonian_HubbardDerivs_{el}': p.hubbard_derivs for el, p in dftb_atoms_params})
        params.update(dftb3_params)

    # Spin parameters
    if system_input.to_calc_spins:
        params.update(
            get_spin_params(
                spin_constants=dftb_atoms_params.spin_constants,
                relax_spins=system_input.relax_spins,
                initial_spins=system_input.initial_spins,
            )
        )

    # 1. SCF
    params.update(get_additional_params(type='scf'))
    params.update(
        {
            'label': f'scf_{name}',
            'kpts': kptdensity2monkhorstpack(structure),
        }
    )

    scf_calc = Dftb(atoms=structure, directory=calc_dir, **params)
    scf_calc.calculate(structure)
    fermi_energy = scf_calc.get_fermi_level()
    for filename in DFTB_OUTFILES_TO_COPY:
        orig_file = calc_dir / filename
        res_file = calc_dir / f'{Path(filename).stem}_scf{orig_file.suffix}'
        shutil.copy(orig_file, res_file)

    # 2. Band structure
    bandpath = structure.cell.bandpath(npoints=npoints)
    assert _check_bandpath(bandpath), 'Please, check carefully the path for the band structure'

    # delete project states keys, because they should be made only after SCF calc
    if 'Analysis_ProjectStates' in params:
        del params['Analysis_ProjectStates']

    params.update(get_additional_params(type='band'))
    # Stupid ASE does not recognize k-points for band structures, when there is no 'path' key in the dict
    params.update({'kpts': {**bandpath.todict(), 'path': ''}, 'label': f'band_{name}'})

    msg = 'Please, check carefully the parameters for the band structure'
    assert params['Hamiltonian_ReadInitialCharges'] == 'Yes', msg

    band_calc = Dftb(atoms=structure, directory=calc_dir, **params)
    band_calc.calculate(structure)
    for filename in DFTB_OUTFILES_TO_COPY:
        orig_file = calc_dir / filename
        res_file = calc_dir / f'{Path(filename).stem}_band{orig_file.suffix}'
        shutil.copy(orig_file, res_file)

    bs: BandStructure = band_calc.band_structure()
    bs._reference = fermi_energy
    bs.write(calc_dir / 'bs.json')

    # bs_to_plot = bs.subtract_reference()
    # bs_to_plot.plot(filename=calc_dir/f'bs.png', show=False)

    return bs


def get_dos(dftb_atoms_params: DftbAtomsParameters, calc_dir: Path, elements: list[str] = []):
    '''
    Here we read all pDOS for each element from the calculation folder
    '''

    from dptools.scripts.dp_dos import main as dp_dos

    # If elements are not specified, we take all elements from the DftbAtomsParameters
    # But be careful, because it we can have elements in the DftbAtomsParameters that are not in the structure
    # And this will lead to an error
    if not elements:
        elements = dftb_atoms_params.all_elements

    for el in elements:
        msg = f'Element {el} is not in the list of DftbAtomsParameters'
        assert el in dftb_atoms_params.all_elements, msg

    dos_data = []
    # Angular momentum map
    am_map = {'s': 1, 'p': 2, 'd': 3, 'f': 4}
    for el in elements:
        p = dftb_atoms_params[el]
        id_amp = 0
        for vo, _id in am_map.items():
            if vo == p.max_am:
                id_amp = _id
                break

        assert id_amp > 0, f'Unknown angular momentum {p.max_am} for element {el}'
        for vo, _id in am_map.items():
            if _id > id_amp:
                break
            dos_file = calc_dir / f'dos_{el}.{_id}.out'
            assert dos_file.is_file(), f'File {dos_file} does not exist'

            pdos_dat_file = calc_dir / f'pdos_{el}.{vo}.dat'
            cmdlineargs = ['-b', str(DEGAUSS), '-w', f'{str(dos_file)}', f'{str(pdos_dat_file)}']
            dp_dos(cmdlineargs=cmdlineargs)

            data = np.loadtxt(pdos_dat_file, unpack=True)
            if data.shape[0] == 2:
                energies, total_weights = data
            else:
                energies, total_weights, spin1, spin2 = data
            dos_data.append(RawDOSData(energies=energies, weights=total_weights, info={'element': el, 'orbital': vo}))

    # Total DOS
    dos_file = calc_dir / 'band_scf.out'
    pdos_dat_file = calc_dir / 'dos_total.dat'
    cmdlineargs = ['-b', str(DEGAUSS), f'{str(dos_file)}', f'{str(pdos_dat_file)}']
    dp_dos(cmdlineargs)
    data = np.loadtxt(pdos_dat_file, unpack=True)
    if data.shape[0] == 2:
        energies, total_weights = data
        # for both spins
        total_weights *= 2
    else:
        energies, total_weights, spin1, spin2 = data
    dos_data.append(RawDOSData(energies=energies, weights=total_weights, info={'element': 'total'}))

    return DOSCollection(dos_data)
