import logging
import shutil
from copy import deepcopy
from pathlib import Path
from time import perf_counter

import hsd
import numpy as np
from ase.data import atomic_numbers, chemical_symbols
from sktools.common import SUPERPOSITION_TYPES
from sktools.scripts.skgen import main as skgen
from sktools.skgen import common as ssc
from sktools.skgen.atom import SkgenAtomResult
from sktools.xcfunctionals import XCFUNCTIONALS

from dsko.common.atomic_data import atomic_data
from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.skgenerators import SkGenerator

DEFAULT_HSD_FILE = Path(__file__).parent / 'skdef.hsd.template'

# Default parameters for skgen
DEFAULT_SKGEN_PARAMS = ['-o', 'slateratom', '-t', 'sktwocnt', '-l', 'error']

# Default (dummy) element to copy params from
DEF_EL = 'X'


def _print_timing(enabled: bool, label: str, started_at: float):
    if enabled:
        print(f'[timing] {label}: {perf_counter() - started_at:.3f}s')


def get_exponents(Z: int, N: int, a0: float = 0.5, extra: bool = False):
    '''
    Calculates Slater exponents according to geometric series.

    a0, a0*r, a0*r**2, a0*r**3, a0*r**4, ...

    Parameters:
    ----------
        Z (int): atomic number
        N (int): number of exponents
        a0 (float): smallest exponent, usually 0.5 or similar
        extra (bool): add one more exponent beyond Z,
            proved to useful for larger atoms like Au
    '''

    rr = (a0 / float(Z)) ** (1.0 / float(N - 1))

    if extra:
        N += 1

    exponents = np.empty(N, dtype=float)

    for iexp in range(N):
        power = iexp - 1 if extra else iexp
        exponents[N - iexp - 1] = Z * rr ** float(power)

    return np.around(exponents, decimals=3).tolist()


