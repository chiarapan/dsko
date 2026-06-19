import logging

import numpy as np
from ase.data import chemical_symbols

from dsko.common.confinements import Confinement, ConfinementType
from dsko.common.params import AtomParameters, DftbAtomsParameters

ALL_TARGETS = [
    'dens_conf',  # density confinement
    'wf_conf',  # wavefunction confinement, different for each orbital
    'U',  # Hubbard U, the same for each orbital
    'E',  # Eigenvalues E, different for each orbital
]


class Weights:
    '''
    Class that sets the weights for the quadratic penalty in the cost function.
    It is target-specific, i.e. the user can set different weights for different targets.
    Also, it is element-specific, i.e. the user can set different weights for different elements.
    '''

    # dictionary of weights for each target for each element
    _weights: dict[str, dict[str, float]] = {}

    def __init__(self, weights: dict) -> None:
        all_elements = set()
        for target, el_weights in weights.items():
            if target not in ALL_TARGETS:
                raise ValueError(f'Unknown parameter {target}!')

            for el, value in el_weights.items():
                if el not in chemical_symbols:
                    raise ValueError(f'Element {el} is not in the list of elements!')
                all_elements.add(el)
                assert value >= 0, f'The weight for {el} should be non negative!'

        self._weights = weights
        self._all_elements = list(all_elements)

    @classmethod
    def default_weights(cls, elements) -> 'Weights':
        return cls({k: {el: 0.0 for el in elements} for k in ALL_TARGETS})

    def update(self, other: dict) -> None:
        for target, el_weights in other.items():
            if target not in ALL_TARGETS:
                raise ValueError(f'Unknown parameter {target}!')

            for el, value in el_weights.items():
                if el not in chemical_symbols:
                    raise ValueError(f'Element {el} is not in the list of elements!')
                assert value >= 0, f'The weight for {el} should be non negative!'

            # After the checks, update the weights
            self._weights[target].update(el_weights)

    def wf_conf(self, element: str) -> float:
        if element not in self._all_elements:
            raise ValueError(f'Element {element} is not in the list of elements!')
        return self._weights['wf_conf'][element]

    def dens_conf(self, element: str) -> float:
        if element not in self._all_elements:
            raise ValueError(f'Element {element} is not in the list of elements!')

        return self._weights['dens_conf'][element]

    def U(self, element: str) -> float:
        if element not in self._all_elements:
            raise ValueError(f'Element {element} is not in the list of elements!')

        return self._weights['U'][element]

    def E(self, element: str) -> float:
        if element not in self._all_elements:
            raise ValueError(f'Element {element} is not in the list of elements!')

        return self._weights['E'][element]


