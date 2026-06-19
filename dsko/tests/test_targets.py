import unittest

from dsko.common.confinements import PowerConfinement, WoodsSaxonConfinement
from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.common.targets import Targets, Weights


class TestTargetsInit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.valences = {'O': ['2s', '2p'], 'Zn': ['4s', '4p']}
        return super().setUpClass()

    def test_invalid_valences(self):
        with self.assertRaises(ValueError):
            Targets({'U': {'Zn': ['4s', '4p']}}, valences={'H': ['1s']})

    def test_simple_U_and_E(self):
        targets = {'U': ['Zn'], 'E': ['Zn']}
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)
        self.assertIsNone(targets._wf_conf)
        self.assertIsNone(targets._dens_conf)
        self.assertIsNotNone(targets._hubbardus)
        self.assertIsNotNone(targets._eigenvalues)

        self.assertIn('Zn', targets._hubbardus)
        self.assertNotIn('O', targets._hubbardus)
        self.assertIn('Zn', targets._eigenvalues)
        self.assertNotIn('O', targets._eigenvalues)
        self.assertEqual(targets._hubbardus['Zn'], self.valences['Zn'])
        self.assertEqual(targets._eigenvalues['Zn'], self.valences['Zn'])

    def test_invalid_element_U_and_E(self):
        targets = {'U': ['H'], 'E': ['H']}
        with self.assertRaises(ValueError):
            Targets(targets, valences=self.valences)

    def test_invalid_orbital_U(self):
        targets = {'U': {'Zn': ['4s', '4p', '3d']}}
        with self.assertRaises(ValueError):
            Targets(targets, valences=self.valences)

    def test_complex_U_and_E(self):
        targets = {'U': {'Zn': ['4s', '4p']}, 'E': {'Zn': ['4s', '4p']}}
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)
        self.assertIsNone(targets._wf_conf)
        self.assertIsNone(targets._dens_conf)
        self.assertIsNotNone(targets._hubbardus)
        self.assertIsNotNone(targets._eigenvalues)

        self.assertIn('Zn', targets._hubbardus)
        self.assertNotIn('O', targets._hubbardus)
        self.assertIn('Zn', targets._eigenvalues)
        self.assertNotIn('O', targets._eigenvalues)

        self.assertEqual(targets._hubbardus['Zn'], self.valences['Zn'])
        self.assertEqual(targets._eigenvalues['Zn'], self.valences['Zn'])

    def test_simple_dens_conf(self):
        targets = {'dens_conf': 'ws'}
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)
        self.assertIsNone(targets._wf_conf)
        self.assertIsNotNone(targets._dens_conf)
        self.assertIsNone(targets._hubbardus)
        self.assertIsNone(targets._eigenvalues)

        for el in self.valences:
            self.assertIn(el, targets._dens_conf)
            self.assertEqual(targets._dens_conf[el].__name__, WoodsSaxonConfinement.__name__)

    def test_complex_dens_conf(self):
        targets = {'dens_conf': {'Zn': 'ws'}}
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)
        self.assertIsNone(targets._wf_conf)
        self.assertIsNotNone(targets._dens_conf)
        self.assertIsNone(targets._hubbardus)
        self.assertIsNone(targets._eigenvalues)

        self.assertIn('Zn', targets._dens_conf)
        self.assertNotIn('O', targets._dens_conf)
        self.assertEqual(targets._dens_conf['Zn'].__name__, WoodsSaxonConfinement.__name__)
        self.assertNotIn('O', targets._dens_conf)

    def test_invalid_element_dens_conf(self):
        targets = {'dens_conf': {'H': 'ws'}}
        with self.assertRaises(ValueError):
            Targets(targets, valences=self.valences)

    def test_simple_shell_resolved(self):
        targets = {
            'wf_conf': {'shell_resolved': True, 'O': 'ws', 'Zn': 'ws'},
        }
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)
        self.assertIsNotNone(targets._wf_conf)
        self.assertIsNone(targets._dens_conf)
        self.assertIsNone(targets._hubbardus)
        self.assertIsNone(targets._eigenvalues)

        self.assertIn('O', targets._wf_conf)
        self.assertIn('Zn', targets._wf_conf)
        self.assertTrue(targets.shell_resolved('O'))
        self.assertTrue(targets.shell_resolved('Zn'))

    def test_simple_no_shell_resolved(self):
        targets = {
            'wf_conf': {'shell_resolved': False, 'O': 'ws', 'Zn': 'ws'},
        }
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)
        self.assertIsNotNone(targets._wf_conf)
        self.assertIsNone(targets._dens_conf)
        self.assertIsNone(targets._hubbardus)
        self.assertIsNone(targets._eigenvalues)

        self.assertIn('O', targets._wf_conf)
        self.assertIn('Zn', targets._wf_conf)
        self.assertFalse(targets.shell_resolved('O'))
        self.assertFalse(targets.shell_resolved('Zn'))

    def test_full_shell_resolved(self):
        targets = {
            'wf_conf': {'shell_resolved': True, 'O': {'2s': 'ws', '2p': 'ws'}, 'Zn': {'4s': 'ws', '4p': 'ws'}},
            'dens_conf': {'Zn': 'ws'},
            'U': ['Zn'],
            'E': ['Zn'],
        }
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)
        self.assertIsNotNone(targets._wf_conf)
        self.assertIsNotNone(targets._dens_conf)
        self.assertIsNotNone(targets._hubbardus)
        self.assertIsNotNone(targets._eigenvalues)

    def test_simplest(self):
        targets = {'wf_conf': 'ws', 'dens_conf': 'ws', 'U': {'Zn': ['4s', '4p']}, 'E': {'Zn': ['4s', '4p']}}
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)
        self.assertIsNotNone(targets._wf_conf)
        self.assertIsNotNone(targets._dens_conf)
        self.assertIsNotNone(targets._hubbardus)
        self.assertIsNotNone(targets._eigenvalues)

        self.assertEqual(list(targets._wf_conf.keys()), list(self.valences.keys()))
        for el, orbitals in self.valences.items():
            self.assertEqual(list(targets._wf_conf[el].keys()), orbitals)
            self.assertFalse(targets.shell_resolved(el))

        self.assertEqual(list(targets._dens_conf.keys()), list(self.valences.keys()))

        for el, orbitals in targets._hubbardus.items():
            self.assertIn(el, targets._hubbardus)
            self.assertEqual(orbitals, self.valences[el])

        for el, orbitals in targets._eigenvalues.items():
            self.assertIn(el, targets._eigenvalues)
            self.assertEqual(orbitals, self.valences[el])

    def test_various_elements(self):
        targets = {'wf_conf': {'O': 'ws', 'Zn': 'ws'}, 'dens_conf': {'Zn': 'ws'}, 'U': ['Zn'], 'E': ['Zn']}
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)
        self.assertIsNotNone(targets._wf_conf)
        self.assertIsNotNone(targets._dens_conf)
        self.assertIsNotNone(targets._hubbardus)
        self.assertIsNotNone(targets._eigenvalues)

        self.assertEqual(list(targets._wf_conf.keys()), list(self.valences.keys()))
        for el, orbitals in self.valences.items():
            self.assertEqual(list(targets._wf_conf[el].keys()), orbitals)
            self.assertFalse(targets.shell_resolved(el))

        self.assertEqual(list(targets._dens_conf.keys()), ['Zn'])

        self.assertEqual(list(targets._hubbardus.keys()), ['Zn'])
        for el, orbitals in targets._hubbardus.items():
            self.assertIn(el, self.valences)
            self.assertEqual(orbitals, self.valences[el])

        self.assertEqual(list(targets._eigenvalues.keys()), ['Zn'])
        for el, orbitals in targets._eigenvalues.items():
            self.assertIn(el, self.valences)
            self.assertEqual(orbitals, self.valences[el])

    def test_shell_resolved_no_orbitals(self):
        targets = {'wf_conf': {'shell_resolved': True}, 'dens_conf': {'Zn': 'ws'}, 'U': ['Zn'], 'E': ['Zn']}
        with self.assertRaises(ValueError):
            Targets(targets, valences=self.valences)

    def test_shell_resolved_some_orbitals(self):
        targets = {
            'wf_conf': {'shell_resolved': True, 'O': {'2s': 'ws'}, 'Zn': 'ws'},
            'dens_conf': {'Zn': 'ws'},
            'U': {'Zn': ['4s', '4p']},
            'E': {'Zn': ['4s', '4p']},
        }
        with self.assertRaises(ValueError):
            Targets(targets, valences=self.valences)

    def test_shell_resolved_some_orbitals_2atoms(self):
        new_valences = self.valences.copy()
        new_valences.update({'Zn': ['4s', '4p', '3d']})
        targets = {
            'wf_conf': {'shell_resolved': True, 'O': {'2p': 'ws'}, 'Zn': {'4s': 'ws', '4p': 'ws'}},
            'dens_conf': {'Zn': 'ws'},
            'U': ['Zn'],
            'E': ['Zn'],
        }
        with self.assertRaises(ValueError):
            Targets(targets, valences=new_valences)

    def test_invalid_element(self):
        targets = {
            'wf_conf': {'shell_resolved': True, 'H': {'2p': 'ws'}, 'Zn': {'4s': 'ws', '4p': 'ws'}},
            'dens_conf': {'Zn': 'ws'},
            'U': {'Zn': ['4s', '4p']},
            'E': {'Zn': ['4s', '4p']},
        }
        with self.assertRaises(ValueError):
            Targets(targets, valences=self.valences)

    def test_init_with_invalid_target(self):
        with self.assertRaises(ValueError):
            Targets({'invalid_target': 1}, valences=self.valences)

    def test_full_init(self):
        targets: dict = {
            'wf_conf': {'shell_resolved': False, 'O': {'2p': 'ws'}, 'Zn': {'4s': 'ws', '4p': 'ws'}},
            'dens_conf': {'Zn': 'ws'},
            'U': {'Zn': ['4s', '4p']},
            'E': {'Zn': ['4s', '4p']},
        }
        targets = Targets(targets, valences=self.valences)
        self.assertIsInstance(targets, Targets)