class SkProgs(SkGenerator):
    '''
    Class for generating skf files using skgen and collectspinw programs
    '''

    def __init__(
        self,
        xc: str,
        superposition: str,
        MaxSCFIterations: int = 500,
        SCFTolerance: float = 1e-4,
        verbose: bool = False,
        **kwargs,
    ):
        '''
        Constructor for SkProgs class

        Parameters:
        -----------
            xc: str
                Exchange-correlation functional
            superposition: str
                Superposition type
            MaxSCFIterations: int
                Maximum number of SCF iterations
            SCFTolerance: float
                SCF tolerance
            verbose: bool
                Whether to save `_build` folder with all intermediate files
        '''
        super().__init__(verbose=verbose)

        assert xc.lower() in XCFUNCTIONALS, f'XC functional {xc} is not supported'
        self.xc = xc

        superposition = superposition.lower()
        assert superposition in SUPERPOSITION_TYPES, f'Superposition type {superposition} is not supported'
        self.superposition = superposition

        self.MaxSCFIterations = MaxSCFIterations
        self.SCFTolerance = SCFTolerance

        msg = f'Default hsd file {DEFAULT_HSD_FILE} does not exist. \
                Please, check carefully whether the file is present in the correct location.'
        assert DEFAULT_HSD_FILE.exists(), msg

        if self.verbose:
            msg = 'All intermediate files will be saved in the `_build` folder for each calculation.'
        else:
            msg = 'All intermediate files will be removed after the calculation. However, you can still get them by running with `verbose=True`.'
        logging.info(msg)

    def __del__(self):
        super().__del__()

    def prepare(self, dftb_atoms_params: DftbAtomsParameters, elements: list[str]):
        '''
        Calculate Hubbard U values, eigenvalues and spin constants for specified elements
        For the rest elements in dfb_atoms_params, we generate skf files that will be copied over
        '''
        prepare_timer = perf_counter()

        # This can happen when `dftb_atoms_params` already have all the necessary parameters data
        # Which means that we don't need to calculate them again
        if not elements:
            _print_timing(self.verbose, 'SkProgs.prepare total', prepare_timer)
            return

        all_elements = dftb_atoms_params.all_elements

        for el in elements:
            assert el in chemical_symbols, f'Element {el} does not exist in the periodic table'
            assert el in all_elements, f'Element {el} is not in the list of parameters'

        hsd_setup_timer = perf_counter()
        res_hsd = hsd.load(str(DEFAULT_HSD_FILE))

        self._update_globals(res_hsd['Globals'])
        for el, p in dftb_atoms_params:
            self._update_atom_parameters(p, res_hsd)
            self._update_onecenter_params(p, res_hsd)

        self._update_twocenter_params(dftb_atoms_params, res_hsd)

        self._cleanup_params(res_hsd, elements)

        config_file = self.pre_calculation_dir / 'skdef.hsd'
        hsd.dump(res_hsd, str(config_file))

        build_dir = str(self.pre_calculation_dir / '_build')
        _print_timing(self.verbose, 'SkProgs.prepare HSD build setup', hsd_setup_timer)

        skgen_atom_timer = perf_counter()
        skgen(
            [
                *DEFAULT_SKGEN_PARAMS,
                '-b',
                build_dir,
                '-c',
                str(config_file),
                'atom',
                ','.join(elements),
            ]
        )
        _print_timing(self.verbose, 'SkProgs.prepare skgen atom run', skgen_atom_timer)

        print('\n' + '-' * 40)
        print(f'Atom parameters were calculated in {self.pre_calculation_dir}')
        print('And this folder will be deleted after the calculation finishes.')
        print('-' * 40)

        atom_results_timer = perf_counter()
        for el in elements:
            p = dftb_atoms_params[el]
            tmp_dir = ssc.get_onecenter_searchdirs([str(build_dir)], el.lower())
            calc_dir = ssc.get_matching_subdirectories(tmp_dir, ssc.ATOM_WORKDIR_PREFIX)[0]
            skgen_res = SkgenAtomResult(calc_dir)
            # Update parameters if they are not set before
            if not p.spin_constants:
                p.spin_constants = skgen_res.get_spinws().tolist()
            if not p.hubbardus:
                p.hubbardus = {vo: skgen_res.get_hubbardus()[i, i] for i, vo in enumerate(p.valences)}
            if not p.eigenvalues:
                p.eigenvalues = {vo: skgen_res.get_eigenvalues()[i] for i, vo in enumerate(p.valences)}
        _print_timing(self.verbose, 'SkProgs.prepare atom parameter extraction', atom_results_timer)

        # This trick is needed to do not rely on core skf files
        # and generate them once and reuse for all calculations
        ref_elements: list[str] = list(set(all_elements) - set(elements))
        if not ref_elements:
            _print_timing(self.verbose, 'SkProgs.prepare total', prepare_timer)
            return
        reference_skf_timer = perf_counter()

        self.run_skgen(
            all_elements=ref_elements,
            opt_elements=ref_elements,
            build_dir=build_dir,
            config_file=config_file,
            outdir=self.pre_calculation_dir,
        )
        _print_timing(self.verbose, 'SkProgs.prepare reference SKF generation', reference_skf_timer)
        _print_timing(self.verbose, 'SkProgs.prepare total', prepare_timer)

    def _update_globals(self, globals: dict):
        '''
        Update global parameters inside `hsd` file
        '''
        globals['XCFunctional'][self.xc] = {}
        globals['Superposition'] = self.superposition

    @staticmethod
    def _update_atom_configuration(atom_params: AtomParameters, atom_config: dict):
        '''
        Update atom configuration for the element

        Parameters:
        -----------
            N: int
                Atomic number
            configuration: dict
                Configuration of the element
        '''

        el = atom_params.element

        atom_config['AtomicNumber'] = atomic_numbers[el]
        atom_config['Mass'] = atomic_data[el]['mass']

        res_occupations = {}
        for vo, occ in atom_params.el_configuration.items():
            o2 = int(occ / 2)
            o1 = int(occ - o2)
            res_occupations[vo.upper()] = [o1, o2]
        atom_config['Occupations'] = res_occupations
        atom_config['ValenceShells'] = atom_params.valences

    @staticmethod
    def _update_dftb_atom_params(atom_params: AtomParameters, dftb_atom: dict):
        dftb_atom['ShellResolved'] = atom_params.shell_resolved
        if atom_params.density_confinement.name in [
            'QuadraticConfinement',
            'PowerConfinement',
        ]:
            dftb_atom['DensityCompression'] = {
                'PowerCompression': {
                    'Power': atom_params.density_confinement.s,
                    'Radius': atom_params.density_confinement.r0,
                }
            }
        elif atom_params.density_confinement.name == 'WoodsSaxonConfinement':
            dftb_atom['DensityCompression'] = {
                'WoodsSaxonCompression': {
                    'r0': atom_params.density_confinement.r0,
                    'a': atom_params.density_confinement.a,
                    'W': atom_params.density_confinement.W,
                }
            }

        # 1.2.1. Wave function confinement
        wf_comp = dftb_atom['WaveCompressions']['SingleAtomCompressions']
        for vo, wf_conf_params in atom_params.wf_confinement.items():
            if wf_conf_params.name in ['QuadraticConfinement', 'PowerConfinement']:
                wf_comp[vo[-1].upper()] = {
                    'PowerCompression': {
                        'Power': wf_conf_params.s,
                        'Radius': wf_conf_params.r0,
                    }
                }
            elif wf_conf_params.name == 'WoodsSaxonConfinement':
                wf_comp[vo[-1].upper()] = {
                    'WoodsSaxonCompression': {
                        'r0': wf_conf_params.r0,
                        'a': wf_conf_params.a,
                        'W': wf_conf_params.W,
                    }
                }

        # 1.2.2. Eigenvalues
        if atom_params.eigenvalues:
            dftb_atom['CustomizedOnsites'] = {vo.upper(): atom_params.eigenvalues[vo] for vo in atom_params.valences}

        # 1.2.3. Hubbard U
        if atom_params.hubbardus:
            dftb_atom['CustomizedHubbards'] = {vo.upper(): atom_params.hubbardus[vo] for vo in atom_params.valences}

    def _update_onecenter_params(self, dftb_params: AtomParameters, res_hsd: dict):
        ## Exponents
        ## * The exponents of our Slater-type orbital basis are almost always chosen
        ## * according to a geometric series, with the highest exponent being the atomic number of your element,
        ## * which proved to reliably converge the (pseudo-)atom DFT calculations.
        ## * In the context of DFTB I've actually never seen a different choice of Slater exponents.
        ## * Some cases required to add one additional exponent that goes beyond the atomic number to obtain a fully converged basis.

        ## Exponents
        ## * The number of exponents are to be chosen so that the results are converged.
        ## * N=3 is fine for very light atoms like hydrogen,
        ## * N=4 in the neighborhood of e.g. C,N,O,... and
        ## * N=5 for heavy elements (N=5 and 'extra=True' for tricky cases like gold).

        el = dftb_params.element
        change_exponents = False
        if el not in res_hsd['OnecenterParameters']:
            res_hsd['OnecenterParameters'][el] = deepcopy(res_hsd['OnecenterParameters'][DEF_EL])
            change_exponents = True
        one_cent_params = res_hsd['OnecenterParameters'][el]

        if len(one_cent_params['Calculator']['SlaterAtom']['Exponents']) != len(dftb_params.valences) or len(
            one_cent_params['Calculator']['SlaterAtom']['MaxPowers']
        ) != len(dftb_params.valences):
            change_exponents = True

        a0 = 1.0
        if atomic_numbers[el] <= 3:
            N = 3
            a0 = 0.5
        elif atomic_numbers[el] <= 40:
            N = 4
        else:
            N = 5

        if change_exponents:
            # Exponents and MaxPowers
            extra: bool = atomic_numbers[el] >= 72

            exponents, max_powers = {}, {}
            for vo in dftb_params.valences:
                exponents[vo[-1].upper()] = get_exponents(atomic_numbers[el], N, a0, extra)
                max_powers[vo[-1].upper()] = len(dftb_params.valences)
            one_cent_params['Calculator']['SlaterAtom']['Exponents'] = exponents
            one_cent_params['Calculator']['SlaterAtom']['MaxPowers'] = max_powers

        one_cent_params['Calculator']['SlaterAtom']['MaxSCFIterations'] = self.MaxSCFIterations
        one_cent_params['Calculator']['SlaterAtom']['SCFTolerance'] = self.SCFTolerance

    def _update_twocenter_params(self, params: DftbAtomsParameters, res_hsd: dict):
        two_cent_params = res_hsd['TwoCenterParameters']
        all_elements = params.all_elements
        for i, el1 in enumerate(all_elements):
            for el2 in all_elements[i:]:
                two_cent_params[f'{el1}-{el2}'] = deepcopy(two_cent_params['X-Y'])

    @staticmethod
    def _update_atom_parameters(atom_params: AtomParameters, res_hsd: dict):
        el = atom_params.element
        if el not in res_hsd['AtomParameters']:
            res_hsd['AtomParameters'][el] = deepcopy(res_hsd['AtomParameters'][DEF_EL])

        # 1. AtomParameters
        hsd_atom_params = res_hsd['AtomParameters'][el]

        # 1.1. AtomConfig
        SkProgs._update_atom_configuration(atom_params, hsd_atom_params['AtomConfig'])
        # 1.2. DftbAtom
        SkProgs._update_dftb_atom_params(atom_params, hsd_atom_params['DftbAtom'])

    @staticmethod
    def _cleanup_params(res_hsd: dict, all_elements: list[str]):
        del res_hsd['AtomParameters']['X']
        del res_hsd['OnecenterParameters']['X']
        del res_hsd['TwoCenterParameters']['X-Y']

    def _update_hsd(self, params: DftbAtomsParameters):
        res_hsd = hsd.load(str(DEFAULT_HSD_FILE))

        # 0. Globals
        self._update_globals(res_hsd['Globals'])

        for el, p in params:
            # 1. AtomParameters
            self._update_atom_parameters(p, res_hsd)

            # 2. OnecenterParameters
            self._update_onecenter_params(p, res_hsd)

        # 3. TwoCenterParameters
        all_elements = params.all_elements
        self._update_twocenter_params(params, res_hsd)

        # 4. Cleanup
        self._cleanup_params(res_hsd, all_elements)

        return res_hsd

    @staticmethod
    def run_skgen(
        all_elements: list[str],
        opt_elements: list[str] = [],
        build_dir: Path = Path.cwd() / '_build',
        config_file: Path = Path.cwd() / 'skdef.hsd',
        outdir: Path = Path.cwd() / 'skf',
    ):
        if not opt_elements:
            opt_elements = all_elements
        assert all([el in all_elements for el in opt_elements]), 'Some elements are not in the list of all elements'
        config_file = Path(config_file)
        assert config_file.exists(), f'Config file {config_file} does not exist'

        outdir.mkdir(parents=True, exist_ok=True)

        skgen(
            [
                *DEFAULT_SKGEN_PARAMS,
                '-b',
                str(build_dir),
                '-c',
                str(config_file),
                'sktable',
                ','.join(opt_elements),
                ','.join(all_elements),
                '--output-dir',
                str(outdir),
            ]
        )

    def generate_skf(
        self,
        all_elements: list[str],
        opt_elements: list[str],
        params: DftbAtomsParameters,
        outdir: Path = Path.cwd(),
        log: Path | None = None,
    ):
        '''
        Generate skf file(s) for given elements

        Parameters:
        -----------
            all_elements: list of all elements
            opt_elements: list of elements to optimize
            params: dictionary of parameters for each element
            outdir: folder to store skf files
        '''

        for el in params.all_elements:
            assert el in chemical_symbols, f'Element {el} does not exist in the periodic table'

        msg = 'Precalculation of Hubbards, eigenvalues and other atom parameters are not done yet.'
        assert self.pre_calculation_dir.is_dir(), msg

        outdir.mkdir(parents=True, exist_ok=True)
        self.dump_params(params, outdir)

        res_hsd = self._update_hsd(params)
        config_file = outdir / 'skdef.hsd'
        hsd.dump(res_hsd, str(config_file))

        # Copy precalculated data of Hubbards, eigenvalues and other atom parameters
        build_dir = outdir / '_build'
        precalc_build_dir = self.pre_calculation_dir / '_build'
        if precalc_build_dir.is_dir():
            shutil.copytree(precalc_build_dir, build_dir)

        self.run_skgen(
            all_elements=all_elements,
            opt_elements=opt_elements,
            build_dir=build_dir,
            config_file=config_file,
            outdir=outdir,
        )

        if not self.verbose:
            shutil.rmtree(build_dir)
