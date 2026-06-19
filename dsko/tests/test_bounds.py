import json
import unittest
from pathlib import Path

import numpy as np

from dsko.common.atomic_data import atomic_data
from dsko.common.bounds import Bounds
from dsko.common.confinements import Confinement
from dsko.common.params import DftbAtomsParameters
from dsko.common.targets import Targets

INPUTS_DIR = Path(__file__).parent / "inputs"


class TestBounds_Inputs(unittest.TestCase):
    def setUp(self):
        self.elements = ['Ni', 'O']
        self.bounds_params = {
            "wf_conf": {
                "Ni": {"r0": [2.6, 3.2], "a": [5, 8]},
                # Here is the error
                "O": {"r0": [1.2, 3.0], "a": [5, 12]},
            },
            "dens_conf": {
                'Ni': {'r0': [2.6, 3.2], 's': [5, 8]},
            },
        }
        self.target_params = {
            "targets": {'wf_conf': {'Ni': 'ws', 'O': 'ws'}, 'dens_conf': {'Ni': 'ws'}},
            "valences": {'Ni': ['3d', '4s', '4p'], 'O': ['2s', '2p']},
        }
        self.targets = Targets(**self.target_params)

    def test_inputs_wrong_shell(self):
        bounds = self.bounds_params.copy()
        bounds['wf_conf']['Ni'] = {
            "3d": {"r0": [2.6, 3.2], "a": [5, 8]},
            "4s": {"r0": [2.5, 3.5], "a": [3, 7]},
            "4p": {"r0": [3, 3.6], "a": [10, 12.5]},
        }

        with self.assertRaises(ValueError):
            bounds = Bounds(targets=self.targets, **bounds)

    def test_parse_E_bounds(self):
        el = 'O'  # for simplicity
        target_params = self.target_params.copy()
        target_params['targets']['E'] = [el]
        targets = Targets(**target_params)
        bounds = self.bounds_params.copy()
        bounds['E'] = {el: {'2s': (0.1, 0.2), '2p': (0.3, 0.4)}}
        bounds = Bounds(targets=targets, **bounds)
        self.assertEqual(bounds.eigenvalues(el, '2s'), (0.1, 0.2))
        self.assertEqual(bounds.eigenvalues(el, '2p'), (0.3, 0.4))

        with self.assertRaises(ValueError):
            bounds.eigenvalues('H', '1s')

        with self.assertRaises(ValueError):
            bounds.eigenvalues(el, '3d')

    def test_parse_U_bounds(self):
        el = 'O'  # for simplicity
        target_params = self.target_params.copy()
        target_params['targets']['U'] = [el]
        targets = Targets(**target_params)
        bounds = self.bounds_params.copy()
        bounds['U'] = {el: {'2s': (0.1, 0.2), '2p': (0.3, 0.4)}}
        bounds = Bounds(targets=targets, **bounds)
        self.assertEqual(bounds.hubbardus(el, '2s'), (0.1, 0.2))
        self.assertEqual(bounds.hubbardus(el, '2p'), (0.3, 0.4))

        with self.assertRaises(ValueError):
            bounds.hubbardus('H', '1s')

        with self.assertRaises(ValueError):
            bounds.hubbardus(el, '3d')

    def test_default_bounds(self):
        bounds = Bounds(targets=self.targets)
        ref_bounds = {'r0': (2.1089343564340117, 2.57758643564157), 'a': (27, 33), 'W': (360, 440)}
        self.assertEqual(ref_bounds.keys(), bounds.wf('Ni').keys())
        for key, ref in ref_bounds.items():
            self.assertTrue(np.allclose(bounds.wf('Ni')[key], ref))

    def test_inputs_wrong_element(self):
        bounds = self.bounds_params.copy()
        bounds['wf_conf']['H'] = {'r0': [1.2, 3.0], 's': [5, 12]}
        with self.assertRaises(ValueError):
            bounds = Bounds(targets=self.targets, **bounds)

    def test_wrong_wf_bounds(self):
        bounds = self.bounds_params.copy()
        bounds['wf_conf']['Ni']['r0'] = [2.6, 3.2, 4.0]
        with self.assertRaises(ValueError):
            bounds = Bounds(targets=self.targets, **bounds)

    def test_wrong_dens_bounds(self):
        bounds = self.bounds_params.copy()
        bounds['dens_conf']['Ni']['r0'] = [2.6, 3.2, 4.0]
        with self.assertRaises(ValueError):
            bounds = Bounds(targets=self.targets, **bounds)


