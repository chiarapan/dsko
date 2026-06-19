import json
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, PropertyMock, patch

import numpy as np
from ase.atoms import Atoms
from ase.io import read
from ase.io.jsonio import read_json
from ase.spectrum.band_structure import BandStructure as BS

from dsko.common.confinements import PowerConfinement, WoodsSaxonConfinement
from dsko.common.decoding_mask import DecodingMask
from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.common.search_space import SearchSpace
from dsko.common.system_input import SystemInput
from dsko.common.targets import Targets
from dsko.dftb_params_optimizer import DftbParamsOptimizer

INPUTS_DIR = Path(__file__).parent / "inputs"


class TestDFTBParamsOptimizer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        atoms: Atoms = read(INPUTS_DIR / 'structures/wz_ZnO.vasp')
        bs: BS = read_json(INPUTS_DIR / 'band_structures/bs_wz_ZnO.json')
        N_val_e = 36
        system_inputs = [
            SystemInput(
                structure=atoms,
                N_val_electrons=N_val_e,
                band_structure=bs,
                decoding_mask=DecodingMask([['G_0', 'G_1']]),
            )
        ]

        targets_input = {'wf_conf': {'O': 'ws'}}

        dftb_params = {'skgenerator': {'type': "skprogs", 'xc': "PBE", 'superposition': "potential"}}

        cls.dftb_param_optimizer = DftbParamsOptimizer(
            system_inputs=system_inputs, targets=targets_input, dftb=dftb_params
        )
        cls.valences: dict = cls.dftb_param_optimizer.valences

    @classmethod
    def tearDownClass(cls):
        del cls.dftb_param_optimizer

    def test_unconventional_valences(self):
        atoms: Atoms = read(INPUTS_DIR / 'structures/wz_ZnO.vasp')
        bs: BS = read_json(INPUTS_DIR / 'band_structures/bs_wz_ZnO.json')
        N_val_e = 36
        system_inputs = [
            SystemInput(
                structure=atoms,
                N_val_electrons=N_val_e,
                band_structure=bs,
                decoding_mask=DecodingMask([['G_0', 'G_1']]),
            )
        ]

        dftb_params = {'skgenerator': {'type': "skprogs", 'xc': "PBE", 'superposition': "potential"}}

        targets_input = {'wf_conf': {'O': 'ws'}}

        valences = {'O': ['2s', '2p', '3d']}

        dftb_param_optimizer = DftbParamsOptimizer(
            system_inputs=system_inputs, targets=targets_input, dftb=dftb_params, valences=valences
        )

        self.assertEqual(dftb_param_optimizer.REFERENCE_PARAMS['O'].valences, valences['O'])
        el = 'O'
        for vo in valences[el]:
            self.assertIn(vo, dftb_param_optimizer.REFERENCE_PARAMS[el].valences)
            self.assertIn(vo, dftb_param_optimizer.REFERENCE_PARAMS[el].eigenvalues)
            self.assertIn(vo, dftb_param_optimizer.REFERENCE_PARAMS[el].el_configuration)
            self.assertIn(vo, dftb_param_optimizer.REFERENCE_PARAMS[el].hubbardus)
            self.assertIn(vo, dftb_param_optimizer.REFERENCE_PARAMS[el].wf_confinement)

    def test_init(self):
        targets_input = {'wf_conf': {'O': 'ws'}}
        self.dftb_param_optimizer.targets = Targets(targets_input, valences=self.valences)
        self.assertIsInstance(self.dftb_param_optimizer, DftbParamsOptimizer)
        self.assertIn('r0_wf_O', self.dftb_param_optimizer.targets.params_names('O'))
        self.assertIn('a_wf_O', self.dftb_param_optimizer.targets.params_names('O'))
        self.assertIn('W_wf_O', self.dftb_param_optimizer.targets.params_names('O'))
        self.assertEqual(self.dftb_param_optimizer.system_inputs[0].N_val_electrons, 36)

    def test_search_space_wf(self):
        targets_input = {'wf_conf': {'O': 'ws'}}
        self.dftb_param_optimizer.targets = Targets(targets_input, valences=self.valences)
        self.assertIn('r0_wf_O', self.dftb_param_optimizer.targets.params_names('O'))
        self.assertIn('a_wf_O', self.dftb_param_optimizer.targets.params_names('O'))
        self.assertIn('W_wf_O', self.dftb_param_optimizer.targets.params_names('O'))
        search_space: SearchSpace = self.dftb_param_optimizer.search_space
        self.assertIsInstance(search_space, SearchSpace)

        self.assertEqual(search_space.names, ['r0_wf_O', 'a_wf_O', 'W_wf_O'])
        self.assertTrue(np.allclose(search_space.max_bounds, [1.371941, 33, 440]))
        self.assertTrue(np.allclose(search_space.min_bounds, [1.122497, 27, 360]))
        self.assertTrue(np.allclose(search_space.defaults, [1.2472192, 30, 400]))
        ssp_str = (
            "+---------+-----------+----------+-----------+\n"
            "| Name    |   Default |      Min |       Max |\n"
            "+=========+===========+==========+===========+\n"
            "| r0_wf_O |   1.24722 |   1.1225 |   1.37194 |\n"
            "+---------+-----------+----------+-----------+\n"
            "| a_wf_O  |  30       |  27      |  33       |\n"
            "+---------+-----------+----------+-----------+\n"
            "| W_wf_O  | 400       | 360      | 440       |\n"
            "+---------+-----------+----------+-----------+"
        )
        self.assertTrue(str(search_space), ssp_str)

    def test_search_space_wf_all(self):
        targets_input = {'wf_conf': {'shell_resolved': True, 'O': 'ws'}}
        self.dftb_param_optimizer.targets = Targets(targets_input, valences=self.valences)
        self.assertIn('r0_wf_O_2s', self.dftb_param_optimizer.targets.params_names('O'))
        search_space = self.dftb_param_optimizer.search_space
        self.assertIsInstance(search_space, SearchSpace)
        ref_names = sorted(['r0_wf_O_2s', 'a_wf_O_2s', 'W_wf_O_2s', 'r0_wf_O_2p', 'a_wf_O_2p', 'W_wf_O_2p'])
        self.assertEqual(sorted(search_space.names), ref_names)

    def test_get_dftb_atoms_params_wf(self):
        params = {
            'r0_wf_O': 2.8,
            's_wf_O': 2.3,
        }

        expected_params = [
            AtomParameters.from_args(
                element='O',
                wf_confinement=PowerConfinement(r0=2.8, s=2.3),
            ),
            AtomParameters.from_args(element='Zn'),
        ]
        expected_params = DftbAtomsParameters(expected_params)

        targets = {'wf_conf': {'O': 'power'}}
        self.dftb_param_optimizer.targets = Targets(targets, valences=self.valences)
        self.assertIn('r0_wf_O', self.dftb_param_optimizer.targets.params_names('O'))
        result = self.dftb_param_optimizer.get_dftb_atoms_params(params)

        self.assertEqual(result, expected_params)

    def test_get_dftb_atoms_params_wf_dens(self):
        params = {'r0_dens_O': 10.0, 's_dens_O': 2.5, 'r0_wf_O': 2.8, 's_wf_O': 2.3}

        expected_params = [
            AtomParameters.from_args(
                element='O',
                wf_confinement=PowerConfinement(r0=2.8, s=2.3),
                density_confinement=PowerConfinement(r0=10.0, s=2.5),
            ),
            AtomParameters.from_args(element='Zn'),
        ]
        expected_params = DftbAtomsParameters(expected_params)

        targets = {'wf_conf': {'O': 'power'}, 'dens_conf': {'O': 'power'}}
        self.dftb_param_optimizer.targets = Targets(targets, valences=self.valences)
        for p in params:
            self.assertIn(p, self.dftb_param_optimizer.targets.params_names('O'))

        result = self.dftb_param_optimizer.get_dftb_atoms_params(params)
        self.assertEqual(result, expected_params)

    def test_get_dftb_atoms_params_wf_all_dens(self):
        params = {
            'r0_dens_O': 10.0,
            's_dens_O': 2.5,
            'r0_wf_O_2s': 2.8,
            's_wf_O_2s': 2.3,
            'r0_wf_O_2p': 3.8,
            's_wf_O_2p': 3.3,
        }

        expected_params = [
            AtomParameters.from_args(
                element='O',
                wf_confinement={'2s': PowerConfinement(r0=2.8, s=2.3), '2p': PowerConfinement(r0=3.8, s=3.3)},
                density_confinement=PowerConfinement(r0=10.0, s=2.5),
            ),
            AtomParameters.from_args(element='Zn'),
        ]
        expected_params = DftbAtomsParameters(expected_params)

        targets = {'wf_conf': {'shell_resolved': True, 'O': 'power'}, 'dens_conf': {'O': 'power'}}
        self.dftb_param_optimizer.targets = Targets(targets, valences=self.valences)
        for p in params:
            self.assertIn(p, self.dftb_param_optimizer.targets.params_names('O'))

        result = self.dftb_param_optimizer.get_dftb_atoms_params(params)
        self.assertEqual(result, expected_params)

    def test_get_dftb_atoms_params_wf_U(self):
        params = {
            'r0_wf_O': 2.8,
            's_wf_O': 2.3,
            'U_2s_O': 5.0,
            'U_2p_O': 5.0,
        }

        expected_params = [
            AtomParameters.from_args(
                element='O',
                wf_confinement=PowerConfinement(r0=2.8, s=2.3),
                hubbardus={'2s': 5.0, '2p': 5.0},
            ),
            AtomParameters.from_args(element='Zn'),
        ]
        expected_params = DftbAtomsParameters(expected_params)

        targets = {'wf_conf': {'O': 'power'}, 'U': ['O']}
        self.dftb_param_optimizer.targets = Targets(targets, valences=self.valences)
        for p in params:
            self.assertIn(p, self.dftb_param_optimizer.targets.params_names('O'))

        result = self.dftb_param_optimizer.get_dftb_atoms_params(params)
        self.assertEqual(result, expected_params)

    def test_get_dftb_atoms_params_wf_E(self):
        params = {
            'r0_wf_O': 2.8,
            's_wf_O': 2.3,
            'E_2s_O': 5.0,
            'E_2p_O': 5.0,
        }

        expected_params = [
            AtomParameters.from_args(
                element='O',
                wf_confinement=PowerConfinement(r0=2.8, s=2.3),
                eigenvalues={'2s': 5.0, '2p': 5.0},
            ),
            AtomParameters.from_args(element='Zn'),
        ]
        expected_params = DftbAtomsParameters(expected_params)

        targets = {'wf_conf': {'O': 'power'}, 'E': ['O']}
        self.dftb_param_optimizer.targets = Targets(targets, valences=self.valences)
        for p in params:
            self.assertIn(p, self.dftb_param_optimizer.targets.params_names('O'))

        result = self.dftb_param_optimizer.get_dftb_atoms_params(params)
        self.assertEqual(result, expected_params)


