from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter

import numpy as np
from ase.atoms import Atoms
from ase.spectrum.band_structure import BandStructure
from ase.spectrum.doscollection import DOSCollection
from ase.spectrum.dosdata import RawDOSData
from py4vasp import Calculation

from dsko.common.atomic_data import valence_orbitals
from dsko.common.bandstructure import EMAX, EMIN, align_band_structure
from dsko.common.decoding_mask import DecodingMask

# CONSTANTS
DEFAULT_WEIGHT = 1.0


def _print_timing(enabled: bool, label: str, started_at: float):
    if enabled:
        print(f'[timing] {label}: {perf_counter() - started_at:.3f}s')


def parse_pdos_input(input: dict, N_val_el: int, structure: Atoms, verbose: bool = False) -> DOSCollection:
    '''
    ! NOTE:
    '''
    parse_timer = perf_counter()
    work_dir = Path(input['dir']) if 'dir' in input else Path.cwd()
    work_dir = Path(work_dir)
    assert work_dir.exists(), f'The directory with PDOS data {work_dir} does not exist!'

    all_dos_data = []

    has_h5_file = any(file.suffix == '.h5' for file in list(work_dir.glob('*')))

    # QE suffix for pdos files
    suffix = '.pdos_atm'

    # VASP DOS data
    if has_h5_file:
        vasp_parse_timer = perf_counter()
        # print('  Reading PDOS data from VASP')
        calc: Calculation = Calculation.from_path(str(work_dir))
        pdos_data = calc.dos.read()
        total_energies = np.array(pdos_data['energies'])
        total_weights = np.array(pdos_data['total'])

        # ! NOTE: VASP already shifts DOS to the Fermi level, however VASP do not change the Fermi level value
        EFermi_vasp = 0
        # mask = (total_energies > -50) & (total_energies < EFermi_vasp)
        mask = total_energies < EFermi_vasp
        N_el_dos = np.trapezoid(total_weights[mask], total_energies[mask])
        msg = 'The number of valence electrons from the DOS data is different from the input!'
        assert np.isclose(N_el_dos, N_val_el, atol=0.1), msg
        all_dos_data.append(RawDOSData(total_energies, total_weights, info={'element': 'total'}))

        # TODO: still need to be careful with valence orbitals here
        for el in set(structure.get_chemical_symbols()):
            for vo in valence_orbitals[el]:
                pdos_data = calc.dos.read(f'{el}({vo[-1]})')
                # TODO check keys here
                energies = np.array(pdos_data['energies'])
                weights = np.array(pdos_data[f'{el}_{vo[-1]}'])
                all_dos_data.append(RawDOSData(energies, weights, info={'element': el, 'orbital': vo[-1]}))
        _print_timing(verbose, f'parse_pdos_input (VASP) `{work_dir}`', vasp_parse_timer)

    # Quantum Espresso PDOS data
    elif 'prefix' in input and 'EFermi' in input:
        qe_parse_timer = perf_counter()
        # print('  Reading PDOS data from QE')
        input_qe: Path = work_dir / f"{input['prefix']}.pdos_tot"
        assert input_qe.exists(), f'{input_qe} does not exist!'
        EFermi_qe = input['EFermi']

        # Total DOS data extraction
        data = np.loadtxt(str(input_qe))
        # ! NOTE: we also rely here on the fact that
        # ! NOTE: array of energies are the same for all pDOS and DOS files
        energy_qe = data[:, 0]
        dos_qe_total = data[:, 1]

        print(np.trapezoid(dos_qe_total[energy_qe < EFermi_qe], energy_qe[energy_qe < EFermi_qe]))

        # shift the energy to the Fermi level
        energy_qe -= EFermi_qe
        all_dos_data.append(RawDOSData(energy_qe, dos_qe_total, info={'element': 'total'}))

        # PDOS data extraction
        N_el_pdos_sum = 0
        for el in valence_orbitals:
            vos = [vo[-1] for vo in valence_orbitals[el]]
            for vo in vos:
                res_pdos_files = list(work_dir.glob(f"*{input['prefix']}*{suffix}*({el})*({vo})*"))

                if not res_pdos_files:
                    print(f'PDOS data for {el} {vo} does not exist!')
                    all_dos_data.append(
                        RawDOSData(energy_qe, np.zeros_like(dos_qe_total), info={'element': el, 'orbital': vo[-1]})
                    )
                    continue

                # sum pdos from different wfc
                # ! NOTE: tricky step. should be check whether this is true
                pdos_qe = np.zeros_like(energy_qe)
                for pdos_file in res_pdos_files:
                    data = np.loadtxt(str(pdos_file))
                    pdos_qe += data[:, 1]
                N_el_el_orb = np.trapezoid(pdos_qe[energy_qe < 0], energy_qe[energy_qe < 0])
                print(f'Element {el} orbital {vo} has {N_el_el_orb} electrons')
                N_el_pdos_sum += N_el_el_orb

                all_dos_data.append(RawDOSData(energy_qe, pdos_qe, info={'element': el, 'orbital': vo[-1]}))

        msg = 'The number of valence electrons from the DOS data is different from the input!'
        assert np.isclose(N_el_pdos_sum, N_val_el, atol=0.1), msg
        _print_timing(verbose, f'parse_pdos_input (QE) `{work_dir}`', qe_parse_timer)

        # with open(pdos_data, 'r') as f:
        #     for line in f:
        #         if 'EFermi' in line:
        #             EFermi_qe = float(line.split('=')[1].strip().split()[0])
        #             break
        # energies_ref, dos_ref_total, idos = np.loadtxt(pdos_data, unpack=True)
        # N_el_dos = np.trapezoid(dos_ref_total[energies_ref < EFermi_qe], energies_ref[energies_ref < EFermi_qe])
        # msg = 'The number of valence electrons from the DOS data is different from the input!'
        # assert np.isclose(N_el_dos, N_val_el, atol=0.1), msg
        # energies_ref = energies_ref - EFermi_qe
        # all_dos_data.append(RawDOSData(energies=energies_ref, weights=dos_ref_total, info={'element': 'total'}))
    else:
        raise ValueError(f'The DOS data in\n  {work_dir}\nis not supported')
    _print_timing(verbose, f'parse_pdos_input total `{work_dir}`', parse_timer)

    return DOSCollection(all_dos_data)