class Test_Li_not_shell_resolved(unittest.TestCase):
    def test_init(self):
        targets = {'wf_conf': {'shell_resolved': False, 'Li': 'ws'}, 'dens_conf': 'ws'}

        bounds = {
            "wf_conf": {
                "Li": {"r0": [3.5, 7.5], "a": [5.0, 500.0]},
            },
            "dens_conf": {
                "Li": {"r0": [25.0, 40.0], "a": [5.0, 500.0]},
            },
        }
        targets = Targets(targets, valences={'Li': ['2s']})
        bounds = Bounds(targets=targets, **bounds)
        Li_wf_bounds: dict[str, tuple[float, float]] = bounds.wf('Li')
        self.assertIn('r0', Li_wf_bounds)
        self.assertIn('a', Li_wf_bounds)
        self.assertIn('W', Li_wf_bounds)
        self.assertEqual(list(Li_wf_bounds.keys()), ['r0', 'a', 'W'])
        self.assertTrue(np.allclose(Li_wf_bounds['r0'], (3.5, 7.5)))
        self.assertTrue(np.allclose(Li_wf_bounds['a'], (5, 500)))
        self.assertTrue(np.allclose(Li_wf_bounds['W'], (360, 440)))

        Li_wf_2s_bounds = bounds.wf('Li', '2s')
        self.assertEqual(Li_wf_2s_bounds.keys(), Li_wf_bounds.keys())
        self.assertTrue(np.allclose(Li_wf_2s_bounds['r0'], (3.5, 7.5)))
        self.assertTrue(np.allclose(Li_wf_2s_bounds['a'], (5, 500)))
        self.assertTrue(np.allclose(Li_wf_2s_bounds['W'], (360, 440)))


class TestBounds_NiO(unittest.TestCase):
    def setUp(self):
        targets = {'wf_conf': {'shell_resolved': True, 'Ni': 'power', 'O': 'power'}, 'dens_conf': {'Ni': 'power'}}
        targets = Targets(targets=targets, valences={'Ni': ['3d', '4s', '4p'], 'O': ['2s', '2p']})
        self.elements = ['Ni', 'O']

        bounds = {
            "wf_conf": {
                "Ni": {
                    "3d": {"r0": [2.6, 3.2], "s": [5, 8]},
                    "4s": {"r0": [2.5, 3.5], "s": [3, 7]},
                    "4p": {"r0": [3, 3.6], "s": [10, 12.5]},
                },
                "O": {"2s": {"r0": [1.2, 3.0], "s": [5, 12]}, "2p": {"r0": [1.2, 3.0], "s": [5, 12]}},
            }
        }
        self.bounds = Bounds(targets=targets, **bounds)

    def test_all_orbitals_bounds(self):
        for el in self.elements:
            val_orbs = atomic_data[el]['valence_orbitals']
            for vo in val_orbs:
                wf_bounds = self.bounds.wf(el, vo)
                # BEGIN: Test wf bounds
                (min_r_wf, max_r_wf), (min_s_wf, max_s_wf) = wf_bounds['r0'], wf_bounds['s']
                self.assertGreaterEqual(min_r_wf, 0)
                self.assertLessEqual(max_r_wf, 15)
                self.assertGreaterEqual(min_s_wf, 0)
                self.assertLessEqual(max_s_wf, 20)
                # END: Test wf bounds

    def test_density_bounds_element(self):
        el = 'Ni'
        dens_bounds = self.bounds.dens(el)
        (min_r_dens, max_r_dens), (min_s_dens, max_s_dens) = dens_bounds['r0'], dens_bounds['s']
        # BEGIN: Test dens bounds
        self.assertGreaterEqual(min_r_dens, 0)
        self.assertLessEqual(max_r_dens, 15)
        self.assertGreaterEqual(min_s_dens, 0)
        self.assertLessEqual(max_s_dens, 20)
        # END: Test dens bounds

    def test_density_bounds_wrong_element(self):
        el = 'H'
        with self.assertRaises(ValueError):
            self.bounds.dens(el)

    def test_wrong_orbital(self):
        with self.assertRaises(ValueError):
            self.bounds.wf('Ni', 'f')

    def test_wrong_element(self):
        el = 'H'
        orb = 's'
        with self.assertRaises(ValueError):
            self.bounds.wf(el, orb)
        with self.assertRaises(ValueError):
            self.bounds.dens(el)


