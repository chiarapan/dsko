import shutil
import unittest
from pathlib import Path

from dsko.common import prepare_calc_dir


class TestPrepareCalcDir(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path.cwd() / 'test_calc_dir'
        self.test_dir.mkdir(exist_ok=True)

    def tearDown(self):
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)

    def test_prepare_calc_dir(self):
        calc_dir = prepare_calc_dir(self.test_dir)
        self.assertTrue(calc_dir.exists())
        self.assertTrue(calc_dir.is_dir())
        self.assertTrue(calc_dir.parent == self.test_dir / 'calc_folds')

    def test_invalid_directory(self):
        with self.assertRaises(AssertionError):
            prepare_calc_dir(Path('/invalid/path'))


if __name__ == '__main__':
    unittest.main()
