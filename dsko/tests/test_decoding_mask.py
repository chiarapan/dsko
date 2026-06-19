import unittest
from pathlib import Path

from ase.io.jsonio import read_json
from ase.spectrum.band_structure import BandStructure

from dsko.common.decoding_mask import DecodingMask, Spin

INPUTS_DIR = Path(__file__).parent / "inputs"


class TestDecodingMask_ZnO(unittest.TestCase):
    def setUp(self):
        self.bs: BandStructure = read_json(INPUTS_DIR / 'band_structures/bs_wz_ZnO.json')
        self.N_val_e = 36  # 2*12 Zn + 2*6 O

    def test_decode_with_default_mask(self):
        dm1 = DecodingMask()
        x = dm1(self.bs, N_val_e=self.N_val_e)
        N = 120  # 20 energy levels * 6 special points
        self.assertEqual(x.shape, ((N + 1) * N / 2,))
        self.assertAlmostEqual(x[0], 0.0, places=4)
        self.assertAlmostEqual(x[1], 0.6482, places=4)
        self.assertAlmostEqual(x[2], 12.294, places=4)

        # Special points
        # Here it is empty because the default mask is used
        self.assertEqual(dm1.all_special_points, [])

    def test_decode_dict_mask(self):
        mask = {'G': [2], 'M': [1, 2, 3]}
        dm2 = DecodingMask(mask)
        x = dm2(self.bs, self.N_val_e)
        self.assertEqual(x.shape, (6,))
        self.assertAlmostEqual(x[0], 0.5196, places=4)

        # Special points
        self.assertEqual(dm2.all_special_points, ['G', 'M'])
        self.assertEqual(
            dm2.all_points, [('G', Spin.none, 2), ('M', Spin.none, 1), ('M', Spin.none, 2), ('M', Spin.none, 3)]
        )

    def test_decode_list_mask(self):
        mask = [['G_0', 'M_1']]
        dm3 = DecodingMask(mask)
        x = dm3(self.bs, self.N_val_e)
        self.assertEqual(x.shape, (1,))
        self.assertAlmostEqual(x[0], 5.63, places=4)

        # Special points
        self.assertEqual(dm3.all_special_points, ['G', 'M'])
        self.assertEqual(dm3.all_points, [('G', Spin.none, 0), ('M', Spin.none, 1)])


class TestDecodingMask_WS2(unittest.TestCase):
    def setUp(self):
        self.bs: BandStructure = read_json(INPUTS_DIR / 'band_structures/bs_mp-9813.json')
        self.N_val_e = 26  # 14 W + 2 * 6 S

    def test_decode_with_default_mask(self):
        dm = DecodingMask()
        x = dm(band_structure=self.bs, N_val_e=self.N_val_e)
        N = 15 * 8  # 15 energy levels * 8 symmetry-inequivalent special points
        self.assertEqual(x.shape, ((N + 1) * N / 2,))
        self.assertAlmostEqual(x[0], 0.0, places=4)
        self.assertAlmostEqual(x[1], 35.7241, places=4)
        self.assertAlmostEqual(x[2], 35.7414, places=4)

    def test_decode_dict_mask(self):
        mask = {'G': [2], 'L': [1, 2, 3]}
        dm = DecodingMask(mask)
        x = dm(band_structure=self.bs, N_val_e=self.N_val_e)
        self.assertEqual(x.shape, (6,))
        self.assertAlmostEqual(x[0], 0.1766, places=4)

    def test_decode_list_mask(self):
        mask = [['G_0', 'L_1']]
        dm = DecodingMask(mask)
        x = dm(band_structure=self.bs, N_val_e=self.N_val_e)
        self.assertEqual(x.shape, (1,))
        self.assertAlmostEqual(x[0], 3.3489, places=4)


class TestDecodingMask_SpinPolarized_NiO(unittest.TestCase):
    def setUp(self):
        self.bs: BandStructure = read_json(INPUTS_DIR / 'band_structures/bs_NiO.json')
        self.N_val_e = 16

    def test_decode_list_mask(self):
        mask = [
            ["G_u_0", "G_d_1"],
            ["G_0", "X_0"],
            ["X_0", "W_0"],
            ["W_0", "G_1"],
            ["G_0", "L_0"],
            ["G_1", "L_0"],
            ["G_0", "G_-1"],
            ["K_0", "K_-1"],
            ["G_2", "G_1"],
        ]

        dm = DecodingMask(mask)
        x = dm(band_structure=self.bs, N_val_e=self.N_val_e)
        # 8*2 for points without specified spin (both taken) + 1 for specific spin
        self.assertEqual(len(x), 17)

        # Special points
        ref_sps = sorted(['G', 'X', 'W', 'L', 'K'])
        self.assertEqual(dm.all_special_points, ref_sps)
        ref_points = sorted(
            [
                ('G', Spin.none, -1),
                ('G', Spin.up, 0),
                ('G', Spin.dn, 1),
                ('G', Spin.none, 0),
                ('G', Spin.none, 1),
                ('X', Spin.none, 0),
                ('W', Spin.none, 0),
                ('L', Spin.none, 0),
                ('K', Spin.none, -1),
                ('K', Spin.none, 0),
                ('G', Spin.none, 2),
            ]
        )
        self.assertEqual(dm.all_points, ref_points)

    def test_wrong_list_mask(self):
        mask = [
            ["G_Y", "G_X"],
        ]

        with self.assertRaises(ValueError):
            DecodingMask(mask)


class TestDecodingMask_Si(unittest.TestCase):
    def setUp(self):
        self.bs: BandStructure = read_json(INPUTS_DIR / 'band_structures/bs_Si_diamond.json')
        self.N_val_e = 8

    def test_decode_list_mask(self):
        mask = [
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

        dm = DecodingMask(mask)
        x = dm(band_structure=self.bs, N_val_e=self.N_val_e)

        # 9 for points without specified spin
        self.assertEqual(len(x), 9)

        # Special points
        ref_sps = sorted(['G', 'X', 'W', 'L'])
        self.assertEqual(dm.all_special_points, ref_sps)
        ref_points = sorted(
            [
                ('G', Spin.none, 0),
                ('G', Spin.none, 1),
                ('G', Spin.none, -3),
                ('X', Spin.none, 1),
                ('X', Spin.none, -3),
                ('L', Spin.none, 1),
                ('L', Spin.none, -2),
                ('L', Spin.none, -3),
                ('W', Spin.none, 0),
                ('W', Spin.none, -3),
            ]
        )
        self.assertEqual(dm.all_points, ref_points)


if __name__ == '__main__':
    unittest.main()
