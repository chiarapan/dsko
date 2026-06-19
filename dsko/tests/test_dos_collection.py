import unittest
from pathlib import Path

import numpy as np
from scipy.stats import wasserstein_distance

from dsko.common.dos_collection import (
    align_dos,
    compare_dos,
    integrate_up_to_fermi,
    plot_diff_dos,
)


class TestDOSCollection(unittest.TestCase):
    def setUp(self):
        # Create sample DOS data for testing
        self.energy1 = np.linspace(-10, 10, 100)
        self.dos1 = np.exp(-(self.energy1**2))
        self.energy2 = np.linspace(-10, 10, 100)
        self.dos2 = np.exp(-(self.energy2**2)) * 1.1  # Slightly different DOS
        self.fermi_energy = 0.0

    def test_compare_dos(self):
        # Test compare_dos function
        result = compare_dos(self.energy1, self.dos1, self.energy2, self.dos2)
        expected_result = wasserstein_distance(
            self.energy1, self.energy1, self.dos1 / np.sum(self.dos1), self.dos2 / np.sum(self.dos2)
        )
        self.assertAlmostEqual(result, expected_result, places=4)

    def test_compare_dos_identical(self):
        # Test compare_dos function with identical DOS
        result = compare_dos(self.energy1, self.dos1, self.energy1, self.dos1)
        self.assertAlmostEqual(result, 0.0, places=4)

    def test_compare_dos_different(self):
        # Test compare_dos function with completely different DOS
        dos3 = np.zeros_like(self.dos1)
        result = compare_dos(self.energy1, self.dos1, self.energy1, dos3)
        self.assertGreater(result, 0.0)

    def test_align_dos(self):
        # Test align_dos function
        aligned_energy, aligned_dos, shift = align_dos(self.energy1, self.dos1, self.energy2, self.dos2)
        self.assertEqual(len(aligned_energy), len(self.energy1))
        self.assertEqual(len(aligned_dos), len(self.dos1))
        self.assertIsInstance(shift, float)

    def test_integrate_up_to_fermi(self):
        # Test integrate_up_to_fermi function
        integral = integrate_up_to_fermi(self.energy1, self.dos1, self.fermi_energy)
        self.assertIsInstance(integral, float)
        self.assertGreater(integral, 0.0)

    def test_plot_diff_dos(self):
        # Test plot_diff_dos function
        filename_template = Path("/tmp/test_dos_plot")
        plot_diff_dos(self.energy1, self.dos1, self.energy2, self.dos2, filename_template, ref_fermi=self.fermi_energy)
        self.assertTrue(filename_template.with_suffix('.pdf').exists())
        self.assertTrue(filename_template.with_suffix('.png').exists())


if __name__ == '__main__':
    unittest.main()