class TestBounds_O(unittest.TestCase):
    def setUp(self):
        bounds = {"wf_conf": {"O": {"r0": [1.2, 3.0], "s": [5, 12]}}}
        self.O_orbitals = ['2s', '2p', '3d']
        targets = Targets(targets={'wf_conf': {'O': 'power'}}, valences={'O': self.O_orbitals})
        self.bounds = Bounds(targets=targets, **bounds)

    def test_all_orbitals_bounds(self):
        el = 'O'
        for vo in self.O_orbitals:
            wf_bounds = self.bounds.wf(el, vo)
            (min_r_wf, max_r_wf), (min_s_wf, max_s_wf) = wf_bounds['r0'], wf_bounds['s']
            self.assertGreaterEqual(min_r_wf, 0)
            self.assertLessEqual(max_r_wf, 15)
            self.assertGreaterEqual(min_s_wf, 0)
            self.assertLessEqual(max_s_wf, 20)


class TestBounds_Ni(unittest.TestCase):
    def setUp(self):
        self.elements = ['Ni', 'O']

        bounds = {
            "wf_conf": {
                "Ni": {
                    "3d": {"r0": [2.6, 3.2], "s": [5, 8]},
                    "4s": {"r0": [2.5, 3.5], "s": [3, 7]},
                    "4p": {"r0": [3, 3.6], "s": [10, 12.5]},
                }
            }
        }
        targets = {'wf_conf': {'shell_resolved': True, 'Ni': 'power', 'O': 'power'}}
        targets = Targets(targets=targets, valences={'Ni': ['3d', '4s', '4p'], 'O': ['2s', '2p']})
        self.bounds = Bounds(targets=targets, **bounds)

    def test_all_orbitals_bounds(self):
        for el in self.elements:
            val_orbs = atomic_data[el]['valence_orbitals']
            for vo in val_orbs:
                wf_conf = self.bounds.wf(el, vo)
                (min_r_wf, max_r_wf), (min_s_wf, max_s_wf) = wf_conf['r0'], wf_conf['s']
                # BEGIN: Test wf bounds
                self.assertGreaterEqual(min_r_wf, 0)
                self.assertLessEqual(max_r_wf, 15)
                self.assertGreaterEqual(min_s_wf, 0)
                self.assertLessEqual(max_s_wf, 20)
                # END: Test wf bounds

    def test_density_bounds(self):
        for el in self.elements:
            with self.assertRaises(ValueError):
                self.bounds.dens(el)

    def test_wrong_orbital(self):
        with self.assertRaises(ValueError):
            self.bounds.wf('Ni', 'f')

    def test_wrong_element(self):
        el = 'H'
        orb = 's'
        with self.assertRaises(ValueError):
            self.bounds.wf(el, orb)
        with self.assertRaises(ValueError):
            self.bounds.dens(el)


class TestBoundsWithReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        targets = {
            'wf_conf': {
                'shell_resolved': True,
                'Li': 'ws',
            },
            'dens_conf': {'Li': 'ws'},
            'U': ['Li'],
            'E': ['Li'],
        }
        params_dict = json.load(open(INPUTS_DIR / 'dftb_params/params_Li.json'))
        reference_params = DftbAtomsParameters.from_dict(params_dict)
        valences = reference_params.valences
        targets = Targets(targets=targets, valences=valences)
        cls.bounds = Bounds(targets=targets, reference=reference_params)

    def test_wrong_element(self):
        with self.assertRaises(ValueError):
            self.bounds.wf('H')

    def test_wf_bounds(self):
        ref_wf_bounds = {
            'r0': (5.580406441850172, 6.820496762261322),
            'a': (444.75903144321774, 543.5943717639328),
            'W': (90.48779940901498, 110.59619927768497),
        }
        wf_bounds = self.bounds.wf('Li', '2s')
        for key, ref in ref_wf_bounds.items():
            assert key in wf_bounds
            self.assertTrue(np.allclose(wf_bounds[key], ref))

    def test_dens_bounds(self):
        ref_dens_bounds = {
            'r0': (5.8344964220377305, 7.1310511824905595),
            'a': (239.37373716246162, 292.56790097634198),
            'W': (90.795458583181035, 110.972227157221265),
        }
        dens_bounds = self.bounds.dens('Li')
        for key, ref in ref_dens_bounds.items():
            assert key in dens_bounds
            self.assertTrue(np.allclose(dens_bounds[key], ref))

    def test_hubbardus_bounds(self):
        ref_U_bounds = (0.156665, 0.191479)
        hubbardus_bounds = self.bounds.hubbardus('Li', '2s')
        self.assertTrue(np.allclose(hubbardus_bounds, ref_U_bounds))

    def test_eigenvalues_bounds(self):
        ref_eigenvalues_bounds = (-0.116165, -0.095044)
        eigenvalues_bounds = self.bounds.eigenvalues('Li', '2s')
        self.assertTrue(np.allclose(eigenvalues_bounds, ref_eigenvalues_bounds))