class TestDftbParamsOptimizer_with_reference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        atoms = read(INPUTS_DIR / 'structures/NiO.vasp')
        bs = read_json(INPUTS_DIR / 'band_structures/bs_NiO.json')
        # Some random number which is not important for the test
        N_val_e = 3
        cls.system_inputs = [
            SystemInput(
                structure=atoms,
                N_val_electrons=N_val_e,
                band_structure=bs,
                decoding_mask=DecodingMask([['G_0', 'G_1']]),
            )
        ]

        cls.valences = {'Ni': ['3d', '4s', '4p'], 'O': ['2s', '2p']}
        cls.targets = {'wf_conf': {'O': 'power'}, 'U': ['O']}
        cls.dftb_params = {'skgenerator': {'type': "skprogs", 'xc': "PBE", 'superposition': "potential"}}

    def test_reference_Ni_O_different_valences(self):
        params_dict = json.load(open(INPUTS_DIR / 'dftb_params/params_Ni_O.json'))
        reference = {'params': DftbAtomsParameters.from_dict(params_dict)}

        # set valences for O to be different than the reference
        valences = {'O': ['2s', '2p', '3d']}
        # Optimize only the O parameters, but take Ni as reference
        targets = {'wf_conf': {'O': 'power'}, 'U': ['O']}

        with self.assertRaises(AssertionError):
            DftbParamsOptimizer(
                system_inputs=self.system_inputs,
                reference=reference,
                targets=targets,
                dftb=deepcopy(self.dftb_params),
                valences=valences,
            )

    def test_reference_Ni_O(self):
        params_dict = json.load(open(INPUTS_DIR / 'dftb_params/params_Ni_O.json'))
        reference = {'params': DftbAtomsParameters.from_dict(params_dict)}

        # Optimize only the O parameters, but take Ni as reference
        targets = {'wf_conf': {'O': 'power'}, 'U': ['O']}

        dftb_param_optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, reference=reference, targets=targets, dftb=deepcopy(self.dftb_params)
        )

        search_space = dftb_param_optimizer.search_space
        self.assertIsInstance(search_space, SearchSpace)
        self.assertEqual(sorted(search_space.names), sorted(['r0_wf_O', 's_wf_O', 'U_2s_O', 'U_2p_O']))
        self.assertEqual(dftb_param_optimizer.valences, {'Ni': ['3d', '4s', '4p'], 'O': ['2s', '2p']})

        # Check whether the reference is correctly set for the element that will be tuned
        # (here it is O)
        self.assertEqual(dftb_param_optimizer.REFERENCE_PARAMS['Ni'], reference['params']['Ni'])

        # Since Ni is in the reference, but not in targets,
        # skf files for everything else but O-X.skf should be created
        # Thus, Ni-Ni.skf should be present
        self.assertTrue(Path(dftb_param_optimizer.skgenerator.pre_calculation_dir / 'Ni-Ni.skf').is_file())

    def test_reference_Ni_O_set_eigenvalues(self):
        params_dict = json.load(open(INPUTS_DIR / 'dftb_params/params_Ni_O.json'))
        reference = {'params': DftbAtomsParameters.from_dict(params_dict)}

        new_eigenvalues = {'2s': -0.84, '2p': -0.33}
        reference['params']['O'].eigenvalues = new_eigenvalues

        # Optimize only the O parameters, but take Ni as reference
        targets = {'wf_conf': {'O': 'power'}, 'U': ['O']}

        dftb_param_optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, reference=reference, targets=targets, dftb=deepcopy(self.dftb_params)
        )

        search_space = dftb_param_optimizer.search_space
        self.assertIsInstance(search_space, SearchSpace)
        self.assertEqual(sorted(search_space.names), sorted(['r0_wf_O', 's_wf_O', 'U_2s_O', 'U_2p_O']))
        self.assertEqual(dftb_param_optimizer.valences, {'Ni': ['3d', '4s', '4p'], 'O': ['2s', '2p']})

        # Check whether the reference is correctly set for the element that will be tuned
        # (here it is O)
        self.assertEqual(dftb_param_optimizer.REFERENCE_PARAMS['Ni'], reference['params']['Ni'])
        self.assertEqual(dftb_param_optimizer.REFERENCE_PARAMS['O'].eigenvalues, new_eigenvalues)

        # Since Ni is in the reference, but not in targets,
        # skf files for everything else but O-X.skf should be created
        # Thus, Ni-Ni.skf should be present
        self.assertTrue(Path(dftb_param_optimizer.skgenerator.pre_calculation_dir / 'Ni-Ni.skf').is_file())

    def test_reference_Ni_O_different_target(self):
        params_dict = json.load(open(INPUTS_DIR / 'dftb_params/params_Ni_O.json'))
        reference = {'params': DftbAtomsParameters.from_dict(params_dict)}

        # Optimize only the O parameters, but take Ni as reference
        targets = {'wf_conf': {'O': 'ws'}, 'U': ['O']}

        # Here the target (which is ws-type confinements) is different from the reference (there are power confinements)
        with self.assertRaises(AssertionError):
            DftbParamsOptimizer(
                system_inputs=self.system_inputs, reference=reference, targets=targets, dftb=deepcopy(self.dftb_params)
            )

    def test_reference_O(self):
        '''
        Here we take O from the reference and optimize Ni and O parameters
        '''
        params_dict = json.load(open(INPUTS_DIR / 'dftb_params/params_Ni_O.json'))
        del params_dict['Ni']
        reference = {'params': DftbAtomsParameters.from_dict(params_dict), 'weights': {'wf_conf': {'O': 1.0}}}

        targets = {'wf_conf': {'O': 'ws', 'Ni': 'ws'}, 'U': ['O']}

        with self.assertRaises(AssertionError):
            DftbParamsOptimizer(
                system_inputs=self.system_inputs, reference=reference, targets=targets, dftb=deepcopy(self.dftb_params)
            )

    def test_diff_reference_and_default(self):
        # Here we take O from the reference and optimize Ni and O parameters
        # The diff should be 0 since the reference and default are the same
        params_dict = json.load(open(INPUTS_DIR / 'dftb_params/params_Ni_O.json'))
        del params_dict['Ni']
        reference = {'params': DftbAtomsParameters.from_dict(params_dict), 'weights': {'wf_conf': {'O': 1.0}}}

        targets = {'wf_conf': {'O': 'power', 'Ni': 'power'}, 'U': ['O']}

        dftb_param_optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, reference=reference, targets=targets, dftb=deepcopy(self.dftb_params)
        )

        # This diff is only for the O wf parameters (see target and reference)
        # Since we have only O in the reference, the diff is 0
        diff: float = dftb_param_optimizer.targets.diff_params(
            reference['params'], dftb_param_optimizer.REFERENCE_PARAMS, weights=dftb_param_optimizer.ref_weights
        )

        self.assertAlmostEqual(diff, 0.0)

    def test_reference_O_with_weights(self):
        '''
        Here we take O from the reference and optimize Ni and O parameters
        '''
        params_dict = json.load(open(INPUTS_DIR / 'dftb_params/params_Ni_O.json'))
        del params_dict['Ni']
        reference = {'params': DftbAtomsParameters.from_dict(params_dict), 'weights': {'wf_conf': {'O': 1.0}}}

        targets = {'wf_conf': {'O': 'power', 'Ni': 'power'}, 'U': ['O']}

        dftb_param_optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, reference=reference, targets=targets, dftb=deepcopy(self.dftb_params)
        )

        search_space = dftb_param_optimizer.search_space
        self.assertIsInstance(search_space, SearchSpace)
        ref_names = ['U_2p_O', 'U_2s_O', 'r0_wf_Ni', 'r0_wf_O', 's_wf_Ni', 's_wf_O']
        self.assertEqual(sorted(search_space.names), ref_names)
        self.assertTrue(dftb_param_optimizer.REFERENCE_PARAMS['Ni'].can_be_reference)

        for el, valences in self.valences.items():
            ref_conf = dftb_param_optimizer.REFERENCE_PARAMS[el].wf_confinement
            for vo in valences:
                self.assertEqual(ref_conf[vo].name, 'PowerConfinement')

        self.assertEqual(dftb_param_optimizer.valences, {'Ni': ['3d', '4s', '4p'], 'O': ['2s', '2p']})
        self.assertEqual(dftb_param_optimizer.ref_weights.wf_conf('O'), 1.0)
        self.assertEqual(dftb_param_optimizer.ref_weights.wf_conf('Ni'), 0.0)

    def test_wrong_weights_Ni_O(self):
        params_dict = json.load(open(INPUTS_DIR / 'dftb_params/params_Ni_O.json'))
        reference = {'params': DftbAtomsParameters.from_dict(params_dict), 'weights': {'wf_conf': {'O': -1.0}}}

        with self.assertRaises(AssertionError):
            DftbParamsOptimizer(
                system_inputs=self.system_inputs,
                reference=reference,
                targets=self.targets,
                dftb=deepcopy(self.dftb_params),
            )


