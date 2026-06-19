from dataclasses import asdict, dataclass, field

from ase.data import atomic_numbers, chemical_symbols, covalent_radii
from ase.units import Bohr

# For hubbard derivs
from dsko.common.atomic_data import PARAMETERS_3OB as P_3OB
from dsko.common.atomic_data import atomic_data
from dsko.common.confinements import Confinement, ConfinementType, QuadraticConfinement


@dataclass
class AtomParameters:
    '''
    Class for DFTB parameters of a single chemical element
    '''

    element: str
    config: str
    valences: list[str]
    el_configuration: dict[str, int]
    wf_confinement: dict[str, Confinement] | None = None
    density_confinement: Confinement | None = None
    hubbardus: dict[str, float] | float = field(default_factory=dict)
    eigenvalues: dict[str, float] | float = field(default_factory=dict)
    spin_constants: list[float] | None = field(default_factory=list)
    hubbard_derivs: dict[str, float] | None = None

    def __post_init__(self):
        '''
        Simple post-initialization that ensures the element is valid
        and all required attributes are set properly.
        '''
        assert self.element in chemical_symbols, f'Element {self.element} is not in the periodic table'

        # Convert hubbardus and eigenvalues to dictionaries if they are floats
        if isinstance(self.hubbardus, float) and self.valences is not None:
            self.hubbardus = {vo: self.hubbardus for vo in self.valences}

        if isinstance(self.eigenvalues, float) and self.valences is not None:
            self.eigenvalues = {vo: self.eigenvalues for vo in self.valences}

    @classmethod
    def from_args(
        cls,
        element: str,
        wf_confinement: dict[str, Confinement] | None = None,
        density_confinement: Confinement | None = None,
        hubbardus: dict[str, float] | float = {},
        eigenvalues: dict[str, float] | float = {},
        config: str | None = None,
        valences: list[str] = [],
        el_configuration: dict[str, int] = {},
        spin_constants: list[float] = [],
        hubbard_derivs: dict[str, float] = {},
    ) -> 'AtomParameters':
        '''
        Create an AtomParameters object with proper validation and default values.
        '''
        assert element in chemical_symbols, f'Element {element} is not in the periodic table'

        # Get element data from atomic_data
        el_data = atomic_data[element]

        # Set default values
        if config is None:
            config: str = el_data['core_config']

        if not valences:
            valences = el_data['valence_orbitals'].copy()
        else:
            msg = f'Valences for element {element} are not set correctly. Check them again!'
            missing_valences = list(set(el_data['valence_orbitals']) - set(valences))
            tmp_valences = ['s', 'p', 'd', 'f']
            for vo in valences:
                assert vo[-1] in tmp_valences, msg
                tmp_valences.remove(vo[-1])

            map_l = {'s': 0, 'p': 1, 'd': 2, 'f': 3}
            max_l = max([map_l[vo[-1]] for vo in valences])
            for vo in missing_valences:
                assert map_l[vo[-1]] > max_l, msg
                assert vo[-1] in tmp_valences, f'Valence orbital {vo} is missing in valences for element {element}'

        if not el_configuration:
            el_configuration = el_data['configuration'].copy()

        # Trick to make sure that all valences are present in the configuration
        el_configuration.update({v: 0 for v in valences if v not in el_configuration})

        # Set up wave function confinement parameters
        if wf_confinement is not None:
            if isinstance(wf_confinement, dict):
                for vo, conf in wf_confinement.items():
                    assert isinstance(conf, Confinement), 'wf_confinement should be a Confinement object'
            elif isinstance(wf_confinement, Confinement):
                wf_confinement = {vo: wf_confinement for vo in valences}
        else:
            ref_R = covalent_radii[atomic_numbers[element]] / Bohr
            wf_conf_params = {'r0': ref_R}
            wf_confinement = {vo: QuadraticConfinement(**wf_conf_params) for vo in valences}

        # Set up density confinement parameters
        if density_confinement is None:
            ref_R = covalent_radii[atomic_numbers[element]] / Bohr
            dens_conf_params = {'r0': 5 * ref_R}
            density_confinement = QuadraticConfinement(**dens_conf_params)

        # Convert hubbardus and eigenvalues to dictionaries if they are floats
        if isinstance(hubbardus, float):
            hubbardus: dict[str, float] = {vo: hubbardus for vo in valences}

        if isinstance(eigenvalues, float):
            eigenvalues: dict[str, float] = {vo: eigenvalues for vo in valences}

        # Ensure all valences are in the right format for wf_confinement, hubbardus, eigenvalues
        for vo in valences:
            if vo not in wf_confinement and wf_confinement:
                assert vo[-1] in wf_confinement, f'Orbital {vo} is not in valences for {element}'
                wf_confinement[vo] = wf_confinement[vo[-1]]
                del wf_confinement[vo[-1]]
            if vo not in hubbardus and hubbardus:
                assert vo[-1] in hubbardus, f'Orbital {vo} is not in valences for {element}'
                hubbardus[vo] = hubbardus[vo[-1]]
                del hubbardus[vo[-1]]
            if vo not in eigenvalues and eigenvalues:
                assert vo[-1] in eigenvalues, f'Orbital {vo} is not in valences for {element}'
                eigenvalues[vo] = eigenvalues[vo[-1]]
                del eigenvalues[vo[-1]]

        # Set default hubbard_derivs
        if not hubbard_derivs:
            if element in P_3OB and 'Uder' in P_3OB[element]:
                hubbard_derivs = P_3OB[element]['Uder']

        # Create the AtomParameters instance
        return cls(
            element=element,
            config=config,
            valences=valences,
            el_configuration=el_configuration,
            wf_confinement=wf_confinement,
            density_confinement=density_confinement,
            hubbardus=hubbardus,
            eigenvalues=eigenvalues,
            spin_constants=spin_constants,
            hubbard_derivs=hubbard_derivs,
        )

    @property
    def can_be_reference(self) -> bool:
        '''
        Check if these parameters can be a reference
        '''
        return (
            self.spin_constants is not None
            and self.hubbardus is not None
            and self.eigenvalues is not None
            and self.wf_confinement is not None
            and self.density_confinement is not None
        )

    def __setattr__(self, name, value):
        if name == 'density_confinement':
            if value is not None and not isinstance(value, Confinement):
                raise KeyError('density_confinement should be a Confinement object')
        elif name == 'wf_confinement':
            if value is not None and self.valences is not None:
                if isinstance(value, dict):
                    for vo, conf in value.items():
                        assert vo in self.valences, f'Orbital {vo} is not in valences for {self.element}'
                        if not isinstance(conf, Confinement):
                            raise KeyError('wf_confinement should be a Confinement object')
        elif name == 'hubbardus':
            if self.valences is not None:
                for vo, U in value.items():
                    assert vo in self.valences, f'Orbital {vo} is not in valences for {self.element}'
        elif name == 'eigenvalues':
            if self.valences is not None:
                for vo, E in value.items():
                    assert vo in self.valences, f'Orbital {vo} is not in valences for {self.element}'

        super().__setattr__(name, value)

    @property
    def max_am(self) -> str:
        '''
        Get maximum angular momentum for the element
        '''
        max_ind = max(['spdf'.index(occ[-1]) for occ in self.valences])
        return 'spdf'[max_ind]

    @property
    def N_val_electrons(self) -> int:
        '''
        Get the number of valence electrons for the element
        '''
        return sum([self.el_configuration[vo] for vo in self.valences])

    @property
    def shell_resolved(self) -> bool:
        '''
        Show whether the wf confinement is shell-resolved
        * `False` if all valence orbitals have the same confinement parameters
        * `True` if not :)
        '''

        wf_conf = self.wf_confinement
        return not all(conf1 == conf2 for conf1 in wf_conf.values() for conf2 in wf_conf.values())

    @classmethod
    def from_dict(cls, params_dict: dict) -> 'AtomParameters':
        '''
        Create AtomParameters object from dictionary
        '''
        if 'wf_confinement' in params_dict:
            for vo, conf in params_dict['wf_confinement'].items():
                conf_type: str = conf.pop('name')
                params_dict['wf_confinement'][vo] = ConfinementType.from_string(conf_type)(**conf)
        if 'density_confinement' in params_dict:
            conf = params_dict['density_confinement']
            conf_type: str = conf.pop('name')
            params_dict['density_confinement'] = ConfinementType.from_string(conf_type)(**conf)
        return cls(**params_dict)

    def to_dict(self) -> dict:
        raw_dict = asdict(self)
        if self.density_confinement is not None:
            raw_dict['density_confinement'] = self.density_confinement.as_dict()
        if self.wf_confinement is not None:
            raw_dict['wf_confinement'] = {vo: conf.as_dict() for vo, conf in self.wf_confinement.items()}
        return raw_dict

    def __eq__(self, other) -> bool:
        if self.wf_confinement is None != other.wf_confinement is None:
            return False

        if self.density_confinement is None != other.density_confinement is None:
            return False

        if self.wf_confinement is not None and other.wf_confinement is not None:
            is_wf_keys_same = set(self.wf_confinement.keys()) == set(other.wf_confinement.keys())
            if not is_wf_keys_same:
                return False
            for vo in self.wf_confinement.keys():
                if self.wf_confinement[vo] != other.wf_confinement[vo]:
                    return False

        if self.density_confinement is not None and other.density_confinement is not None:
            if self.density_confinement != other.density_confinement:
                return False
        return True


