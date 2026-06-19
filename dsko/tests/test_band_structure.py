import shutil
import unittest
from copy import copy
from pathlib import Path

import numpy as np
from ase.io import read
from ase.io.jsonio import read_json
from ase.spectrum.band_structure import BandStructure as BS

from dsko.common.bandstructure import align_band_structure, plot_diff_bands
from dsko.common.decoding_mask import DecodingMask

INPUTS_DIR = Path(__file__).parent / "inputs"
OUTPUTS_DIR = Path.cwd() / 'outputs'


class TestBandStructure_ZnO(unittest.TestCase):
    '''
    Test for non-magnetic band structure of ZnO
    '''

    @classmethod
    def setUpClass(cls):
        cls.atoms = read(INPUTS_DIR / 'structures/wz_ZnO.vasp')
        cls.bs: BS = read_json(INPUTS_DIR / 'band_structures/bs_wz_ZnO.json')
        cls.N_val_e = 36

    @classmethod
    def tearDownClass(cls):
        pass

    def test_align_band_structure_without_label(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e)
        self.assertAlmostEqual(bs._reference, self.bs._reference, places=4)

    def test_diff_band_structures(self):
        bs1 = BS(**self.bs.todict())
        bs2 = BS(**self.bs.todict())
        mask = DecodingMask([['G_0', 'G_1']])
        d = mask.diff(bs1, bs2, self.N_val_e, self.N_val_e)
        self.assertAlmostEqual(d, 0.0, places=4)

    def test_wrong_diff_band_structures(self):
        bs1 = BS(**self.bs.todict())
        bs_bcc_Li = read_json(INPUTS_DIR / 'band_structures/bs_bcc_Li.json')
        N_val_e_bcc_Li = 3
        mask = DecodingMask([['G_0', 'G_1']])
        value = mask.diff(bs1, bs_bcc_Li, self.N_val_e, N_val_e_bcc_Li)
        self.assertAlmostEqual(value, np.inf, places=4)

    def test_align_with_fermi_label_G(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e, fermi_label='G')
        self.assertAlmostEqual(bs._reference, self.bs._reference, places=4)

    def test_align_with_fermi_label_H(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e, fermi_label='H')
        REF_VALUE = 5.7145
        self.assertAlmostEqual(bs._reference, REF_VALUE, places=4)

    def test_twice_call(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e, fermi_label='G')
        first_ref = copy(bs._reference)
        bs = align_band_structure(bs, self.N_val_e, fermi_label='G')
        second_ref = bs._reference
        self.assertAlmostEqual(first_ref, second_ref, places=4)


class TestBandStructure_NiO(unittest.TestCase):
    '''
    Test for magnetic band structure of NiO
    '''

    @classmethod
    def setUpClass(cls):
        cls.atoms = read(INPUTS_DIR / 'structures/NiO.vasp')
        cls.bs: BS = read_json(INPUTS_DIR / 'band_structures/bs_NiO.json')
        cls.N_val_e = 16

        cls.L_reference = -0.46388134
        cls.G_reference = -1.66448134

    @classmethod
    def tearDownClass(cls):
        pass

    def test_align_without_label(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e)
        self.assertAlmostEqual(bs._reference, 0.0, places=4)

    def test_diff_band_structures(self):
        bs1 = BS(**self.bs.todict())
        bs2 = BS(**self.bs.todict())
        mask = DecodingMask([['G_0', 'G_1']])
        d = mask.diff(bs1, bs2, self.N_val_e, self.N_val_e)
        self.assertAlmostEqual(d, 0.0, places=4)

    def test_align_with_fermi_label_G(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e, fermi_label='G')
        self.assertAlmostEqual(bs._reference, self.G_reference, places=4)

    def test_align_with_fermi_label_L(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e, fermi_label='L')
        self.assertAlmostEqual(bs._reference, self.L_reference, places=4)

    def test_twice_call(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e, fermi_label='G')
        first_ref = copy(bs._reference)
        bs = align_band_structure(bs, self.N_val_e, fermi_label='G')
        second_ref = bs._reference
        self.assertAlmostEqual(first_ref, second_ref, places=4)


class TestBandStructure_Si(unittest.TestCase):
    '''
    Test for non-magnetic band structure of Si
    '''

    @classmethod
    def setUpClass(cls):
        cls.atoms = read(INPUTS_DIR / 'structures/Si_diamond.traj')
        cls.bs: BS = read_json(INPUTS_DIR / 'band_structures/bs_Si_diamond.json')
        cls.N_val_e = 8

    @classmethod
    def tearDownClass(cls):
        pass

    def test_align_band_structure_without_label(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e)
        self.assertAlmostEqual(bs._reference, 0.0, places=4)

    def test_diff_band_structures(self):
        bs1 = BS(**self.bs.todict())
        bs2: BS = read_json(INPUTS_DIR / 'band_structures/bs_Si2.json')
        mask = DecodingMask(
            [
                ["G_0", "G_1"],
                ["G_0", "G_-3"],
                ["G_0", "X_1"],
                ["G_0", "X_-3"],
                ["G_0", "L_1"],
                ["G_0", "L_-2"],
                ["G_0", "L_-3"],
                ["G_0", "W_0"],
                ["G_0", "W_-3"],
            ]
        )

        d = mask.diff(bs1, bs2, self.N_val_e, self.N_val_e)
        self.assertAlmostEqual(d, 0.291276, places=4)

    def test_align_with_fermi_label_G(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e, fermi_label='G')
        self.assertAlmostEqual(bs._reference, 0.0, places=4)

    def test_align_with_fermi_label_L(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e, fermi_label='L')
        self.assertAlmostEqual(bs._reference, -1.190699, places=4)

    def test_twice_call(self):
        bs = BS(**self.bs.todict())
        bs = align_band_structure(bs, self.N_val_e, fermi_label='G')
        first_ref = copy(bs._reference)
        bs = align_band_structure(bs, self.N_val_e, fermi_label='G')
        second_ref = bs._reference
        self.assertAlmostEqual(first_ref, second_ref, places=4)


class TestBandStructure_plot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bs: BS = read_json(INPUTS_DIR / 'band_structures/bs_Si_diamond.json')
        cls.workdir = OUTPUTS_DIR / 'test_plot'
        cls.workdir.mkdir(exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.workdir)

    def test_plot_diff_bands(self):
        bs2: BS = read_json(INPUTS_DIR / 'band_structures/bs_Si2.json')

        plot_diff_bands(self.bs, bs2, self.workdir / 'test_diff_Si')

        self.assertTrue((self.workdir / 'test_diff_Si.png').exists())
        self.assertTrue((self.workdir / 'test_diff_Si.pdf').exists())
