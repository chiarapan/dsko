import json
import shutil
import unittest
from copy import deepcopy
from pathlib import Path

from ase.spectrum.band_structure import BandStructure

from dsko.calculators.dftb import DFTB_OUTFILES_TO_COPY, NPOINTS, calc_band, get_dos
from dsko.calculators.dftb import _check_version as dftb_version
from dsko.common.params import DftbAtomsParameters
from dsko.common.system_input import SystemInput

INPUTS_DIR = Path(__file__).parent / "inputs"
OUTPUTS_DIR = Path.cwd() / "outputs"


class TestDFTBCalculator_W_S(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Data for W-S system
        cls.si = SystemInput.from_args(
            structure=INPUTS_DIR / 'structures/mp-9813.vasp',
            band_structure=INPUTS_DIR / 'band_structures/bs_mp-9813.json',
            N_val_electrons=26,
        )

        raw_params = json.load(open(INPUTS_DIR / 'dftb_params/params_W_S.json'))

        cls.dftb_atoms_params = DftbAtomsParameters.from_dict(raw_params)
        cls.outdir = OUTPUTS_DIR / 'dftb_calc'
        cls.outdir.mkdir(parents=True, exist_ok=True)
        cls.skf_dir = INPUTS_DIR / 'skfs/W-S'

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.outdir, ignore_errors=True)
        return super().tearDownClass()

    def test_calc_band_structure_pdos(self):
        si = deepcopy(self.si)
        calc_dir = self.outdir / 'test_W_S'
        bs = calc_band(
            system_input=si,
            dftb_atoms_params=self.dftb_atoms_params,
            calc_dir=calc_dir,
            skf_dir=self.skf_dir,
        )
        self.assertIsInstance(bs, BandStructure)
        self.assertAlmostEqual(bs.reference, -5.61547653, places=4)
        self.assertEqual(bs.energies.shape, (1, NPOINTS, 34))

        # check saved files
        for filename in DFTB_OUTFILES_TO_COPY:
            tmp_name = Path(filename)
            res_file = calc_dir / f'{tmp_name.stem}_scf{tmp_name.suffix}'
            self.assertTrue(res_file.exists())

        dos = get_dos(self.dftb_atoms_params, calc_dir, elements=set(si.structure.get_chemical_symbols()))
        # 3 for S, 4 for W, 1 for total
        self.assertEqual(len(dos), 8)

        all_info = [
            {'element': 'S', 'orbital': 's'},
            {'element': 'S', 'orbital': 'p'},
            {'element': 'S', 'orbital': 'd'},
            {'element': 'W', 'orbital': 's'},
            {'element': 'W', 'orbital': 'p'},
            {'element': 'W', 'orbital': 'd'},
            {'element': 'W', 'orbital': 'f'},
            {'element': 'total'},
        ]

        for raw_dos in dos:
            self.assertIn(raw_dos.info, all_info)
            all_info.pop(all_info.index(raw_dos.info))
        self.assertEqual(len(all_info), 0)

    def test_calc_band_structure_pdos_spin(self):
        si = deepcopy(self.si)
        si.relax_spins = True
        si.initial_spins = [1, 1, -1]
        calc_dir = self.outdir / 'test_W_S_spin'
        bs = calc_band(
            system_input=si,
            dftb_atoms_params=self.dftb_atoms_params,
            calc_dir=calc_dir,
            skf_dir=self.skf_dir,
        )
        self.assertEqual(bs.energies.shape, (2, NPOINTS, 34))
        self.assertAlmostEqual(bs._reference, -5.91932597, places=4)

        # check saved files
        for filename in DFTB_OUTFILES_TO_COPY:
            tmp_name = Path(filename)
            res_file = calc_dir / f'{tmp_name.stem}_scf{tmp_name.suffix}'
            self.assertTrue(res_file.exists())

    def test_wrong_fermi_temperature(self):
        si = deepcopy(self.si)
        calc_dir = self.outdir / 'test_W_S'
        with self.assertRaises(AssertionError):
            calc_band(
                system_input=si,
                dftb_atoms_params=self.dftb_atoms_params,
                calc_dir=calc_dir,
                skf_dir=self.skf_dir,
                fermi_temperature=-1,
            )

    def test_wrong_SCCTolerance(self):
        si = deepcopy(self.si)
        calc_dir = self.outdir / 'test_W_S'
        with self.assertRaises(AssertionError):
            calc_band(
                system_input=si,
                dftb_atoms_params=self.dftb_atoms_params,
                calc_dir=calc_dir,
                skf_dir=self.skf_dir,
                SCCTolerance=-1,
            )

    def test_wrong_ShellResolvedSCC(self):
        si = deepcopy(self.si)
        calc_dir = self.outdir / 'test_W_S'
        with self.assertRaises(AssertionError):
            calc_band(
                system_input=si,
                dftb_atoms_params=self.dftb_atoms_params,
                calc_dir=calc_dir,
                skf_dir=self.skf_dir,
                ShellResolvedSCC=-1,
            )