class DftbAtomsParameters:
    '''
    Class for DFTB parameters of a multiple chemical element
    '''

    def __init__(self, params: list[AtomParameters] = []):
        self._dftb_atoms_params: dict[str, AtomParameters] = {}

        for atom_params in params:
            el: str = atom_params.element
            assert el in chemical_symbols, f'Element {el} is not in the periodic table'
            self._dftb_atoms_params[el] = atom_params

    def __getitem__(self, key: str) -> AtomParameters:
        return self._dftb_atoms_params[key]

    @property
    def valences(self) -> dict[str, list[str]]:
        '''
        Valences for all elements
        '''
        return {el: self._dftb_atoms_params[el].valences for el in self._dftb_atoms_params.keys()}

    @property
    def all_elements(self) -> list[str]:
        return list(self._dftb_atoms_params.keys())

    @property
    def spin_constants(self) -> dict[str, list[float]] | None:
        res_spin_constants = {}
        for el, p in self._dftb_atoms_params.items():
            if p.spin_constants:
                res_spin_constants[el] = p.spin_constants
        return res_spin_constants if res_spin_constants else None

    def add(self, params: dict | AtomParameters) -> None:
        if isinstance(params, dict):
            if 'element' in params:
                el = params['element']
                assert el in chemical_symbols, f'Element {el} is not in the periodic table'
                self._dftb_atoms_params[el] = AtomParameters.from_args(**params)
        elif isinstance(params, AtomParameters):
            self._dftb_atoms_params[params.element] = params
        else:
            raise ValueError('params should be a dictionary or AtomParameters object')

    def __iter__(self):
        self._iter_index = 0
        return self

    def __next__(self) -> tuple[str, AtomParameters]:
        if self._iter_index >= len(self._dftb_atoms_params):
            raise StopIteration
        element = list(self._dftb_atoms_params.keys())[self._iter_index]
        atom_params = self._dftb_atoms_params[element]
        self._iter_index += 1
        return element, atom_params

    def update(self, other) -> None:
        for el, params in other._dftb_atoms_params.items():
            self._dftb_atoms_params[el] = params

    def to_dict(self) -> dict:
        return {el: self._dftb_atoms_params[el].to_dict() for el in self._dftb_atoms_params.keys()}

    @classmethod
    def from_dict(cls, params_dict: dict) -> 'DftbAtomsParameters':
        for el in params_dict:
            assert el in chemical_symbols, f'Element {el} is not in the periodic table'
        return cls([AtomParameters.from_dict(params_dict[el]) for el in params_dict])

    def __eq__(self, other) -> bool:
        if set(self.all_elements) != set(other.all_elements):
            return False

        for el in self.all_elements:
            if self[el] != other[el]:
                return False
        return True
