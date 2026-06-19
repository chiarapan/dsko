import logging

from ase.data import atomic_numbers, covalent_radii
from ase.units import Bohr

from dsko.common.confinements import (
    Confinement,
    PowerConfinement,
    QuadraticConfinement,
    WoodsSaxonConfinement,
)
from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.common.targets import Targets

SIGMA_DEF = 3.0
A_DEF = 30.0
W_DEF = 400.0
MIN_FACTOR, MAX_FACTOR = 0.9, 1.1


class Bounds:
    '''
    This class is made for handling the bounds for wavefunction and density confinements.
    It also takes into account unconventionally confined orbitals, such as `d` orbital for O,
    or `f` orbitals for Ni.
    Totally related on the `Targets` class.
    '''

    # {element: {orbital: {key (r0 or s): (min_value, max_value)}}}
    _wf_bounds: dict[str, dict[str, dict[str, tuple[float, float]]]] = {}

    # {element: {key (r0 or s): (min_value, max_value)}}
    _dens_bounds: dict[str, dict[str, tuple[float, float]]] = {}

    # {element: valence: (min_value, max_value)}
    _eigenvalues_bounds: dict[str, dict[str, tuple[float, float]]] = {}

    # {element: valence: (min_value, max_value)}
    _hubbardus_bounds: dict[str, dict[str, tuple[float, float]]] = {}

    def __init__(
        self,
        targets: Targets,
        reference: DftbAtomsParameters | None = None,
        wf_conf: dict | None = None,
        dens_conf: dict | None = None,
        E: dict | None = None,
        U: dict | None = None,
    ):
        '''
        Parameters:
        - elements (List[str]): A list of chemical elements.
        - bounds (Optional[dict]): A dictionary containing the bounds for wavefunction (wf_conf) and/or density (dens_conf) confinement.
        - valences (Optional[dict]): A dictionary containing the valence orbitals for each element.
        '''

        self._TARGETS: Targets = targets
        self._REFERENCE: DftbAtomsParameters = reference

        if wf_conf is not None:
            self._parse_wf_bounds(wf_conf)

        if dens_conf is not None:
            self._parse_dens_bounds(dens_conf)

        if E is not None:
            self._parse_eigenvalues_bounds(E)

        if U is not None:
            self._parse_hubbardus_bounds(U)

    def _default_conf_bounds(self, conf_type: str, element: str, vo: str, what: str) -> dict[str, tuple[float, float]]:
        if self._REFERENCE is None:
            ## we can't get rid of this otherwise creating bounds **outside** dftb_params_optimizer.py (e.g. unit tests) fails; made it consistent.
            COV_R = covalent_radii[atomic_numbers[element]] / Bohr  # in Bohr
            REF_R = COV_R
            min_s, max_s = MIN_FACTOR * SIGMA_DEF, MAX_FACTOR * SIGMA_DEF
            min_a, max_a = MIN_FACTOR * A_DEF, MAX_FACTOR * A_DEF
            min_W, max_W = MIN_FACTOR * W_DEF, MAX_FACTOR * W_DEF
            if vo is None:
                REF_R = 5 * COV_R if what == 'dens' else COV_R
        else:
            if vo is None:
                if what == 'dens':  # density compression
                    conf_dict = self._REFERENCE[element].density_confinement.as_dict()
                else:  # wf compression non shell resolved
                    vo = list(self._REFERENCE[element].wf_confinement)[-1]
                    conf_dict = self._REFERENCE[element].wf_confinement[vo].as_dict()
            else:
                conf_dict = self._REFERENCE[element].wf_confinement[vo].as_dict()
            REF_R: float = conf_dict['r0']  # Default E
            if conf_type == PowerConfinement.name:
                min_s, max_s = MIN_FACTOR * conf_dict['s'], MAX_FACTOR * conf_dict['s']
            elif conf_type == WoodsSaxonConfinement.name:
                min_a, max_a = MIN_FACTOR * conf_dict['a'], MAX_FACTOR * conf_dict['a']
                min_W, max_W = MIN_FACTOR * conf_dict['W'], MAX_FACTOR * conf_dict['W']
        min_r, max_r = MIN_FACTOR * REF_R, MAX_FACTOR * REF_R

        if conf_type == QuadraticConfinement.name:
            return {'r0': (min_r, max_r)}
        elif conf_type == PowerConfinement.name:
            return {'r0': (min_r, max_r), 's': (min_s, max_s)}
        elif conf_type == WoodsSaxonConfinement.name:
            return {'r0': (min_r, max_r), 'a': (min_a, max_a), 'W': (min_W, max_W)}
        else:
            raise ValueError(f'Confinement type {conf_type} is not supported!')

    def _default_eigenvalues_bounds(self, element: str, vo: str) -> tuple[float, float]:
        assert element in self._TARGETS.elements, f'Element {element} is not in the list of elements!'
        if self._TARGETS.eigenvalues(element) is None:
            raise ValueError(f'Element {element} is not set for eigenvalues in Targets! Thus, cannot be parsed!')

        if vo not in self._TARGETS.eigenvalues(element):
            raise ValueError(f'Orbital {vo} is not set for eigenvalues in Targets! Thus, cannot be parsed!')

        if self._REFERENCE is None:
            logging.warning('No reference parameters are set! Using default bounds!')
            return (-1, 1)

        min_c, max_c = 0.9, 1.1
        DEF_E_vo: float = self._REFERENCE[element].eigenvalues[vo]  # Default E
        low, high = (min_c * DEF_E_vo, max_c * DEF_E_vo) if DEF_E_vo > 0 else (max_c * DEF_E_vo, min_c * DEF_E_vo)
        return (low, high)

    def _default_hubbardus_bounds(self, element: str, vo: str) -> tuple[float, float]:
        assert element in self._TARGETS.elements, f'Element {element} is not in the list of elements!'
        if self._TARGETS.hubbardus(element) is None:
            raise ValueError(f'Element {element} is not set for hubbardus in Targets! Thus, cannot be parsed!')

        if self._REFERENCE is None:
            logging.warning('No reference parameters are set! Using default bounds!')
            return (-1, 1)

        min_c, max_c = 0.9, 1.1
        DEF_ATOM_PARAMS: AtomParameters = self._REFERENCE[element]
        DEF_U_vo: float = DEF_ATOM_PARAMS.hubbardus[vo]
        low, high = (min_c * DEF_U_vo, max_c * DEF_U_vo) if DEF_U_vo > 0 else (max_c * DEF_U_vo, min_c * DEF_U_vo)
        return (low, high)

    def _parse_wf_bounds(self, bounds: dict[str, dict]) -> None:
        # {element: {orbital: {param_name: (min_value, max_value)}}}
        wf_bounds: dict[str, dict[str, dict[str, tuple[float, float]]]] = {}

        for el, orbital_bounds in bounds.items():
            if self._TARGETS.wf_conf(el) is None:
                raise ValueError(f'Element {el} is not set for wf confinement in Targets! Thus, cannot be parsed!')

            wf_bounds[el] = {}
            if not self._TARGETS.shell_resolved(el):
                if any([orb in orbital_bounds for orb in self._TARGETS.wf_conf(el)]):
                    raise ValueError(f'Element {el} is not shell-resolved, but some orbitals are set in the bounds!')
                orbital_bounds = {vo: orbital_bounds for vo in self._TARGETS.wf_conf(el)}
            else:
                if isinstance(orbital_bounds, tuple):
                    orbital_bounds = {vo: orbital_bounds for vo in self._TARGETS.wf_conf(el)}

            for vo, vo_bounds in orbital_bounds.items():
                if vo not in self._TARGETS.wf_conf(el):
                    raise ValueError(f'Orbital {vo} is not in the list of valence orbitals for the element {el}!')

                wf_bounds[el][vo] = {}
                for p, (b_min, b_max) in vo_bounds.items():
                    if p not in self._TARGETS.wf_conf(el)[vo].params_names:
                        msg = f'Parameter {p} is not in the list of params for the confinement\
                            {self._TARGETS.wf_conf(el)[vo].name}!'
                        logging.warning(msg)
                        continue

                    assert b_min < b_max, 'The lower bound must be lower than the higher bound!'
                    wf_bounds[el][vo][p] = (float(b_min), float(b_max))

        self._wf_bounds = wf_bounds

    def _parse_dens_bounds(self, bounds: dict[str, dict]) -> None:
        # {element: {param_name: (min_value, max_value)}}
        dens_bounds: dict[str, dict[str, tuple[float, float]]] = {}

        for el, el_bounds in bounds.items():
            if self._TARGETS.dens_conf(el) is None:
                logging.warning(f'Element {el} is not set for density confinement in Targets! Thus, cannot be parsed!')

            dens_bounds[el] = {}
            for p, (b_min, b_max) in el_bounds.items():
                if p not in self._TARGETS.dens_conf(el).params_names:
                    msg = f'Parameter {p} is not in the list of params\
                            for the confinement {self._TARGETS.dens_conf(el).name}!'
                    logging.warning(msg)
                    continue

                assert b_min < b_max, 'The lower bound must be lower than the higher bound!'
                dens_bounds[el][p] = (b_min, b_max)

        self._dens_bounds = dens_bounds

    def _parse_eigenvalues_bounds(self, bounds: dict[str, dict]) -> None:
        # {element: {valence: (min_value, max_value)}}
        eigenvalues_bounds: dict[str, dict[str, tuple[float, float]]] = {}

        for el, el_bounds in bounds.items():
            if el not in self._TARGETS.elements:
                logging.warning(f'Element {el} is not in the list of elements! Skipping!')
                continue

            el_valences = self._TARGETS.valences[el]
            eigenvalues_bounds[el] = {}
            if isinstance(el_bounds, tuple):
                el_bounds = {vo: el_bounds for vo in el_valences}
            for vo, (b_min, b_max) in el_bounds.items():
                if vo not in el_valences:
                    logging.warning(f'Valence {vo} is not in the list of valence orbitals for the element {el}!')
                    continue

                assert b_min < b_max, 'The lower bound must be lower than the higher bound!'
                eigenvalues_bounds[el][vo] = (b_min, b_max)

        self._eigenvalues_bounds = eigenvalues_bounds

    def _parse_hubbardus_bounds(self, bounds: dict[str, dict]) -> None:
        # {element: {valence: (min_value, max_value)}}
        hubbardus_bounds: dict[str, dict[str, tuple[float, float]]] = {}

        for el, el_bounds in bounds.items():
            if el not in self._TARGETS.elements:
                logging.warning(f'Element {el} is not in the list of elements! Skipping!')
                continue

            el_valences = self._TARGETS.valences[el]
            hubbardus_bounds[el] = {}
            if isinstance(el_bounds, tuple):
                el_bounds = {vo: el_bounds for vo in el_valences}
            for vo, (b_min, b_max) in el_bounds.items():
                if vo not in el_valences:
                    logging.warning(f'Valence {vo} is not in the list of valence orbitals for the element {el}!')
                    continue

                assert b_min < b_max, 'The lower bound must be lower than the higher bound!'
                hubbardus_bounds[el][vo] = (b_min, b_max)

        self._hubbardus_bounds = hubbardus_bounds

    def wf(self, el: str, vo: str | None = None) -> dict[str, tuple[float, float]]:
        # Returns the wavefunction bounds

        if self._TARGETS.wf_conf(el) is None:
            raise ValueError(f'Element {el} is not set for wf confinement in Targets! Thus, cannot be parsed!')

        # For default bounds
        rand_orb_conf: Confinement = list(self._TARGETS.wf_conf(el).values())[0]
        default_bounds = self._default_conf_bounds(conf_type=rand_orb_conf.name, element=el, vo=vo, what='wf')

        if el not in self._wf_bounds:
            if vo is None:
                logging.warning(f'Element {el} is not in the list of elements with wf bounds! Using default bounds!')
            return default_bounds

        if vo is None:
            # Random VO bounds
            logging.warning(f'Orbital {el} is not in the list of elements with wf bounds! Using default bounds!')
            el_bounds = list(self._wf_bounds[el].values())[0]
            res_bounds = default_bounds.copy()
            res_bounds.update(el_bounds)
            return res_bounds

        if vo not in self._TARGETS.wf_conf(el):
            raise ValueError(f'Orbital {vo} is not set for wf confinement in Targets! Thus, cannot be parsed!')

        if vo not in self._wf_bounds[el]:
            logging.warning(f'Orbital {vo} is not in the list of valence orbitals for the element {el}!')
            return default_bounds

        res_bounds = default_bounds.copy()
        res_bounds.update(self._wf_bounds[el][vo])
        return res_bounds

    def dens(self, el: str) -> dict[str, tuple[float, float]]:
        # Returns the bounds for density confinement

        if self._TARGETS.dens_conf(el) is None:
            raise ValueError(f'Element {el} is not set for density confinement in Targets! Thus, cannot be parsed!')

        random_conf: Confinement = self._TARGETS.dens_conf(el)
        default_bounds = self._default_conf_bounds(conf_type=random_conf.name, element=el, vo=None, what='dens')

        if el not in self._dens_bounds:
            logging.warning(f'Element {el} is not in the list of elements with density bounds! Using default bounds!')
            return default_bounds

        # {param_name: (min_value, max_value)}
        res_bounds: dict[str, tuple[float, float]] = default_bounds.copy()
        res_bounds.update(self._dens_bounds[el])

        return res_bounds

    def hubbardus(self, el: str, vo: str) -> tuple[float, float]:
        # Returns the bounds for Hubbard U

        if self._TARGETS.hubbardus(el) is None:
            raise ValueError(f'Element {el} is not set for Hubbard U in Targets! Thus, cannot be parsed!')

        if vo not in self._TARGETS.hubbardus(el):
            raise ValueError(f'Orbital {vo} is not set for Hubbard U in Targets! Thus, cannot be parsed!')

        if el not in self._hubbardus_bounds:
            logging.warning(f'Element {el} is not in the list of elements with Hubbard U bounds! Using default bounds!')
            return self._default_hubbardus_bounds(element=el, vo=vo)

        return self._hubbardus_bounds[el][vo]

    def eigenvalues(self, el: str, vo: str) -> tuple[float, float]:
        # Returns the bounds for eigenvalues

        if self._TARGETS.eigenvalues(el) is None:
            raise ValueError(f'Element {el} is not set for eigenvalues in Targets! Thus, cannot be parsed!')

        if vo not in self._TARGETS.eigenvalues(el):
            raise ValueError(f'Orbital {vo} is not set for eigenvalues in Targets! Thus, cannot be parsed!')

        if el not in self._eigenvalues_bounds:
            msg = f'Element {el} is not in the list of elements with eigenvalues bounds! Using default bounds!'
            logging.warning(msg)
            return self._default_eigenvalues_bounds(element=el, vo=vo)

        return self._eigenvalues_bounds[el][vo]
