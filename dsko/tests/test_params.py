import json
import shutil
import unittest
from pathlib import Path

import pytest

from dsko.common.confinements import PowerConfinement, QuadraticConfinement
from dsko.common.params import AtomParameters, DftbAtomsParameters

OUTPUTS_DIR = Path.cwd() / 'outputs'


def test_init():
    # Test initialization with default values
    params = AtomParameters.from_args(
        element='C', density_confinement=None, wf_confinement=None, hubbardus=1.0, eigenvalues=2.0
    )
    assert params.element == 'C'
    assert params.wf_confinement == {'2s': QuadraticConfinement(r0=1.43619), '2p': QuadraticConfinement(r0=1.436191)}
    assert params.density_confinement == QuadraticConfinement(r0=5 * 1.436191)
    assert params.hubbardus == {'2s': 1.0, '2p': 1.0}
    assert params.eigenvalues == {'2s': 2.0, '2p': 2.0}
    assert params.config == '[He] 2s2 2p2'
    assert params.valences == ['2s', '2p']
    assert params.el_configuration == {'1s': 2, '2s': 2, '2p': 2}

    # Test initialization with custom values
    density_confinement = PowerConfinement(r0=1.0, s=2.0)
    wf_confinement = {'2s': PowerConfinement(r0=2.0, s=3.0), '2p': PowerConfinement(r0=2.0, s=3.0)}
    hubbardus = {'2s': 1.0, '2p': 2.0}
    eigenvalues = {'2s': 3.0, '2p': 4.0}
    config = '[He] 2s2 2p3'
    valences = ['2s', '2p']
    el_configuration = {'1s': 2, '2s': 2, '2p': 3}
    params = AtomParameters.from_args(
        element='N',
        density_confinement=density_confinement,
        wf_confinement=wf_confinement,
        hubbardus=hubbardus,
        eigenvalues=eigenvalues,
        config=config,
        valences=valences,
        el_configuration=el_configuration,
    )
    assert params.element == 'N'
    assert params.density_confinement == density_confinement
    assert params.wf_confinement == wf_confinement
    assert params.hubbardus == hubbardus
    assert params.eigenvalues == eigenvalues
    assert params.config == config
    assert params.valences == valences
    assert params.el_configuration == el_configuration


def test_shell_resolved():
    params = AtomParameters.from_args(
        element='C', density_confinement=None, wf_confinement=None, hubbardus=1.0, eigenvalues=2.0
    )
    assert not params.shell_resolved
    params.wf_confinement['2s'] = QuadraticConfinement(r0=2.0)
    assert params.shell_resolved


def test_to_dict():
    # Test saving to dictionary
    el = 'C'
    params = AtomParameters.from_args(el, None, None, 0.0, 0.0)
    params_dict = params.to_dict()
    params = AtomParameters.from_dict(params_dict)


def test_N_val_electrons():
    atom_params = AtomParameters.from_args(element='O', el_configuration={'2s': 2, '2p': 4}, valences=['2s', '2p'])
    result = atom_params.N_val_electrons
    assert result == 6

    atom_params = AtomParameters.from_args(element='C', el_configuration={'2s': 2, '2p': 2}, valences=['2s', '2p'])
    result = atom_params.N_val_electrons
    assert result == 4

    atom_params = AtomParameters.from_args(element='H', el_configuration={'1s': 1}, valences=['1s'])
    result = atom_params.N_val_electrons
    assert result == 1


def test_unconventional_valences():
    params = AtomParameters.from_args('Si', el_configuration={'3s': 2, '3p': 2, '3d': 0}, valences=['3s', '3p', '3d'])
    assert params.valences == ['3s', '3p', '3d']
    assert params.el_configuration == {'3s': 2, '3p': 2, '3d': 0}
    assert params.max_am == 'd'
    assert params.N_val_electrons == 4


def test_max_am():
    # Test maximum angular momentum for different configurations
    params = AtomParameters.from_args('C', None, None, 0.0, 0.0, '[He] 2s2 2p2')
    assert params.max_am == 'p'

    params = AtomParameters.from_args('N', None, None, 0.0, 0.0, '[He] 2s2 2p3')
    assert params.max_am == 'p'

    params = AtomParameters.from_args('O', None, None, 0.0, 0.0, '[He] 2s2 2p4')
    assert params.max_am == 'p'


def test_default_initialization():
    params = AtomParameters.from_args(element='C')
    assert params.element == 'C'
    assert params.config == '[He] 2s2 2p2'
    assert params.valences == ['2s', '2p']
    assert params.el_configuration == {'1s': 2, '2s': 2, '2p': 2}
    assert isinstance(params.wf_confinement['2s'], QuadraticConfinement)
    assert isinstance(params.wf_confinement['2p'], QuadraticConfinement)
    assert isinstance(params.density_confinement, QuadraticConfinement)


def test_custom_initialization():
    density_confinement = PowerConfinement(r0=1.0, s=2.0)
    wf_confinement = {'s': PowerConfinement(r0=2.0, s=3.0), '2p': PowerConfinement(r0=2.0, s=3.0)}
    hubbardus = {'s': 1.0, '2p': 2.0}
    eigenvalues = {'s': 3.0, '2p': 4.0}
    config = '[He] 2s2 2p3'
    valences = ['2s', '2p']
    el_configuration = {'1s': 2, '2s': 2, '2p': 3}
    params = AtomParameters.from_args(
        element='N',
        density_confinement=density_confinement,
        wf_confinement=wf_confinement,
        hubbardus=hubbardus,
        eigenvalues=eigenvalues,
        config=config,
        valences=valences,
        el_configuration=el_configuration,
    )
    assert params.element == 'N'
    assert params.density_confinement == density_confinement
    assert params.wf_confinement == wf_confinement
    assert params.hubbardus == hubbardus
    assert params.eigenvalues == eigenvalues
    assert params.config == config
    assert params.valences == valences
    assert params.el_configuration == el_configuration