class TestBoundsDefaultValues(unittest.TestCase):
    """Test the default bounds generation when no reference is provided."""

    def setUp(self):
        self.elements = ['Si', 'C']
        self.targets = Targets(
            targets={
                'wf_conf': {'Si': 'ws', 'C': 'power'},
                'dens_conf': {'Si': 'ws', 'C': 'power'},
                'E': ['Si', 'C'],
                'U': ['Si', 'C'],
            },
            valences={'Si': ['3s', '3p'], 'C': ['2s', '2p']},
        )

    def test_default_wf_bounds(self):
        bounds = Bounds(targets=self.targets)

        # Test Si with Woods-Saxon confinement
        si_wf_bounds = bounds.wf('Si')
        self.assertIn('r0', si_wf_bounds)
        self.assertIn('a', si_wf_bounds)
        self.assertIn('W', si_wf_bounds)
        self.assertTrue(all(isinstance(v, tuple) and len(v) == 2 for v in si_wf_bounds.values()))
        self.assertTrue(all(v[0] < v[1] for v in si_wf_bounds.values()))

        # Test C with Power confinement
        c_wf_bounds = bounds.wf('C')
        self.assertIn('r0', c_wf_bounds)
        self.assertIn('s', c_wf_bounds)
        self.assertTrue(all(isinstance(v, tuple) and len(v) == 2 for v in c_wf_bounds.values()))
        self.assertTrue(all(v[0] < v[1] for v in c_wf_bounds.values()))

    def test_default_dens_bounds(self):
        bounds = Bounds(targets=self.targets)

        # Test Si with Woods-Saxon confinement
        si_dens_bounds = bounds.dens('Si')
        self.assertIn('r0', si_dens_bounds)
        self.assertIn('a', si_dens_bounds)
        self.assertIn('W', si_dens_bounds)
        self.assertTrue(all(isinstance(v, tuple) and len(v) == 2 for v in si_dens_bounds.values()))
        self.assertTrue(all(v[0] < v[1] for v in si_dens_bounds.values()))

        # Test C with Power confinement
        c_dens_bounds = bounds.dens('C')
        self.assertIn('r0', c_dens_bounds)
        self.assertIn('s', c_dens_bounds)
        self.assertTrue(all(isinstance(v, tuple) and len(v) == 2 for v in c_dens_bounds.values()))
        self.assertTrue(all(v[0] < v[1] for v in c_dens_bounds.values()))

    def test_default_eigenvalues_bounds(self):
        bounds = Bounds(targets=self.targets)
        for el in self.elements:
            for orb in self.targets.valences[el]:
                eigenval_bounds = bounds.eigenvalues(el, orb)
                self.assertEqual(len(eigenval_bounds), 2)
                self.assertEqual(eigenval_bounds, (-1, 1))  # Default when no reference

    def test_default_hubbardus_bounds(self):
        bounds = Bounds(targets=self.targets)
        for el in self.elements:
            for orb in self.targets.valences[el]:
                hubbardus_bounds = bounds.hubbardus(el, orb)
                self.assertEqual(len(hubbardus_bounds), 2)
                self.assertEqual(hubbardus_bounds, (-1, 1))  # Default when no reference