class TestDFTBCalculator_Ni_O(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Data for Ni-O system
        cls.si = SystemInput.from_args(
            structure=INPUTS_DIR / 'structures/NiO.vasp',
            band_structure=INPUTS_DIR / 'band_structures/bs_NiO.json',
            N_val_electrons=24,
        )

        raw_params = json.load(open(INPUTS_DIR / 'dftb_params/params_Ni_O.json'))

        cls.dftb_atoms_params = DftbAtomsParameters.from_dict(raw_params)
        cls.outdir = OUTPUTS_DIR / 'dftb_calc'
        cls.outdir.mkdir(parents=True, exist_ok=True)
        cls.skf_dir = INPUTS_DIR / 'skfs/Ni-O'

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.outdir, ignore_errors=True)
        return super().tearDownClass()

    def test_calc_band_structure_pdos(self):
        calc_dir = self.outdir / 'test_Ni_O'
        bs = calc_band(
            system_input=self.si,
            dftb_atoms_params=self.dftb_atoms_params,
            calc_dir=calc_dir,
            skf_dir=self.skf_dir,
        )
        self.assertEqual(bs.energies.shape, (1, NPOINTS, 13))
        self.assertAlmostEqual(bs._reference, -2.3756762, places=4)

        # check saved files
        for filename in DFTB_OUTFILES_TO_COPY:
            tmp_name = Path(filename)
            res_file = calc_dir / f'{tmp_name.stem}_scf{tmp_name.suffix}'
            self.assertTrue(res_file.exists())

        dos = get_dos(self.dftb_atoms_params, calc_dir, elements=set(self.si.structure.get_chemical_symbols()))
        # 2 for O, 3 for Ni, 1 for total
        all_info = [
            {'element': 'Ni', 'orbital': 's'},
            {'element': 'Ni', 'orbital': 'p'},
            {'element': 'Ni', 'orbital': 'd'},
            {'element': 'O', 'orbital': 's'},
            {'element': 'O', 'orbital': 'p'},
            {'element': 'total'},
        ]

        self.assertEqual(len(dos), 6)
        for raw_dos in dos:
            self.assertIn(raw_dos.info, all_info)
            all_info.pop(all_info.index(raw_dos.info))
        self.assertEqual(len(all_info), 0)

    def test_calc_band_structure_pdos_spin(self):
        si = deepcopy(self.si)
        si.relax_spins = True
        si.initial_spins = [1.7, 0]

        calc_dir = self.outdir / 'test_Ni_O_spin'
        bs = calc_band(
            system_input=si,
            dftb_atoms_params=self.dftb_atoms_params,
            calc_dir=calc_dir,
            skf_dir=self.skf_dir,
        )
        self.assertEqual(bs.energies.shape, (2, NPOINTS, 13))
        self.assertAlmostEqual(bs._reference, -2.375676387, places=4)

        # check saved files
        for filename in DFTB_OUTFILES_TO_COPY:
            tmp_name = Path(filename)
            res_file = calc_dir / f'{tmp_name.stem}_scf{tmp_name.suffix}'
            self.assertTrue(res_file.exists())

        dos = get_dos(self.dftb_atoms_params, calc_dir, elements=set(si.structure.get_chemical_symbols()))
        self.assertEqual(len(dos), 6)
        all_info = [
            {'element': 'Ni', 'orbital': 's'},
            {'element': 'Ni', 'orbital': 'p'},
            {'element': 'Ni', 'orbital': 'd'},
            {'element': 'O', 'orbital': 's'},
            {'element': 'O', 'orbital': 'p'},
            {'element': 'total'},
        ]
        for raw_dos in dos:
            self.assertIn(raw_dos.info, all_info)
            all_info.pop(all_info.index(raw_dos.info))
        self.assertEqual(len(all_info), 0)


class TestDFTBversion(unittest.TestCase):
    def test_version(self):
        version = dftb_version()
        self.assertTrue(version > '21.0')