def test_invalid_vo():
    with pytest.raises(AssertionError):
        AtomParameters.from_args(element='C', wf_confinement={'2x': PowerConfinement(r0=1.0, s=2.0)})


def test_missing_valences_orbital():
    with pytest.raises(AssertionError):
        AtomParameters.from_args(element='C', valences=['2s', '2d'])


def test_invalid_valences():
    with pytest.raises(AssertionError):
        AtomParameters.from_args(element='C', valences=['2s', '2x'])


def test_extended_valences():
    atom_params = AtomParameters.from_args(element='C', valences=['2s', '2p', '2d'])
    assert atom_params.valences == ['2s', '2p', '2d']


def test_invalid_vo_wf_confinement():
    with pytest.raises(AssertionError):
        AtomParameters.from_args(element='C', wf_confinement={'2d': 'invalid_confinement'})


def test_invalid_element():
    with pytest.raises(AssertionError):
        AtomParameters.from_args(element='Xx')


def test_invalid_wf_confinement():
    with pytest.raises(AssertionError):
        AtomParameters.from_args(element='C', wf_confinement={'2s': 'invalid_confinement'})


def test_invalid_density_confinement():
    with pytest.raises(KeyError):
        AtomParameters.from_args(element='C', density_confinement='invalid_confinement')


def test_invalid_hubbardus():
    with pytest.raises(AssertionError):
        AtomParameters.from_args(element='C', hubbardus={'2x': 1.0})


def test_invalid_eigenvalues():
    with pytest.raises(AssertionError):
        AtomParameters.from_args(element='C', eigenvalues={'2x': 2.0})


class TestDftbAtomsParameters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outdir = OUTPUTS_DIR / 'dftb_atoms_params'
        cls.outdir.mkdir(exist_ok=True, parents=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.outdir, ignore_errors=True)

    def setUp(self):
        self.params = DftbAtomsParameters()

    def test_add_atom_parameters_dict(self):
        self.params.add({'element': 'H'})
        self.assertIn('H', self.params.all_elements)
        self.assertEqual(self.params['H'], AtomParameters.from_args(element='H'))

    def test_add_atom_parameters_object(self):
        self.params.add(AtomParameters.from_args(element='He'))
        self.assertIn('He', self.params.all_elements)
        self.assertEqual(self.params['He'], AtomParameters.from_args(element='He'))

    def test_add_invalid_params(self):
        with self.assertRaises(ValueError):
            self.params.add('invalid_params')

    def test_iter(self):
        self.params.add(AtomParameters.from_args(element='C'))
        self.params.add(AtomParameters.from_args(element='O'))
        for element, params in self.params:
            self.assertIn(element, ['C', 'O'])
            self.assertIsInstance(params, AtomParameters)

    def test_getitem(self):
        self.params.add(AtomParameters.from_args(element='C'))
        self.assertEqual(self.params['C'], AtomParameters.from_args(element='C'))

    def test_all_elements(self):
        self.params.add(AtomParameters.from_args(element='O'))
        self.params.add(AtomParameters.from_args(element='N'))
        self.assertEqual(self.params.all_elements, ['O', 'N'])

    def test_to_dict_from_dict(self):
        atom_params_O = AtomParameters.from_args(element='O', wf_confinement=PowerConfinement(r0=7.0, s=7.0))
        atom_params_N = AtomParameters.from_args(element='N', wf_confinement=PowerConfinement(r0=9.0, s=9.0))
        ref_params = DftbAtomsParameters()
        ref_params.add(atom_params_O)
        ref_params.add(atom_params_N)
        res_dict = ref_params.to_dict()

        f_name: Path = self.outdir / 'N_O.json'
        with open(f_name, 'w') as fp:
            json.dump(res_dict, fp)

        with open(f_name) as fp:
            expected_dict = json.load(fp)
        self.assertEqual(res_dict.keys(), expected_dict.keys())
        for atom_symbol in res_dict:
            self.assertEqual(res_dict[atom_symbol], expected_dict[atom_symbol])

        new_params = DftbAtomsParameters.from_dict(expected_dict)
        self.assertEqual(new_params['O'], atom_params_O)
        self.assertEqual(new_params['N'], atom_params_N)

    def test_eq(self):
        atom_params1 = AtomParameters.from_args(element='O', wf_confinement=PowerConfinement(r0=7.0, s=8.0))
        atom_params2 = AtomParameters.from_args(element='N', wf_confinement=PowerConfinement(r0=9.0, s=10.0))
        self.params.add(atom_params1)
        self.params.add(atom_params2)

        other_params = DftbAtomsParameters()
        other_params.add(atom_params1)
        other_params.add(atom_params2)
        self.assertEqual(self.params, other_params)

        atom_params3 = AtomParameters.from_args(element='C', wf_confinement=PowerConfinement(r0=11.0, s=12.0))
        other_params.add(atom_params3)
        self.assertNotEqual(self.params, other_params)
