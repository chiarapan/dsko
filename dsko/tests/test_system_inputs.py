import unittest
from pathlib import Path

from ase.atoms import Atoms
from ase.io import read
from ase.io.jsonio import read_json
from ase.spectrum.band_structure import BandStructure
from ase.spectrum.doscollection import DOSCollection

from dsko.common.decoding_mask import DecodingMask
from dsko.common.system_input import SystemInput

INPUTS_DIR = Path(__file__).parent / "inputs"


class TestSystemInput(unittest.TestCase):
    def setUp(self):
        atoms: Atoms = read(INPUTS_DIR / 'structures/wz_ZnO.vasp')
        band_structure: BandStructure = read_json(INPUTS_DIR / 'band_structures/bs_wz_ZnO.json')
        decoding_mask = DecodingMask()
        N_val_electrons = 36
        self.system_input = SystemInput(
            structure=atoms, band_structure=band_structure, N_val_electrons=N_val_electrons, decoding_mask=decoding_mask
        )

    def test_system_input_attributes(self):
        self.assertIsInstance(self.system_input.structure, Atoms)
        self.assertEqual(self.system_input.N_val_electrons, 36)
        self.assertIsInstance(self.system_input.band_structure, BandStructure)
        self.assertIsInstance(self.system_input.dm, DecodingMask)

    def test_from_args(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'N_val_electrons': 36,
            'decoding_mask': {'G': [1, 0, 1]},
        }

        system_input = SystemInput.from_args(**args)
        self.assertIsInstance(system_input, SystemInput)
        self.assertIsInstance(system_input.structure, Atoms)
        self.assertEqual(system_input.N_val_electrons, 36)
        self.assertIsInstance(system_input.band_structure, BandStructure)
        self.assertIsInstance(system_input.dm, DecodingMask)

        # Test is spin polarized is false, because band structure is not spin polarized
        with self.assertRaises(AssertionError):
            args.update({'initial_spins': [1, 0, 1, 0]})
            SystemInput.from_args(**args)

    def test_from_args_missing_inputs(self):
        args = {}
        with self.assertRaises(TypeError):
            SystemInput.from_args(**args)

    def test_wrong_initial_spins_len(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
            'initial_spins': [1, 0],
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)

    def test_wrong_initial_spins_types(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
            'initial_spins': ['up', 'up', 'dn', 'dn'],
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)

    def test_wrong_decoding_mask(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'B': [1, 0, 1]},
        }
        with self.assertRaises(ValueError):
            SystemInput.from_args(**args)

    def test_wrong_plot_options(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
            'plot_options': ['emin', -10],
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)

    def test_wrong_bs_weight(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
            'bs_weight': -1,
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)

    def test_with_vasp_dos(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
            'dos_data': {'dir': INPUTS_DIR / 'dos_data/wz_ZnO/VASP'},
        }

        system_input = SystemInput.from_args(**args)
        self.assertIsInstance(system_input.dos_data, DOSCollection)

    def test_with_qe_dos(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
            'dos_data': {'dir': INPUTS_DIR / 'dos_data/wz_ZnO/QE/', 'prefix': 'pdos.dat', 'EFermi': 7.071},
        }

        system_input = SystemInput.from_args(**args)
        self.assertIsInstance(system_input.dos_data, DOSCollection)

    def test_wrong_input_dos_data_prefix(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
            'dos_data': {'dir': INPUTS_DIR / 'dos_data/wz_ZnO/QE/', 'prefix': 'wrong_prefix', 'EFermi': 7.071},
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)

    def test_wrong_input_dos_data_EFermi(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
            'dos_data': {'dir': INPUTS_DIR / 'dos_data/wz_ZnO/QE/', 'prefix': 'pdos.dat'},
        }
        with self.assertRaises(ValueError):
            SystemInput.from_args(**args)

    def test_from_args_missing_structure(self):
        args = {
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
        }
        with self.assertRaises(TypeError):
            SystemInput.from_args(**args)

    def test_wrong_missing_N_val_electrons(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
        }
        with self.assertRaises(TypeError):
            SystemInput.from_args(**args)

    def test_wrong_missing_band_structure(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 8,
            'decoding_mask': {'G': [1, 0, 1]},
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)

    def test_wrong_invalid_structure_path(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO2.vasp',
            'N_val_electrons': 36,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)

    def test_wrong_invalid_N_val_electrons(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': -1,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO.json',
            'decoding_mask': {'G': [1, 0, 1]},
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)

    def test_wrong_band_structure_path(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 8,
            'band_structure': INPUTS_DIR / 'band_structures/bs_bcc_Li.json',
            'decoding_mask': {'G': [1, 0, 1]},
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)

    def test_wrong_invalid_band_structure_path(self):
        args = {
            'structure': INPUTS_DIR / 'structures/wz_ZnO.vasp',
            'N_val_electrons': 8,
            'band_structure': INPUTS_DIR / 'band_structures/bs_wz_ZnO2.json',
            'decoding_mask': {'G': [1, 0, 1]},
        }
        with self.assertRaises(AssertionError):
            SystemInput.from_args(**args)