class TestBoundsParsingComprehensive(unittest.TestCase):
    """Test parsing of bounds with all parameters specified."""

    def setUp(self):
        self.elements = ['Fe', 'O']
        self.targets = Targets(
            targets={
                'wf_conf': {'shell_resolved': True, 'Fe': 'ws', 'O': 'power'},
                'dens_conf': {'Fe': 'ws', 'O': 'power'},
                'E': ['Fe', 'O'],
                'U': ['Fe', 'O'],
            },
            valences={'Fe': ['3d', '4s', '4p'], 'O': ['2s', '2p']},
        )

        self.bounds_params = {
            "wf_conf": {
                "Fe": {
                    "3d": {"r0": [2.5, 3.5], "a": [25, 35], "W": [350, 450]},
                    "4s": {"r0": [3.0, 4.0], "a": [20, 30], "W": [300, 400]},
                    "4p": {"r0": [3.5, 4.5], "a": [15, 25], "W": [250, 350]},
                },
                "O": {"2s": {"r0": [1.0, 2.0], "s": [4, 8]}, "2p": {"r0": [1.2, 2.2], "s": [5, 10]}},
            },
            "dens_conf": {
                'Fe': {'r0': [4.0, 6.0], 'a': [30, 40], 'W': [350, 450]},
                'O': {'r0': [2.0, 3.0], 's': [6, 12]},
            },
            "E": {
                'Fe': {'3d': (-0.3, -0.2), '4s': (-0.15, -0.05), '4p': (-0.1, -0.01)},
                'O': {'2s': (-0.5, -0.4), '2p': (-0.25, -0.15)},
            },
            "U": {
                'Fe': {'3d': (0.2, 0.3), '4s': (0.1, 0.2), '4p': (0.05, 0.15)},
                'O': {'2s': (0.3, 0.4), '2p': (0.25, 0.35)},
            },
        }

    def test_all_bounds_parsing(self):
        bounds = Bounds(targets=self.targets, **self.bounds_params)

        # Test wavefunction bounds
        for el in self.elements:
            for orb in self.targets.valences[el]:
                wf_bounds = bounds.wf(el, orb)
                ref_bounds = self.bounds_params["wf_conf"][el][orb]
                for param, (min_val, max_val) in ref_bounds.items():
                    self.assertAlmostEqual(wf_bounds[param][0], min_val)
                    self.assertAlmostEqual(wf_bounds[param][1], max_val)

        # Test density bounds
        for el in self.elements:
            dens_bounds = bounds.dens(el)
            ref_bounds = self.bounds_params["dens_conf"][el]
            for param, (min_val, max_val) in ref_bounds.items():
                self.assertAlmostEqual(dens_bounds[param][0], min_val)
                self.assertAlmostEqual(dens_bounds[param][1], max_val)

        # Test eigenvalues bounds
        for el in self.elements:
            for orb in self.targets.valences[el]:
                eigenval_bounds = bounds.eigenvalues(el, orb)
                ref_bounds = self.bounds_params["E"][el][orb]
                self.assertAlmostEqual(eigenval_bounds[0], ref_bounds[0])
                self.assertAlmostEqual(eigenval_bounds[1], ref_bounds[1])

        # Test hubbardus bounds
        for el in self.elements:
            for orb in self.targets.valences[el]:
                hubbardus_bounds = bounds.hubbardus(el, orb)
                ref_bounds = self.bounds_params["U"][el][orb]
                self.assertAlmostEqual(hubbardus_bounds[0], ref_bounds[0])
                self.assertAlmostEqual(hubbardus_bounds[1], ref_bounds[1])


class TestBoundsPartialSpecification(unittest.TestCase):
    """Test cases where only some bounds are specified and others use defaults."""

    def setUp(self):
        self.targets = Targets(
            targets={
                'wf_conf': {'H': 'ws', 'C': 'power'},
                'dens_conf': {'H': 'ws', 'C': 'power'},
                'E': ['H', 'C'],
                'U': ['H', 'C'],
            },
            valences={'H': ['1s'], 'C': ['2s', '2p']},
        )

    def test_partial_wf_bounds(self):
        # Only specify H wavefunction
        bounds_params = {"wf_conf": {"H": {"r0": [0.5, 1.0], "a": [15, 25], "W": [200, 300]}}}

        bounds = Bounds(targets=self.targets, **bounds_params)

        # H should have specified bounds
        h_wf_bounds = bounds.wf('H')
        self.assertEqual(h_wf_bounds['r0'], (0.5, 1.0))
        self.assertEqual(h_wf_bounds['a'], (15, 25))
        self.assertEqual(h_wf_bounds['W'], (200, 300))

        # C should have default bounds
        c_wf_bounds = bounds.wf('C')
        self.assertTrue(all(v[0] < v[1] for v in c_wf_bounds.values()))

    def test_partial_eigenvalues_bounds(self):
        # Only specify H eigenvalues
        bounds_params = {"E": {"H": {"1s": (-0.5, -0.3)}}}

        bounds = Bounds(targets=self.targets, **bounds_params)

        # H should have specified bounds
        h_e_bounds = bounds.eigenvalues('H', '1s')
        self.assertEqual(h_e_bounds, (-0.5, -0.3))

        # C should have default bounds
        c_e_bounds = bounds.eigenvalues('C', '2s')
        self.assertEqual(c_e_bounds, (-1, 1))

    def test_mixed_specification(self):
        # Specify different components for different elements
        bounds_params = {
            "wf_conf": {"H": {"r0": [0.5, 1.0], "a": [15, 25], "W": [200, 300]}},
            "dens_conf": {"C": {"r0": [2.0, 3.0], "s": [6, 12]}},
            "E": {"H": {"1s": (-0.5, -0.3)}},
            "U": {"C": {"2s": (0.2, 0.3), "2p": (0.15, 0.25)}},
        }

        bounds = Bounds(targets=self.targets, **bounds_params)

        # Test specified values
        self.assertEqual(bounds.wf('H')['r0'], (0.5, 1.0))
        self.assertEqual(bounds.dens('C')['r0'], (2.0, 3.0))
        self.assertEqual(bounds.eigenvalues('H', '1s'), (-0.5, -0.3))
        self.assertEqual(bounds.hubbardus('C', '2s'), (0.2, 0.3))

        # Test defaults
        self.assertTrue(all(v[0] < v[1] for v in bounds.wf('C').values()))
        self.assertTrue(all(v[0] < v[1] for v in bounds.dens('H').values()))
        self.assertEqual(bounds.hubbardus('H', '1s'), (-1, 1))
        self.assertEqual(bounds.eigenvalues('C', '2s'), (-1, 1))