@dataclass
class SystemInput:
    structure: Atoms
    N_val_electrons: int
    decoding_mask: DecodingMask
    band_structure: BandStructure | None = None
    # Additional weight for BS for the loss of this structure
    bs_weight: float = DEFAULT_WEIGHT
    dos_data: DOSCollection | None = None
    # Additional weight for DOS for the loss of this structure
    dos_weight: float = DEFAULT_WEIGHT
    name: str = ''
    relax_spins: bool = False
    initial_spins: list[int | float] = field(default_factory=list)
    plot_options: dict = field(default_factory=dict)

    def __post_init__(self):
        assert isinstance(self.structure, Atoms), 'The structure must be an ASE Atoms object!'
        assert len(self.structure) > 0, 'The structure is empty!'

        assert self.band_structure or self.dos_data, 'Either the band structure or DOS data must be provided!'

        assert self.N_val_electrons > 0, 'The number of valence electrons must be larger than 0!'

        # Plot options
        def_plot_options = {'emin': EMIN, 'emax': EMAX, 'fermi_label': None}
        if self.plot_options:
            assert isinstance(self.plot_options, dict), 'The plot options must be a dictionary!'
            def_plot_options.update(self.plot_options)
        self.plot_options = def_plot_options

        msg = 'The maximum energy must be larger than the minimum energy!'
        assert self.plot_options['emax'] > self.plot_options['emin'], msg

        # Weights checks
        assert self.bs_weight > 0, 'The weight for band structure must be larger than 0!'
        assert self.dos_weight > 0, 'The weight for band structure must be larger than 0!'

        # Band structure checks
        if self.band_structure is not None:
            assert len(self.band_structure.energies.shape), 'The band structure is empty!'
            st_bandpath = self.structure.cell.bandpath()
            bs_bandpath = self.band_structure.path
            msg = 'The special points in the structure and band structure must be the same!'
            assert set(st_bandpath.special_points.keys()) == set(bs_bandpath.special_points.keys()), msg

            for sp_name, kpt in st_bandpath.special_points.items():
                msg = f'The special point {sp_name} in the structure and band structure must be the same!'
                assert np.allclose(kpt, bs_bandpath.special_points[sp_name]), msg

            # Check if the special points are in the band structure
            for sp in self.decoding_mask.all_special_points:
                if sp not in self.band_structure.path.special_points:
                    raise ValueError(f'The k-point {sp} is not in the band structure!')

            self.band_structure = align_band_structure(self.band_structure, self.N_val_electrons, **self.plot_options)
            self.band_structure = self.band_structure.subtract_reference()

        # Spin-related checks
        if self.initial_spins:
            msg = 'The number of initial spins must be the same as the number of atoms in the structure!'
            assert len(self.initial_spins) == len(self.structure), msg
            msg = 'The initial spins must be integers or floats!'
            assert all([isinstance(s, int | float) for s in self.initial_spins]), msg

        if self.relax_spins or self.initial_spins:
            assert self.is_spin_polarized, 'The band structure must be spin polarized for spin-related calculations!'

    @property
    def cost_names(self) -> list[str]:
        '''
        Returns the number of outputs
        '''
        out_names = []
        if self.band_structure is not None:
            out_names.append(f'bs_{self.name}')
        if self.dos_data is not None:
            out_names.append(f'dos_{self.name}')
        return out_names

    @property
    def dm(self) -> DecodingMask:
        '''
        Returns the decoding mask
        '''
        return self.decoding_mask

    @property
    def is_spin_polarized(self) -> bool:
        '''
        Returns True if the band structure is spin polarized
        '''
        return self.band_structure.energies.shape[0] > 1

    @property
    def to_calc_spins(self) -> bool:
        '''
        Returns True if the spin-polarized calculation must be performed
        '''
        return self.relax_spins or bool(self.initial_spins)

    @classmethod
    def from_args(
        cls,
        structure: str | Path,
        N_val_electrons: int,
        band_structure: str | Path | None = None,
        bs_weight: float = DEFAULT_WEIGHT,
        decoding_mask: list | dict | None = None,
        dos_data: dict | None = None,
        dos_weight: float = DEFAULT_WEIGHT,
        name: str = '',
        relax_spins: bool = False,
        initial_spins: list[int | float] = [],
        plot_options: dict = {},
        verbose: bool = False,
    ) -> 'SystemInput':
        '''
        Returns a SystemInput object from the input arguments
        '''

        from ase.io import read
        from ase.io.jsonio import read_json

        parse_timer = perf_counter()

        # Initialize structure
        structure_read_timer = perf_counter()
        structure_path = Path(structure)
        assert structure_path.exists(), f'Seems that the input path {structure_path} structure is wrong!'
        atoms: Atoms = read(structure_path, index=-1)
        assert len(atoms) > 0, f'Seems that the input structure inside {structure_path} is wrong!'
        atoms.wrap()
        _print_timing(verbose, f'structure read `{name or structure_path.stem}`', structure_read_timer)

        # Initialize N_val_electrons
        assert isinstance(N_val_electrons, int), 'The number of valence electrons must be an integer!'
        assert N_val_electrons > 0, 'The number of valence electrons must be larger than 0!'

        # Initialize band_structure
        if band_structure is not None:
            bs_read_timer = perf_counter()
            band_structure_path = Path(band_structure)
            msg = (
                f'Seems that the input band structure path {band_structure_path} for system {structure_path} is wrong!'
            )
            assert band_structure_path.exists(), msg
            bs: BandStructure = read_json(band_structure_path)
            _print_timing(verbose, f'band structure read `{name or structure_path.stem}`', bs_read_timer)
        else:
            bs = None

        # Initialize decoding_mask
        dm: DecodingMask = DecodingMask(decoding_mask)

        if dos_data is not None:
            dos_parse_timer = perf_counter()
            dos_data: DOSCollection = parse_pdos_input(dos_data, N_val_electrons, atoms, verbose=verbose)
            _print_timing(verbose, f'DOS parse `{name or structure_path.stem}`', dos_parse_timer)

        validate_timer = perf_counter()
        system_input = cls(
            structure=atoms,
            N_val_electrons=N_val_electrons,
            band_structure=bs,
            decoding_mask=dm,
            dos_data=dos_data,
            bs_weight=bs_weight,
            dos_weight=dos_weight,
            name=name,
            relax_spins=relax_spins,
            initial_spins=initial_spins,
            plot_options=plot_options,
        )
        _print_timing(verbose, f'system input validate `{name or structure_path.stem}`', validate_timer)
        _print_timing(verbose, f'system input total `{name or structure_path.stem}`', parse_timer)
        return system_input
