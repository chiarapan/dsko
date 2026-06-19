import json
from copy import deepcopy
from pathlib import Path
from time import perf_counter

import numpy as np
from ase.data import atomic_numbers, chemical_symbols, covalent_radii
from ase.spectrum.doscollection import DOSCollection
from ase.units import Bohr

from dsko.calculators.dftb import calc_band as calc_dftb_band
from dsko.calculators.dftb import get_dos
from dsko.common import ALL_DFTB_MODELS, boltzmann_factor
from dsko.common.bandstructure import align_band_structure, plot_diff_bands
from dsko.common.bounds import Bounds
from dsko.common.confinements import (
    Confinement,
    PowerConfinement,
    QuadraticConfinement,
    WoodsSaxonConfinement,
)
from dsko.common.dos_collection import compare_dos, integrate_up_to_fermi, plot_diff_dos
from dsko.common.io import IOEngine
from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.common.search_space import SearchSpace
from dsko.common.system_input import SystemInput
from dsko.common.targets import Targets, Weights
from dsko.optimizers import Optimizer
from dsko.skgenerators import get_sk_generator

FAIL_COST: float = 10000.0

### stub defaults
SIGMA_DEF = 3.0
A_DEF = 30.0
W_DEF = 400.0


###
def _print_timing(enabled: bool, label: str, started_at: float):
    if enabled:
        print(f'[timing] {label}: {perf_counter() - started_at:.3f}s')