class TestTargetsMethods(unittest.TestCase):
    def setUp(self):
        self.valences = {'O': ['2s', '2p'], 'Zn': ['4s', '4p']}
        targets = {
            'wf_conf': {'shell_resolved': True, 'O': {'2s': 'ws', '2p': 'ws'}, 'Zn': {'4s': 'ws', '4p': 'ws'}},
            'dens_conf': {'Zn': 'ws'},
            'U': {'O': ['2s', '2p']},
            'E': ['Zn'],
        }

        self.targets = Targets(targets, valences=self.valences)

    def test_elements(self):
        for el in ['Zn', 'O']:
            self.assertIn(el, self.targets.elements)

    def test_is_wf_conf_with_invalid_element(self):
        self.assertIsNone(self.targets.wf_conf('H'))

    def test_is_dens_conf_with_invalid_element(self):
        self.assertFalse(self.targets.dens_conf('H'))

    def test_is_U_with_invalid_element(self):
        self.assertIsNone(self.targets.hubbardus('H'))

    def test_is_E_with_invalid_element(self):
        self.assertIsNone(self.targets.eigenvalues('H'))


class TestTargetsParams(unittest.TestCase):
    def setUp(self):
        self.valences = {'O': ['2s', '2p'], 'Zn': ['4s', '4p']}
        targets = {
            'wf_conf': {'shell_resolved': True, 'O': {'2s': 'ws', '2p': 'ws'}, 'Zn': {'4s': 'ws', '4p': 'ws'}},
            'dens_conf': {'Zn': 'ws'},
            'U': {'Zn': ['4s', '4p']},
            'E': ['Zn', 'O'],
        }
        self.targets = Targets(targets, valences=self.valences)

    def test_params_names_O(self):
        element = 'O'
        expected_params = [
            'r0_wf_O_2s',
            'a_wf_O_2s',
            'W_wf_O_2s',
            'r0_wf_O_2p',
            'a_wf_O_2p',
            'W_wf_O_2p',
            'E_2s_O',
            'E_2p_O',
        ]
        params_names = self.targets.params_names(element)
        self.assertEqual(len(params_names), len(expected_params))
        for param in expected_params:
            self.assertIn(param, params_names)
        self.assertEqual(params_names, expected_params)

    def test_params_names_Zn(self):
        element = 'Zn'
        expected_params = [
            'r0_wf_Zn_4s',
            'a_wf_Zn_4s',
            'W_wf_Zn_4s',
            'r0_wf_Zn_4p',
            'a_wf_Zn_4p',
            'W_wf_Zn_4p',
            'r0_dens_Zn',
            'a_dens_Zn',
            'W_dens_Zn',
            'U_4s_Zn',
            'U_4p_Zn',
            'E_4s_Zn',
            'E_4p_Zn',
        ]

        params_names = self.targets.params_names(element)
        self.assertEqual(len(params_names), len(expected_params))
        for param in expected_params:
            self.assertIn(param, params_names)
        self.assertEqual(self.targets.params_names(element), expected_params)

    def test_params_values_O(self):
        atom_params = AtomParameters.from_args(
            element='O',
            wf_confinement=WoodsSaxonConfinement(r0=1.0, a=2.0),
            density_confinement=WoodsSaxonConfinement(r0=0.5, a=1.0),
            hubbardus={'2s': 3.0, '2p': 4.0},
            eigenvalues={'2s': 5.0, '2p': 6.0},
        )
        expected_values = [1.0, 2.0, 100, 1.0, 2.0, 100, 5.0, 6.0]
        params_values = self.targets.params_values(atom_params)
        self.assertEqual(len(params_values), len(expected_values))
        self.assertEqual(params_values, expected_values)

    def test_params_names_wrong_conf_type(self):
        element = 'Zn'
        expected_params = [
            'r0_wf_Zn_4s',
            'a_wf_Zn_4s',
            'W_wf_Zn_4s',
            'r0_wf_Zn_4p',
            'a_wf_Zn_4p',
            'W_wf_Zn_4p',
            'r0_dens_Zn',
            'a_dens_Zn',
            'W_dens_Zn',
            'U_4s_Zn',
            'U_4p_Zn',
            'E_4s_Zn',
            'E_4p_Zn',
        ]

        params_names = self.targets.params_names(element)
        self.assertEqual(len(params_names), len(expected_params))
        for param in expected_params:
            self.assertIn(param, params_names)
        self.assertEqual(self.targets.params_names(element), expected_params)

        atom_params = AtomParameters.from_args(
            element='O',
            wf_confinement=PowerConfinement(r0=1.0, s=2.0),
            density_confinement=PowerConfinement(r0=0.5, s=1.0),
            hubbardus={'2s': 3.0, '2p': 4.0},
            eigenvalues={'2s': 5.0, '2p': 6.0},
        )
        with self.assertRaises(AssertionError):
            self.targets.params_values(atom_params)

    def test_params_values_Zn(self):
        atom_params = AtomParameters.from_args(
            element='Zn',
            valences=['4s', '4p'],
            wf_confinement=WoodsSaxonConfinement(r0=1.0, a=2.0),
            density_confinement=WoodsSaxonConfinement(r0=0.5, a=1.0),
            hubbardus={'4s': 3.0, '4p': 4.0},
            eigenvalues={'4s': 5.0, '4p': 6.0},
        )
        expected_values = [1.0, 2.0, 100, 1.0, 2.0, 100, 0.5, 1.0, 100, 3.0, 4.0, 5.0, 6.0]
        params_values = self.targets.params_values(atom_params)
        self.assertEqual(len(params_values), len(expected_values))
        self.assertEqual(params_values, expected_values)

    def test_diff_params(self):
        targets_input = {'wf_conf': {'O': 'ws'}}
        targets = Targets(targets_input, valences=self.valences)
        p1 = DftbAtomsParameters(
            [
                AtomParameters.from_args(
                    element='O',
                    wf_confinement=PowerConfinement(r0=2.8, s=2.3),
                    density_confinement=PowerConfinement(r0=15.5, s=12.4),
                    hubbardus={'2s': 5.0, '2p': 5.0},
                    eigenvalues={'2s': 5.0, '2p': 5.0},
                ),
                AtomParameters.from_args(element='Zn'),
            ]
        )

        p2 = DftbAtomsParameters(
            [
                AtomParameters.from_args(
                    element='O',
                    wf_confinement=PowerConfinement(r0=2.5, s=2.0),
                    density_confinement=PowerConfinement(r0=14.0, s=11.0),
                    hubbardus={'2s': 4.0, '2p': 4.0},
                    eigenvalues={'2s': 4.0, '2p': 4.0},
                ),
                AtomParameters.from_args(element='Zn'),
            ]
        )

        weights = Weights.default_weights(['O', 'Zn'])
        weights.update({'wf_conf': {'O': 1.0}})

        result: float = targets.diff_params(p1, p2, weights)
        # quadratic difference of wf_conf_O for 2s and 2p orbitals, both r0 and s
        # Here we have only difference for wf_conf (see targets) thus divide to 2 (2s and 2p orbitals)
        expected_result: float = (1.0 * ((2.8 - 2.5) ** 2 + (2.8 - 2.5) ** 2 + (2.3 - 2.0) ** 2 + (2.3 - 2.0) ** 2)) / 2

        self.assertAlmostEqual(result, expected_result, places=4)