class Targets:
    _wf_conf = None
    _wf_shell_resolved: dict[str, bool] = {}
    _dens_conf = None
    _hubbardus = None
    _eigenvalues = None

    def __init__(self, targets: dict, valences: dict[str, list[str]]) -> None:
        for el, val in valences.items():
            if el not in chemical_symbols:
                raise ValueError(f'Element {el} is not in the list of elements!')

        # {element: [valence orbitals]}
        self.valences: dict[str, list[str]] = valences
        for target in targets:
            if target not in ALL_TARGETS:
                raise ValueError(f'Unknown parameter {target}!')
        self.parse_input(**targets)

    def shell_resolved(self, element: str) -> bool:
        assert element in self.valences, f'Element {element} not in the list of elements!'
        return self._wf_shell_resolved[element]

    def parse_input(
        self,
        wf_conf: dict | None = None,
        dens_conf: dict | None = None,
        U: dict | None = None,
        E: dict | None = None,
    ) -> None:
        self._wf_conf: dict | None = self._parse_wf_conf(wf_conf)
        self._dens_conf = self._parse_dens_conf(dens_conf)
        self._hubbardus = self._parse_hubbardus(U)
        self._eigenvalues = self._parse_eigenvalues(E)

    def _parse_wf_conf(self, wf_conf: dict | str | None) -> dict | None:
        if wf_conf is None:
            return None
        elif isinstance(wf_conf, str):
            wf_conf: dict = {el: wf_conf for el in self.valences}

        # first key is an element, second key is the orbital
        parsed_wf_conf: dict[str, dict[str, Confinement]] = {}

        # By default, the shell_resolved is set to False
        shell_resolved: bool = wf_conf.pop('shell_resolved', False)
        if not wf_conf:
            raise ValueError('No wavefunction confinement is set properly!\nPlease, add values for the elements!')

        for element, conf in wf_conf.items():
            if element not in self.valences:
                raise ValueError(f'Element {element} is not in the list of elements!')
            if shell_resolved:
                if isinstance(conf, str):
                    conf = {orb: conf for orb in self.valences[element]}

                for orb in self.valences[element]:
                    if orb not in conf:
                        raise ValueError(f'Valence orbital {orb} is not in the list of valence orbitals for {element}!')

                parsed_wf_conf[element] = {
                    orbital: ConfinementType.from_string(conf_type) for orbital, conf_type in conf.items()
                }

                # Check if we set params for all orbitals for the case of WS or Quadratic confinement
                self._wf_shell_resolved[element] = True
            else:
                if isinstance(conf, dict):
                    logging.warning(f'Element {element} has shell_resolved set to False, thus ')
                    conf_type: str = list(conf.values())[0]
                else:
                    conf_type: str = conf
                parsed_wf_conf[element] = {
                    orbital: ConfinementType.from_string(conf_type) for orbital in self.valences[element]
                }
                self._wf_shell_resolved[element] = False
        return parsed_wf_conf

    def _parse_dens_conf(self, dens_conf: dict | str | None) -> dict[str, Confinement] | None:
        if dens_conf is None:
            return None
        elif isinstance(dens_conf, str):
            dens_conf = {el: dens_conf for el in self.valences}
        parsed_dens_conf: dict[str, Confinement] = {}
        for element, conf in dens_conf.items():
            if element not in self.valences:
                raise ValueError(f'Element {element} is not in the list of elements!')
            if not isinstance(conf, str):
                raise ValueError(f'Invalid type of the target dens_conf for {element}!')
            parsed_dens_conf[element] = ConfinementType.from_string(conf)
        return parsed_dens_conf

    def _parse_hubbardus(self, U):
        if U is None:
            return None
        # dictionary of Hubbard U values for each element
        # the key is chemical symbol of the element
        parsed_U: dict[str, list] = {}
        if isinstance(U, list):
            for el in U:
                if el not in self.valences:
                    raise ValueError(f'Element {el} is not in the list of elements!')
            U = {el: self.valences[el] for el in U}
        for element, orbitals in U.items():
            if element not in self.valences:
                raise ValueError(f'Element {element} is not in the list of elements!')
            for vo in orbitals:
                if vo not in self.valences[element]:
                    raise ValueError(f'Valence orbital {vo} is not in the list of valence orbitals for {element}!')
            parsed_U[element] = orbitals
        return parsed_U

    def _parse_eigenvalues(self, E):
        if E is None:
            return None
        parsed_E: dict[str, list] = {}
        if isinstance(E, list):
            for el in E:
                if el not in self.valences:
                    raise ValueError(f'Element {el} is not in the list of elements!')
            E = {el: self.valences[el] for el in E}
        for element, orbitals in E.items():
            if element not in self.valences:
                raise ValueError(f'Element {element} is not in the list of elements!')
            for vo in orbitals:
                if vo not in self.valences[element]:
                    raise ValueError(f'Valence orbital {vo} is not in the list of valence orbitals for {element}!')
            parsed_E[element] = orbitals
        return parsed_E

    def params_names(self, element: str) -> list[str]:
        assert element in self.elements, f'Element {element} not in the list of elements!'
        params_per_el: list[str] = []

        # Wavefunction confinement
        if self.wf_conf(element):
            if self.shell_resolved(element):
                for vo, conf_type in self.wf_conf(element).items():
                    params_per_el += [f'{n}_wf_{element}_{vo}' for n in conf_type.params_names]
            else:
                # random valence orbital. All values are the same
                vo = list(self.wf_conf(element).keys())[0]
                params_per_el += [f'{n}_wf_{element}' for n in self.wf_conf(element)[vo].params_names]

        # Density confinement
        if self.dens_conf(element):
            params_per_el += [f'{n}_dens_{element}' for n in self.dens_conf(element).params_names]

        # Hubbard U
        if self.hubbardus(element) is not None:
            params_per_el += [f'U_{vo}_{element}' for vo in self.hubbardus(element)]

        # Eigenvalues
        if self.eigenvalues(element) is not None:
            params_per_el += [f'E_{vo}_{element}' for vo in self.eigenvalues(element)]

        return params_per_el

    def params_values(self, at_params: AtomParameters) -> list[float]:
        el = at_params.element
        assert el in self.elements, f'Element {el} not in the list of elements in targets!'
        params_values: list[float] = []

        wf_conf: dict[str, Confinement] = at_params.wf_confinement
        dens_conf: Confinement = at_params.density_confinement

        # Wavefunction confinement
        if self.wf_conf(el) is not None:
            if self.shell_resolved(el):
                for vo, conf in self.wf_conf(el).items():
                    msg = f'Confinement for {vo} is not the same type as in the target!'
                    assert conf.name == wf_conf[vo].name, msg
                    params_values += wf_conf[vo].values
            else:
                # random valence orbital. All values are the same
                vo = list(wf_conf.keys())[0]
                params_values += wf_conf[vo].values

        # Density confinement
        if self.dens_conf(el):
            params_values += dens_conf.values

        # Hubbard U
        if self.hubbardus(el) is not None:
            for vo in self.hubbardus(el):
                params_values.append(at_params.hubbardus[vo])

        # Eigenvalues
        if self.eigenvalues(el) is not None:
            for vo in self.eigenvalues(el):
                params_values.append(at_params.eigenvalues[vo])

        assert len(params_values) == len(self.params_names(el))
        return params_values

    @property
    def elements(self) -> list[str]:
        elements: set[str] = set()
        for data in [self._wf_conf, self._dens_conf, self._hubbardus, self._eigenvalues]:
            if data is not None:
                elements.update(data.keys())
        return list(elements)

    def wf_conf(self, element: str) -> dict[str, Confinement] | None:
        '''
        return valence orbitals for the element if wf confinement are set for this element,
        otherwise return empty list
        '''
        if self._wf_conf is not None and element in self._wf_conf:
            return self._wf_conf[element]
        return None

    def dens_conf(self, element: str) -> bool | None:
        '''
        return None if dens_conf is not set for the element,
        return True if dens_conf is set for the element, otherwise return False
        '''
        if self._dens_conf is not None and element in self._dens_conf:
            return self._dens_conf[element]
        return None

    def hubbardus(self, element: str) -> list[str] | None:
        '''
        Return valence orbitals for the element if hubbard U values are set in the targets,
        otherwise return None
        '''
        if self._hubbardus is not None and element in self._hubbardus:
            return self._hubbardus[element]
        return None

    def eigenvalues(self, element: str) -> list[str] | None:
        '''
        Return valence orbitals for the element if eigenvalues are set in the targets,
        otherwise return None
        '''
        if self._eigenvalues is not None and element in self._eigenvalues:
            return self._eigenvalues[element]
        return None

    def diff_params(self, p1: DftbAtomsParameters, p2: DftbAtomsParameters, weights: Weights) -> float:
        '''
        Calculate the difference between two sets of DFTB parameters
        to be used as a quadratic penalty in the cost function,
        if the user wishes to only slightly optimize some parameters w.r.t. a provided reference set.

        Example 1:
        O in the reference file, Zn in the target, then the difference is not calculated.

        Example 2:
        Zn and O in the reference file, Zn and O in the target, then the difference is calculated for both elements.

        Example 3:
        Zn in the reference file, Zn and O in the target, then the difference is calculated only for Zn.

        ! NOTE 1 !
        ! The difference is calculated for the common elements in the sets of parameters !
        ! If the elements are not the same, the difference is not calculated for them !
        ! If Confinements in both sets are not the same type (see confinements.py file) the diff method will fail !

        ! NOTE 2 !
        ! If you do not want to include some of the target parameters into diff, set proper weight to 0.0 !
        ! Example: `{dens_conf: 0.0, wf_conf: 0.0, U: 1.0, E: 1.0}`


        ! NOTE 3 !
        ! At runtime, the quadratic penalty is disabled by default, i.e. all the coefficients are defaulted to 0.0 !
        ! You need to explicitly set the coefficients for the parameters
        ! you wish to include in the quadratic penalty to some nonzero value in your input file
        ! (does not have to be 1; they can be different if you want to place different weights
        ! on the penalty for different parameters - the smaller the weight, the more flexible the optimization) !
        ! Example: `{dens_conf: 0.0, wf_conf: 0.0, U: 0.5, E: 1.0}`

        Parameters:
        p1: DftbAtomsParameters
            First set of parameters
        p2: DftbAtomsParameters
            Second set of parameters

        '''

        common_elements = set(p1.all_elements) & set(p2.all_elements) & set(self.elements)

        total_diffs = []
        for el in common_elements:
            p_ref_el, p2_el = p1[el], p2[el]

            # TODO check if the valences are the same
            val_orbs = set(p_ref_el.valences) & set(p2_el.valences)

            # wf confinement
            if self.wf_conf(el) is not None:
                curr_val_orbs = val_orbs if len(self.wf_conf(el)) else val_orbs
                k = weights.wf_conf(el)
                # if np.isclose(k, 0.0):
                #    continue

                for vo in curr_val_orbs:
                    total_diffs.append(Confinement.diff(p_ref_el.wf_confinement[vo], p2_el.wf_confinement[vo], k=k))

            if self.dens_conf(el):
                k = weights.dens_conf(el)
                # if np.isclose(k, 0.0):
                #    continue

                total_diffs.append(Confinement.diff(p_ref_el.density_confinement, p2_el.density_confinement, k=k))

            # U-values
            if self.hubbardus(el) is not None:
                curr_val_orbs = val_orbs if len(self.hubbardus(el)) else val_orbs
                k = weights.U(el)
                # if np.isclose(k, 0.0):
                #    continue

                for vo in curr_val_orbs:
                    total_diffs.append(k * np.power(p_ref_el.hubbardus[vo] - p2_el.hubbardus[vo], 2))

            # Eigenvalues
            if self.eigenvalues(el) is not None:
                curr_val_orbs = val_orbs if len(self.eigenvalues(el)) else val_orbs
                k = weights.E(el)
                # if np.isclose(k, 0.0):
                #    continue

                for vo in curr_val_orbs:
                    total_diffs.append(k * np.power(p_ref_el.eigenvalues[vo] - p2_el.eigenvalues[vo], 2))

        return np.average(total_diffs)