class DftbParamsOptimizer:
    '''
    Class to optimize DFTB parameters for a set of structures and band structures.
    '''

    to_diff_params: bool = False

    def __init__(
        self,
        system_inputs: list[SystemInput],
        targets: dict,
        dftb: dict,
        bounds: dict = {},
        reference: dict = {},
        valences: dict[str, list[str]] = {},
        verbose: bool = False,
        **kwargs,
    ):
        '''
        Constructor

        Parameters:
        -----------
        system_inputs : List[SystemInput]
            List of SystemInput objects that contain structures, band structures and decoding masks.
        targets : Dict[str: Any]
            Dict of parameters to optimize
        bounds : dict
            Dict of bounds for each element, for each parameter.
        dftb : dict
            Dictionary of DFTB-related parameters.
        reference: dict
            Reference DFTB parameters

            {
                params: DftbAtomsParameters,
                weights: Dict[str, Dict[str, float]]
            }

            If set, the difference between the reference
            and optimized parameters will be calculated according to the `targets`.

            The weights are used to calculate the difference between the reference and optimized parameters.
            If the weights are not provided, they are set to 0.0 for all parameters.
            The weights are set for each target and for each element.
        valences : Dict[str, List[str]]
            Dictionary of valence orbitals for each element.
            Used to play with unconventional valence orbitals, like 3s in O.
        '''

        init_timer = perf_counter()
        self.verbose = verbose

        self.system_inputs: list[SystemInput] = system_inputs
        structures = [si.structure for si in system_inputs]

        assert len(system_inputs), 'No system inputs are provided!'

        # NOTE: Number of output keys that contain optimization results
        self.cost_names: list[str] = [f'cost_{name}' for si in system_inputs for name in si.cost_names]

        self.bolt_f = boltzmann_factor(structures, option='identical')

        # Check if all elements are known
        all_elements = list({symbol for struct in structures for symbol in struct.get_chemical_symbols()})
        for el in all_elements:
            assert el in chemical_symbols, f'Chemical element {el} is not known'
        self.all_elements = all_elements

        # Modified valence orbitals for elements (if any)
        for el, val in valences.items():
            assert el in all_elements, f'Chemical element {el} is not in any of the structures'
            assert isinstance(val, list), f'Valence orbitals for {el} must be a list'

        dftb_model = 'dftb2' if 'model' not in dftb else dftb.pop('model').lower()
        assert dftb_model in ALL_DFTB_MODELS, f'Unknown DFTB model {dftb_model}!'
        self.dftb_model = dftb_model

        # SK generator
        skgenerator_init_timer = perf_counter()
        assert 'skgenerator' in dftb, 'The `skgenerator` key is not found in the `dftb` dictionary!'
        skgen_params = dftb.pop('skgenerator')
        skgen_type = skgen_params.pop('type').lower()
        self.skgenerator = get_sk_generator(skgen_type)(**skgen_params, verbose=verbose)
        _print_timing(verbose, 'DftbParamsOptimizer init - skgenerator setup', skgenerator_init_timer)

        self.dftb_calc_params = dftb

        # Default parameters
        REFERENCE_PARAMS: DftbAtomsParameters = self._default_params_atom_based(valences)

        # calculate Hubbard U values, eigenvalues and spin constants
        # only for elements which are in the targets
        elements_from_ref: list[str] = []

        if reference:
            # !NOTE | By default, the reference parameters should be the same type as the optimized ones
            # !NOTE | If weights are not provided, they are set to 0.0 for all parameters
            # !NOTE | Specify weights for each target which will be optimized ** CAREFULLY **
            # !NOTE | and they should be non-negative

            ref_params: DftbAtomsParameters = reference['params']

            # !NOTE: check whether valences for the same element are the same in the reference and input
            for el, vos in ref_params.valences.items():
                msg = f'Valences for {el} are different in the reference and input!'
                assert sorted(vos) == sorted(REFERENCE_PARAMS[el].valences), msg

            for el, p in ref_params:
                msg = f'Parameters for {el} cannot be used as reference!\n\nPlease, check carefully whether all parameters are set.'
                assert p.can_be_reference, msg

            REFERENCE_PARAMS.update(ref_params)
            elements_from_ref = ref_params.all_elements

            weights_input = reference.get('weights')
            msg = 'The weights must be non negative!'
            ref_weights: Weights = Weights.default_weights(all_elements)
            if isinstance(weights_input, dict):
                ref_weights.update(weights_input)

            self.ref_weights: Weights = ref_weights
            self.to_diff_params = True

            # Also in the cost function there will be a difference between the reference and optimized parameters
            self.cost_names.append('cost_ref')

        valences = REFERENCE_PARAMS.valences

        ## draft: loop again through targets after creation
        # Targets to optimize
        targets_init_timer = perf_counter()
        self.targets: Targets = Targets(targets=targets, valences=valences)
        _print_timing(verbose, 'DftbParamsOptimizer init - targets parse', targets_init_timer)

        # Update reference parameters for the elements, which are in `targets` and not in `reference`
        # This is done to align the parameters for the elements in `targets` and `reference`
        element_to_default: list[str] = list(set(self.targets.elements) - set(elements_from_ref))
        default_params_timer = perf_counter()
        REFERENCE_PARAMS = self._update_default_params(REFERENCE_PARAMS, element_to_default)
        _print_timing(verbose, 'DftbParamsOptimizer init - default params alignment', default_params_timer)

        # ! NOTE: Here we set defaults for the `REFERENCE` with respect to the `TARGETS`
        # ! NOTE: Sometimes, the types of confinements are different in the `TARGETS` and `REFERENCE`
        # ! NOTE: Thus, we need to align them
        msg = 'Confinement types for {} in targets and reference are not the same for {}!'
        for el in self.targets.elements:
            if self.targets.wf_conf(el) is not None:
                for vo, conf in self.targets.wf_conf(el).items():
                    assert REFERENCE_PARAMS[el].wf_confinement[vo].name == conf.name, msg.format(el, 'wf_conf')
            if self.targets.dens_conf(el) is not None:
                conf = self.targets.dens_conf(el)
                assert REFERENCE_PARAMS[el].density_confinement.name == conf.name, msg.format(el, 'dens_conf')

        # Last piece of the default parameters – Hubbard U values, eigenvalues and spin constants
        # for all elements which are in targets, but not in the reference parameters
        sk_prepare_timer = perf_counter()
        self.skgenerator.prepare(REFERENCE_PARAMS, elements=self.targets.elements)
        _print_timing(verbose, 'DftbParamsOptimizer init - skgenerator.prepare', sk_prepare_timer)

        self.REFERENCE_PARAMS: DftbAtomsParameters = REFERENCE_PARAMS

        # Bounds for each parameter
        bounds_init_timer = perf_counter()
        self.bounds = Bounds(targets=self.targets, reference=self.REFERENCE_PARAMS, **bounds)
        _print_timing(verbose, 'DftbParamsOptimizer init - bounds setup', bounds_init_timer)
        _print_timing(verbose, 'DftbParamsOptimizer init - total', init_timer)

    @property
    def valences(self) -> dict[str, list[str]]:
        return self.REFERENCE_PARAMS.valences

    def _update_default_params(self, params: DftbAtomsParameters, elements: list[str]) -> DftbAtomsParameters:
        '''
        Update default parameters for the elements in the list and with respect to the targets.
        '''
        if not elements:
            return params
        pdict = params.to_dict()
        for el in elements:
            # Wavefunction confinement
            if self.targets.wf_conf(el) is not None:
                ref_R = covalent_radii[atomic_numbers[el]] / Bohr
                for vo, conf_type in self.targets.wf_conf(el).items():
                    if conf_type.name == 'WoodsSaxonConfinement':
                        pdict[el]['wf_confinement'][vo] = {
                            'name': 'ws',
                            'r0': ref_R,
                            'a': A_DEF,
                            'W': W_DEF,
                        }
                    elif conf_type.name == 'PowerConfinement':
                        pdict[el]['wf_confinement'][vo] = {
                            'name': 'power',
                            'r0': ref_R,
                            's': SIGMA_DEF,
                        }
                    elif conf_type.name == 'QuadraticConfinement':
                        pdict[el]['wf_confinement'][vo] = {
                            'name': 'quadratic',
                            'r0': ref_R,
                        }
                    else:
                        raise ValueError(f'Wrong confinement type {conf_type.name}!')

            # Density confinement
            if self.targets.dens_conf(el) is not None:
                ref_R = 5 * covalent_radii[atomic_numbers[el]] / Bohr
                if self.targets.dens_conf(el).name == 'WoodsSaxonConfinement':
                    pdict[el]['density_confinement'] = {
                        'name': 'ws',
                        'r0': ref_R,
                        'a': A_DEF,
                        'W': W_DEF,
                    }
                elif self.targets.dens_conf(el).name == 'PowerConfinement':
                    pdict[el]['density_confinement'] = {
                        'name': 'power',
                        'r0': ref_R,
                        's': SIGMA_DEF,
                    }
                elif self.targets.dens_conf(el).name == 'QuadraticConfinement':
                    pdict[el]['density_confinement'] = {
                        'name': 'quadratic',
                        'r0': ref_R,
                    }
                else:
                    raise ValueError(f'Wrong confinement type {self.targets.dens_conf(el).name}!')
        return DftbAtomsParameters.from_dict(pdict)

    def _default_params_atom_based(self, valences: dict[str, list[str]]) -> DftbAtomsParameters:
        '''
        Set existing-parametrization-agnostic default DFTB parameters for each element.
        It takes valence orbitals from the input file, if any.
        Otherwise, it uses the default valence orbitals.
        '''

        return DftbAtomsParameters(
            [
                AtomParameters.from_args(
                    element=el,
                    valences=valences.get(el),
                )
                for el in self.all_elements
            ]
        )

    def set_optimizer(self, optimizer: Optimizer) -> None:
        self.optimizer: Optimizer = optimizer

    def set_ioEngine(self, ioEngine: IOEngine) -> None:
        self.ioEngine: IOEngine = ioEngine

    def get_dftb_atoms_params(self, params: dict[str, float]) -> DftbAtomsParameters:
        '''
        Parameters:
        -----------
        params (Dict[str, float]):
            Dictionary of parameters.

        Returns:
        --------
        DftbAtomsParameters
            DftbAtomsParameters objects.
        '''

        # This copy will be updated by generated params
        dftb_params: DftbAtomsParameters = deepcopy(self.REFERENCE_PARAMS)

        def _get_confinement(pattern: str) -> Confinement:
            input_params = {p.split(pattern)[0]: value for p, value in params.items() if pattern in p}
            if all([p in input_params for p in WoodsSaxonConfinement.params_names]):
                return WoodsSaxonConfinement(**input_params)
            elif all([p in input_params for p in PowerConfinement.params_names]):
                return PowerConfinement(**input_params)
            elif all([p in input_params for p in QuadraticConfinement.params_names]):
                return QuadraticConfinement(**input_params)
            else:
                raise ValueError(f'Wrong pattern {pattern}!')

        for el, p in dftb_params:
            if el not in self.targets.elements:
                continue

            val_orbs: dict = p.valences
            if self.targets.dens_conf(el):
                pattern = f'_dens_{el}'
                p.density_confinement = _get_confinement(pattern)

            if self.targets.wf_conf(el) is not None:
                if self.targets.shell_resolved(el):
                    for vo in self.targets.wf_conf(el):
                        pattern = f'_wf_{el}_{vo}'
                        p.wf_confinement[vo] = _get_confinement(pattern)
                else:
                    p.wf_confinement = {vo: _get_confinement(f'_wf_{el}') for vo in val_orbs}

            if self.targets.hubbardus(el) is not None:
                p.hubbardus.update({orb: params[f'U_{orb}_{el}'] for orb in self.targets.hubbardus(el)})

            if self.targets.eigenvalues(el) is not None:
                p.eigenvalues.update({orb: params[f'E_{orb}_{el}'] for orb in self.targets.eigenvalues(el)})

        return dftb_params

    def loss(self, params: DftbAtomsParameters, calc_dir: Path = Path.cwd()) -> list[float]:
        '''
        Call the loss function.

        Parameters:
        -----------
        params: DftbAtomsParameters
            Dictionary of DFTB parameters for each chemical element.
        calc_dir: Path
            Path to the directory where the calculations will be performed.

        Returns:
        --------
        float
            The sum of differences between band structures
        '''
        all_elements = self.all_elements
        opt_elements = self.targets.elements

        calc_skf_fold = self.skgenerator.prepare_skf_dir(
            all_elements=all_elements, opt_elements=opt_elements, calc_dir=calc_dir
        )

        with open(calc_dir / 'params.json', 'w') as f:
            json.dump(params.to_dict(), f, indent=4)

        # --------------------------------------------------------------------------- #
        # 1. Generate skf

        try:
            self.skgenerator.generate_skf(
                all_elements=all_elements, opt_elements=opt_elements, params=params, outdir=calc_skf_fold
            )
        except Exception as e:
            print(f'Failed to generate skf in dir {calc_dir.name}: {str(e)}')
            return [FAIL_COST] * len(self.cost_names)

        self.skgenerator.check_skf_files(all_elements, calc_skf_fold)
        # print('Generating skf is done')

        # 2. DFTB band calculations
        # print('Calculating band structure...')

        calc_dftb_dir = calc_dir / 'dftb_calculations'
        calc_dftb_dir.mkdir(parents=True, exist_ok=True)

        delta_m = []
        bolt_left = []
        for bf, si in zip(self.bolt_f, self.system_inputs, strict=True):
            if bf < 0.1:
                delta_m.append(0.0)
                bolt_left.append(bf)
                continue

            system_calc_dftb_dir = calc_dftb_dir / si.name
            system_calc_dftb_dir.mkdir(parents=True, exist_ok=True)

            try:
                ref_bs = si.band_structure
                npoints = len(ref_bs.path.kpts) if ref_bs is not None else 200

                dftb_bs = calc_dftb_band(
                    system_input=si,
                    dftb_model=self.dftb_model,
                    calc_dir=system_calc_dftb_dir,
                    skf_dir=calc_skf_fold,
                    dftb_atoms_params=params,
                    npoints=npoints,
                    **self.dftb_calc_params,
                )

                dos_collection_dftb: DOSCollection = get_dos(
                    params, system_calc_dftb_dir, elements=set(si.structure.get_chemical_symbols())
                )
            except Exception as err:
                print(f'Error in grid_search_band for band structure calculation!\nDir {calc_dir.name}', err)
                return [FAIL_COST] * len(self.cost_names)

            EFermi_dftb = dftb_bs.reference

            if si.band_structure is not None:
                dftb_N_val_e: int = sum([params[el].N_val_electrons for el in si.structure.get_chemical_symbols()])
                dftb_bs = align_band_structure(dftb_bs, dftb_N_val_e, **si.plot_options)
                dftb_bs = dftb_bs.subtract_reference()

                plot_diff_bands(ref_bs, dftb_bs, filename_template=calc_dir / f'comp_{si.name}', **si.plot_options)
                d: float = si.dm.diff(bs1=ref_bs, bs2=dftb_bs, N_val_e1=si.N_val_electrons, N_val_e2=dftb_N_val_e)
                d *= si.bs_weight
                delta_m.append(np.sum(d))

            if si.dos_data is not None:
                # DFTB DOS data
                d: float = 0.0

                tags = [{'element': 'total'}]
                tags += [{'element': el, 'orbital': vo[-1]} for el, p in params for vo in p.valences]
                for tag in tags:
                    total_dos_data_dftb = dos_collection_dftb.select(**tag)[0]
                    dftb_dos_energies = total_dos_data_dftb.get_energies()
                    dftb_dos_weights = total_dos_data_dftb.get_weights()

                    dftb_dos_energies -= EFermi_dftb

                    # Reference DOS data
                    total_dos_data_ref = si.dos_data.select(**tag)[0]
                    ref_dos_energies = total_dos_data_ref.get_energies()
                    ref_dos_weights = total_dos_data_ref.get_weights()

                    # aligned_dftb_energy, aligned_dftb_dos, _ = align_dos(
                    #     ref_dos_energies, ref_dos_weights, dftb_dos_energies, dftb_dos_weights
                    # )

                    aligned_dftb_energy, aligned_dftb_dos = dftb_dos_energies, dftb_dos_weights

                    # Find the Fermi level index for VASP (assuming it's at 0 eV in the original data)
                    ref_fermi_index = np.argmin(np.abs(ref_dos_energies))
                    ref_fermi = ref_dos_energies[ref_fermi_index]

                    # Integrate DOS up to Fermi level
                    ref_integrated = integrate_up_to_fermi(ref_dos_energies, ref_dos_weights, ref_fermi)
                    dftb_integrated = integrate_up_to_fermi(aligned_dftb_energy, aligned_dftb_dos, 0.0)

                    scaling_factor = np.abs(ref_integrated / dftb_integrated)
                    aligned_dftb_dos *= scaling_factor

                    dftb_integrated = integrate_up_to_fermi(aligned_dftb_energy, aligned_dftb_dos, 0.0)

                    # print(f'REF integrated: {ref_integrated}')
                    # print(f'DFTB integrated: {dftb_integrated}')

                    # Normalize DOS for Wasserstein distance calculation
                    ref_dos_norm = ref_dos_weights
                    aligned_dftb_dos_norm = aligned_dftb_dos
                    # ref_dos_norm = ref_dos_weights / np.sum(ref_dos_weights)
                    # aligned_dftb_dos_norm = aligned_dftb_dos / np.sum(aligned_dftb_dos)

                    # Ensure non-negative values in normalized DOS
                    ref_dos_norm = np.maximum(ref_dos_norm, 0)
                    aligned_dftb_dos_norm = np.maximum(aligned_dftb_dos_norm, 0)
                    pd: float = compare_dos(ref_dos_energies, ref_dos_norm, aligned_dftb_energy, aligned_dftb_dos_norm)

                    # Plotting
                    plot_diff_dos(
                        ref_dos_energies,
                        ref_dos_norm,
                        aligned_dftb_energy,
                        aligned_dftb_dos_norm,
                        # dftb_dos_energies,
                        # dftb_dos_weights,
                        calc_dir / f'pdos_{si.name}_{"_".join(tag.values())}',
                        ref_fermi=0.0,
                        **si.plot_options,
                    )

                    # d: float = compare_dos(ref_dos_energies, ref_dos_weights, dftb_dos_energies, dftb_dos_weights)
                    d += pd
                d *= si.dos_weight
                delta_m.append(np.sum(d))

            # Boltzman factor after all of these for each structure
            bolt_left.append(bf)

        # print('Calculating band structure is done')
        # print('----------------------------------')

        # 3. Calculate the total difference
        # Difference between band structures
        total_diff: list[float] = (delta_m / np.sum(bolt_left)).tolist()

        # Difference between the reference DFTB params
        if self.to_diff_params:
            total_diff.append(self.targets.diff_params(params, self.REFERENCE_PARAMS, self.ref_weights))

        # Returns cost which is the difference between band structures
        return total_diff

    @property
    def search_space(self) -> SearchSpace:
        '''
        Create a search space for the optimization.
        '''

        search_space = SearchSpace(names=[], min_bounds=[], max_bounds=[], defaults=[])

        for el in self.targets.elements:
            ### SEARCH SPACE ###
            # Wavefunction confinement
            if self.targets.wf_conf(el) is not None:
                if self.targets.shell_resolved(el):
                    for vo in self.targets.wf_conf(el):
                        el_wf_bounds: dict[str, tuple[float, float]] = self.bounds.wf(el, vo)

                        for p_name, (min_val, max_val) in el_wf_bounds.items():
                            search_space.append(
                                name=f'{p_name}_wf_{el}_{vo}',
                                default=0.5 * (min_val + max_val),
                                min=min_val,
                                max=max_val,
                            )
                else:
                    el_wf_bounds: dict[str, tuple[float, float]] = self.bounds.wf(el)
                    for p_name, (min_val, max_val) in el_wf_bounds.items():
                        search_space.append(
                            name=f'{p_name}_wf_{el}', default=0.5 * (min_val + max_val), min=min_val, max=max_val
                        )

            # Density confinement
            if self.targets.dens_conf(el) is not None:
                el_dens_bounds: dict[str, tuple[float, float]] = self.bounds.dens(el)
                for p_name, (min_val, max_val) in el_dens_bounds.items():
                    search_space.append(
                        name=f'{p_name}_dens_{el}', default=0.5 * (min_val + max_val), min=min_val, max=max_val
                    )

            # U-values
            if self.targets.hubbardus(el) is not None:
                for vo in self.targets.hubbardus(el):
                    low, high = self.bounds.hubbardus(el, vo)
                    U_o = 0.5 * (low + high)
                    search_space.append(name=f'U_{vo}_{el}', default=U_o, min=low, max=high)

            # Eigenvalues
            if self.targets.eigenvalues(el) is not None:
                for vo in self.targets.eigenvalues(el):
                    low, high = self.bounds.eigenvalues(el, vo)
                    E_vo = 0.5 * (low + high)
                    search_space.append(name=f'E_{vo}_{el}', default=E_vo, min=low, max=high)

        return search_space

    def run(self, workdir: Path, **optparams) -> None:
        search_space = self.search_space
        print(search_space)
        self.optimizer.set_search_space(search_space)
        self.optimizer.get_dftb_atoms_params = self.get_dftb_atoms_params
        loss = self.optimizer.wrap_loss(self.loss, workdir=workdir)
        results = self.optimizer.optimize(loss, **optparams)

        # ? move `pre_calculation_dir` to the workdir
        return results

    def plot_results(self, workdir: Path) -> None:
        self.optimizer.plot_results(workdir=workdir)