class TestWeights(unittest.TestCase):
    def setUp(self):
        self.elements = ['O', 'Zn']
        self.weights_data = {
            'wf_conf': {'O': 1.0, 'Zn': 0.5},
            'dens_conf': {'O': 0.8, 'Zn': 0.3},
            'U': {'O': 0.7, 'Zn': 0.2},
            'E': {'O': 0.6, 'Zn': 0.1},
        }
        weights = Weights.default_weights(self.elements)
        weights.update(self.weights_data)
        self.weights = weights

    def test_default_weights(self):
        default_weights: Weights = Weights.default_weights(self.elements)
        for el in self.elements:
            self.assertEqual(default_weights.wf_conf(el), 0.0)
            self.assertEqual(default_weights.dens_conf(el), 0.0)
            self.assertEqual(default_weights.U(el), 0.0)
            self.assertEqual(default_weights.E(el), 0.0)

    def test_weights_initialization(self):
        for target, el_weights in self.weights_data.items():
            for el, value in el_weights.items():
                self.assertEqual(self.weights._weights[target][el], value)

    def test_update_weights(self):
        new_weights = {
            'wf_conf': {'O': 0.9},
            'dens_conf': {'Zn': 0.4},
        }
        self.weights.update(new_weights)
        self.assertEqual(self.weights._weights['wf_conf']['O'], 0.9)
        self.assertEqual(self.weights._weights['dens_conf']['Zn'], 0.4)

    def test_wf_conf(self):
        self.assertEqual(self.weights.wf_conf('O'), 1.0)
        self.assertEqual(self.weights.wf_conf('Zn'), 0.5)
        with self.assertRaises(ValueError):
            self.weights.wf_conf('H')

    def test_dens_conf(self):
        self.assertEqual(self.weights.dens_conf('O'), 0.8)
        self.assertEqual(self.weights.dens_conf('Zn'), 0.3)
        with self.assertRaises(ValueError):
            self.weights.dens_conf('H')

    def test_U(self):
        self.assertEqual(self.weights.U('O'), 0.7)
        self.assertEqual(self.weights.U('Zn'), 0.2)
        with self.assertRaises(ValueError):
            self.weights.U('H')

    def test_E(self):
        self.assertEqual(self.weights.E('O'), 0.6)
        self.assertEqual(self.weights.E('Zn'), 0.1)
        with self.assertRaises(ValueError):
            self.weights.E('H')


if __name__ == '__main__':
    unittest.main()