class TestMockDftbParamsOptimizer(unittest.TestCase):
    def setUp(self):
        # Create a mock for skgenerator
        self.mock_skgen = Mock()
        self.mock_skgen.prepare = Mock()  # Mock the prepare method specifically

        # Patch the get_sk_generator function
        patcher = patch('dsko.dftb_params_optimizer.get_sk_generator', return_value=lambda **kwargs: self.mock_skgen)
        self.addCleanup(patcher.stop)
        self.mock_get_sk_gen = patcher.start()

        # Create a minimally mocked DftbParamsOptimizer instance for testing get_dftb_atoms_params
        atoms = read(INPUTS_DIR / 'structures/wz_ZnO.vasp')
        bs = read_json(INPUTS_DIR / 'band_structures/bs_wz_ZnO.json')
        system_inputs = [
            SystemInput(
                structure=atoms, N_val_electrons=36, band_structure=bs, decoding_mask=DecodingMask([['G_0', 'G_1']])
            )
        ]

        dftb_params = {'skgenerator': {'type': "skprogs", 'xc': "PBE", 'superposition': "potential"}}
        targets_input = {'wf_conf': {'O': 'power', 'Zn': 'power'}, 'U': ['O'], 'E': ['Zn']}

        self.optimizer = DftbParamsOptimizer(system_inputs=system_inputs, targets=targets_input, dftb=dftb_params)

    def test_get_dftb_atoms_params_with_mock(self):
        # Setup mock targets object
        mock_targets = Mock()
        mock_targets.elements = ['O', 'Zn']

        # Configure mock responses for targets methods
        mock_targets.dens_conf.return_value = None
        mock_targets.shell_resolved.return_value = False
        mock_targets.wf_conf.side_effect = lambda el: PowerConfinement(2.8, 2.3) if el in ['O', 'Zn'] else None
        mock_targets.hubbardus.side_effect = lambda el: ['2s', '2p'] if el == 'O' else None
        mock_targets.eigenvalues.side_effect = lambda el: ['4s', '3d'] if el == 'Zn' else None

        # Save original targets and replace with mock
        original_targets = self.optimizer.targets
        self.optimizer.targets = mock_targets

        # Create test parameters
        params = {
            'r0_wf_O': 2.8,
            's_wf_O': 2.3,
            'r0_wf_Zn': 3.0,
            's_wf_Zn': 2.5,
            'U_2s_O': 0.4,
            'U_2p_O': 0.5,
            'E_4s_Zn': -0.3,
            'E_3d_Zn': -0.4,
        }

        try:
            # Call the method under test
            result = self.optimizer.get_dftb_atoms_params(params)

            # Verify interactions with mock
            self.assertEqual(mock_targets.wf_conf.call_count, 2)  # Called for O and Zn
            self.assertEqual(mock_targets.hubbardus.call_count, 3)  # 1 - check, then for O for 2 orbs
            self.assertEqual(mock_targets.eigenvalues.call_count, 3)  # 1 - check, then for Zn for 2 orbs

            # Verify results
            self.assertEqual(result['O'].wf_confinement['2s'].r0, 2.8)
            self.assertEqual(result['O'].wf_confinement['2s'].s, 2.3)
            self.assertEqual(result['O'].wf_confinement['2p'].r0, 2.8)
            self.assertEqual(result['O'].wf_confinement['2p'].s, 2.3)
            self.assertEqual(result['O'].hubbardus['2s'], 0.4)
            self.assertEqual(result['O'].hubbardus['2p'], 0.5)

            self.assertEqual(result['Zn'].wf_confinement['4s'].r0, 3.0)
            self.assertEqual(result['Zn'].wf_confinement['4s'].s, 2.5)
            self.assertEqual(result['Zn'].eigenvalues['4s'], -0.3)
            self.assertEqual(result['Zn'].eigenvalues['3d'], -0.4)
        finally:
            # Restore original targets
            self.optimizer.targets = original_targets

    def test_get_dftb_atoms_params_shell_resolved(self):
        # Setup mock targets object
        mock_targets = Mock()
        mock_targets.elements = ['O']

        # Configure mock to test shell-resolved confinements
        mock_targets.dens_conf.return_value = None
        mock_targets.shell_resolved.return_value = True
        mock_targets.wf_conf.return_value = {'2s': PowerConfinement(2.8, 2.3), '2p': PowerConfinement(3.2, 2.7)}
        mock_targets.hubbardus.return_value = None
        mock_targets.eigenvalues.return_value = None

        # Save original targets and replace with mock
        original_targets = self.optimizer.targets
        self.optimizer.targets = mock_targets

        # Create test parameters with shell-resolved confinements
        params = {
            'r0_wf_O_2s': 2.8,
            's_wf_O_2s': 2.3,
            'r0_wf_O_2p': 3.2,
            's_wf_O_2p': 2.7,
        }

        try:
            # Call the method under test
            result = self.optimizer.get_dftb_atoms_params(params)

            # Verify results for shell-resolved confinements
            self.assertEqual(result['O'].wf_confinement['2s'].r0, 2.8)
            self.assertEqual(result['O'].wf_confinement['2s'].s, 2.3)
            self.assertEqual(result['O'].wf_confinement['2p'].r0, 3.2)
            self.assertEqual(result['O'].wf_confinement['2p'].s, 2.7)
        finally:
            # Restore original targets
            self.optimizer.targets = original_targets

    def test_get_dftb_atoms_params_woods_saxon(self):
        # Setup mock targets object
        mock_targets = Mock()
        mock_targets.elements = ['O']

        # Configure mock to test Woods-Saxon confinement
        mock_targets.dens_conf.return_value = None
        mock_targets.shell_resolved.return_value = False
        mock_targets.wf_conf.side_effect = lambda el: WoodsSaxonConfinement(2.8, 30.0) if el == 'O' else None
        mock_targets.hubbardus.return_value = None
        mock_targets.eigenvalues.return_value = None

        # Save original targets and replace with mock
        original_targets = self.optimizer.targets
        self.optimizer.targets = mock_targets

        # Create test parameters with Woods-Saxon confinement
        params = {'r0_wf_O': 2.8, 'a_wf_O': 30.0, 'W_wf_O': 400.0}

        try:
            # Call the method under test
            result = self.optimizer.get_dftb_atoms_params(params)

            # Verify results for Woods-Saxon confinement
            self.assertEqual(result['O'].wf_confinement['2s'].r0, 2.8)
            self.assertEqual(result['O'].wf_confinement['2s'].a, 30.0)
            self.assertEqual(result['O'].wf_confinement['2s'].W, 400.0)
            self.assertEqual(result['O'].wf_confinement['2s'].name, 'WoodsSaxonConfinement')
        finally:
            # Restore original targets
            self.optimizer.targets = original_targets

    def test_get_dftb_atoms_params_with_density_confinement(self):
        # Setup mock targets object
        mock_targets = Mock()
        mock_targets.elements = ['O']

        # Configure mock to test with density confinement
        mock_targets.dens_conf.side_effect = lambda el: PowerConfinement(10.0, 2.5) if el == 'O' else None
        mock_targets.wf_conf.return_value = None
        mock_targets.shell_resolved.return_value = False
        mock_targets.hubbardus.return_value = None
        mock_targets.eigenvalues.return_value = None

        # Save original targets and replace with mock
        original_targets = self.optimizer.targets
        self.optimizer.targets = mock_targets

        # Create test parameters with density confinement
        params = {'r0_dens_O': 10.0, 's_dens_O': 2.5}

        try:
            # Call the method under test
            result = self.optimizer.get_dftb_atoms_params(params)

            # Verify results for density confinement
            self.assertEqual(result['O'].density_confinement.r0, 10.0)
            self.assertEqual(result['O'].density_confinement.s, 2.5)
            self.assertEqual(result['O'].density_confinement.name, 'PowerConfinement')
        finally:
            # Restore original targets
            self.optimizer.targets = original_targets