class TestBoundsParameterValidation(unittest.TestCase):
    """Test validation of input parameters."""

    def setUp(self):
        self.targets = Targets(
            targets={
                'wf_conf': {'shell_resolved': True, 'Ca': 'ws', 'O': 'power'},
                'dens_conf': {'Ca': 'ws', 'O': 'power'},
                'E': ['Ca', 'O'],
                'U': ['Ca', 'O'],
            },
            valences={'Ca': ['3s', '3p', '4s'], 'O': ['2s', '2p']},
        )

    def test_invalid_parameter_name(self):
        # Use an invalid parameter name
        bounds_params = {"wf_conf": {"Ca": {"3s": {"r0": [2.5, 3.5], "invalid_param": [25, 35], "W": [350, 450]}}}}

        # This should log a warning but not raise an exception
        bounds = Bounds(targets=self.targets, **bounds_params)
        ca_wf_bounds = bounds.wf('Ca', '3s')
        self.assertIn('r0', ca_wf_bounds)
        self.assertIn('W', ca_wf_bounds)
        self.assertIn('a', ca_wf_bounds)  # Default parameter

    def test_invalid_parameter_value(self):
        # Use invalid parameter values (min > max)
        bounds_params = {"wf_conf": {"Ca": {"3s": {"r0": [3.5, 2.5], "a": [25, 35], "W": [350, 450]}}}}

        # This should raise an AssertionError
        with self.assertRaises(AssertionError):
            Bounds(targets=self.targets, **bounds_params)

    def test_quadratic_confinement(self):
        # Test with quadratic confinement
        targets = Targets(
            targets={'wf_conf': {'B': 'quadratic'}, 'dens_conf': {'B': 'quadratic'}}, valences={'B': ['2s', '2p']}
        )

        bounds_params = {"wf_conf": {"B": {"r0": [1.5, 2.5]}}}

        bounds = Bounds(targets=targets, **bounds_params)
        b_wf_bounds = bounds.wf('B')
        self.assertEqual(len(b_wf_bounds), 1)  # Only r0 for quadratic
        self.assertEqual(b_wf_bounds['r0'], (1.5, 2.5))

    def test_unsupported_confinement(self):
        # Test with unsupported confinement type
        class UnsupportedConfinement(Confinement):
            name = "unsupported"
            params_names = ["r0"]

            def as_dict(self):
                return {"name": self.name, "params": {"r0": 1.0}}

            def values(self):
                return [1.0]  # Default value for r0

        targets = Targets.__new__(Targets)
        targets._wf_targets = {'B': {'2s': UnsupportedConfinement(), '2p': UnsupportedConfinement()}}
        targets._dens_targets = {'B': UnsupportedConfinement()}
        targets._valences = {'B': ['2s', '2p']}

        with self.assertRaises(ValueError):
            Bounds(targets=targets)._default_conf_bounds("unsupported", "B", "2s", "wf")


if __name__ == '__main__':
    unittest.main()