class TestDftbParamsOptimizerMethods(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        atoms = read(INPUTS_DIR / 'structures/wz_ZnO.vasp')
        bs = read_json(INPUTS_DIR / 'band_structures/bs_wz_ZnO.json')
        N_val_e = 36
        cls.system_inputs = [
            SystemInput(
                structure=atoms,
                N_val_electrons=N_val_e,
                band_structure=bs,
                decoding_mask=DecodingMask([['G_0', 'G_1']]),
            )
        ]

        cls.dftb_params = {'skgenerator': {'type': "skprogs", 'xc': "PBE", 'superposition': "potential"}}
        cls.targets = {'wf_conf': {'O': 'power', 'Zn': 'power'}, 'U': ['O']}

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    def test_default_params_atom_based(self, mock_get_sk_generator):
        optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, targets=self.targets, dftb=deepcopy(self.dftb_params)
        )
        mock_skgen = Mock()
        mock_get_sk_generator.return_value = lambda **_: mock_skgen

        # Test with default valences
        default_params = optimizer._default_params_atom_based({})
        self.assertIsInstance(default_params, DftbAtomsParameters)
        self.assertIn('O', default_params.all_elements)
        self.assertIn('Zn', default_params.all_elements)

        # Test with custom valences
        custom_valences = {'O': ['2s', '2p', '3d']}
        custom_params = optimizer._default_params_atom_based(custom_valences)
        self.assertEqual(custom_params['O'].valences, custom_valences['O'])

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    def test_update_default_params(self, mock_get_sk_generator):
        # Mock the skgenerator
        mock_skgen = Mock()
        mock_get_sk_generator.return_value = lambda **kwargs: mock_skgen

        optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, targets=self.targets, dftb=deepcopy(self.dftb_params)
        )

        # Create params to update
        params = DftbAtomsParameters([AtomParameters.from_args(element='O'), AtomParameters.from_args(element='Zn')])

        # Test with PowerConfinement
        optimizer.targets = Mock()
        wf_confs = {
            'O': {'2s': PowerConfinement(3.0, 4.0), '2p': PowerConfinement(3.0, 4.0)},
            'Zn': {'4s': PowerConfinement(4.0, 5.0), '4p': PowerConfinement(4.0, 5.0)},
        }

        optimizer.targets.wf_conf.side_effect = lambda el: wf_confs[el]
        optimizer.targets.dens_conf.side_effect = lambda el: None
        optimizer.targets.elements = ['O']

        updated_params = optimizer._update_default_params(params, ['O'])
        self.assertEqual(updated_params['O'].wf_confinement['2s'].name, 'PowerConfinement')

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    def test_set_optimizer(self, mock_get_sk_generator):
        # Mock the skgenerator
        mock_skgen = Mock()
        mock_get_sk_generator.return_value = lambda **kwargs: mock_skgen

        optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, targets=self.targets, dftb=deepcopy(self.dftb_params)
        )

        mock_optimizer = Mock()
        optimizer.set_optimizer(mock_optimizer)
        self.assertEqual(optimizer.optimizer, mock_optimizer)

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    def test_set_ioEngine(self, mock_get_sk_generator):
        # Mock the skgenerator
        mock_skgen = Mock()
        mock_get_sk_generator.return_value = lambda **kwargs: mock_skgen

        optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, targets=self.targets, dftb=deepcopy(self.dftb_params)
        )

        mock_ioEngine = Mock()
        optimizer.set_ioEngine(mock_ioEngine)
        self.assertEqual(optimizer.ioEngine, mock_ioEngine)

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    @patch('dsko.dftb_params_optimizer.calc_dftb_band')
    @patch('dsko.dftb_params_optimizer.get_dos')
    @patch('dsko.dftb_params_optimizer.align_band_structure')  # Fix: correct import path
    def test_loss(self, mock_align_band_structure, mock_get_dos, mock_calc_dftb_band, mock_get_sk_generator):
        # Mock the skgenerator
        mock_skgen = Mock()
        mock_skgen.prepare = Mock()
        mock_skgen.prepare_skf_dir.return_value = Path('/tmp/skf')
        mock_skgen.check_skf_files.return_value = True
        mock_get_sk_generator.return_value = lambda **kwargs: mock_skgen

        # Mock the band structure calculation
        mock_bs = BS(**self.system_inputs[0].band_structure.todict())
        # mock_bs.reference = 0.0
        # mock_bs.subtract_reference.return_value = mock_bs
        # mock_bs.energies = np.linspace(-10, 10, 100)
        mock_calc_dftb_band.return_value = mock_bs

        # Mock the DOS calculation
        mock_dos_collection = Mock()
        mock_dos_data = Mock()
        mock_dos_data.get_energies.return_value = np.linspace(-10, 10, 100)
        mock_dos_data.get_weights.return_value = np.ones(100)
        mock_dos_collection.select.return_value = [mock_dos_data]
        mock_get_dos.return_value = mock_dos_collection

        # Mock the alignment of band structure - fix: directly return the mock_bs
        mock_align_band_structure.return_value = mock_bs

        optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, targets=self.targets, dftb=deepcopy(self.dftb_params)
        )

        # Create test parameters
        params = DftbAtomsParameters([AtomParameters.from_args(element='O'), AtomParameters.from_args(element='Zn')])

        # Test the loss function
        results = optimizer.loss(params, calc_dir=Path('/tmp'))
        self.assertEqual(len(results), len(optimizer.cost_names))

        # Check that the mocks were called correctly
        mock_skgen.prepare_skf_dir.assert_called_once()
        mock_skgen.generate_skf.assert_called_once()
        mock_calc_dftb_band.assert_called_once()

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    def test_run(self, mock_get_sk_generator):
        # Mock the skgenerator
        mock_skgen = Mock()
        mock_get_sk_generator.return_value = lambda **_: mock_skgen

        optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, targets=self.targets, dftb=deepcopy(self.dftb_params)
        )

        # Mock the optimizer
        mock_optimizer = Mock()
        mock_optimizer.wrap_loss.return_value = lambda _: [0.0]
        mock_optimizer.optimize.return_value = {'best_params': {}, 'best_cost': 0.0}
        optimizer.optimizer = mock_optimizer

        # Mock the search space property
        mock_search_space = SearchSpace(['param1'], [0.5], [0.1], [1.1])
        with patch.object(
            DftbParamsOptimizer, 'search_space', new_callable=PropertyMock, return_value=mock_search_space
        ):
            # Test the run method
            _ = optimizer.run(Path('/tmp'))

            # Check that the mocks were called correctly
            mock_optimizer.set_search_space.assert_called_once_with(mock_search_space)
        mock_optimizer.wrap_loss.assert_called_once()
        mock_optimizer.optimize.assert_called_once()

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    def test_plot_results(self, mock_get_sk_generator):
        # Mock the skgenerator
        mock_skgen = Mock()
        mock_get_sk_generator.return_value = lambda **kwargs: mock_skgen

        optimizer = DftbParamsOptimizer(
            system_inputs=self.system_inputs, targets=self.targets, dftb=deepcopy(self.dftb_params)
        )

        # Mock the optimizer
        mock_optimizer = Mock()
        optimizer.optimizer = mock_optimizer

        # Test the plot_results method
        optimizer.plot_results(Path('/tmp'))

        # Check that the mock was called correctly
        mock_optimizer.plot_results.assert_called_once_with(workdir=Path('/tmp'))

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    def test_invalid_dftb_model(self, mock_get_sk_generator):
        # Test with an invalid DFTB model
        with self.assertRaises(AssertionError):
            DftbParamsOptimizer(
                system_inputs=self.system_inputs,
                targets=self.targets,
                dftb={
                    'model': 'invalid_model',
                    'skgenerator': {'type': "skprogs", 'xc': "PBE", 'superposition': "potential"},
                },
            )

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    def test_missing_skgenerator(self, mock_get_sk_generator):
        # Test with missing skgenerator
        with self.assertRaises(AssertionError):
            DftbParamsOptimizer(system_inputs=self.system_inputs, targets=self.targets, dftb={})

    @patch('dsko.dftb_params_optimizer.get_sk_generator')
    def test_empty_system_inputs(self, mock_get_sk_generator):
        # Test with empty system_inputs
        with self.assertRaises(AssertionError):
            DftbParamsOptimizer(system_inputs=[], targets=self.targets, dftb=deepcopy(self.dftb_params))
