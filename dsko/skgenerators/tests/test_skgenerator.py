import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from dsko.skgenerators import SkGenerator, get_sk_generator


class TestGetSkGenerator(unittest.TestCase):
    def test_get_hotcent_generator(self):
        Hotcent = get_sk_generator('hotcent')
        self.assertIsNotNone(Hotcent)
        self.assertEqual(Hotcent.__name__, 'Hotcent')

    def test_get_skprogs_generator(self):
        SkProgs = get_sk_generator('skprogs')
        self.assertIsNotNone(SkProgs)
        self.assertEqual(SkProgs.__name__, 'SkProgs')

    def test_get_unknown_generator(self):
        with self.assertRaises(NotImplementedError):
            get_sk_generator('unknown')


class TempSkGenerator(SkGenerator):
    def __init__(self, dftb_model, verbose):
        super().__init__(dftb_model, verbose)

    def prepare(self, *args, **kwargs):
        raise NotImplementedError('This method must be implemented in the child class!')

    def generate_skf(self, *args, **kwargs):
        raise NotImplementedError('This method must be implemented in the child class!')

    def prepare_skf_dir(self, all_elements, opt_elements, calc_dir):
        skf_dir = calc_dir / 'skf'
        skf_dir.mkdir(exist_ok=True)
        for el1 in all_elements:
            for el2 in all_elements:
                skf_file = skf_dir / f'{el1}-{el2}.skf'
                skf_file.touch()
                skf_file = skf_dir / f'{el2}-{el1}.skf'
                skf_file.touch()
        return skf_dir


class TestSkGenerator(unittest.TestCase):
    def setUp(self):
        self.dftb_model = 'dftb2'
        self.verbose = False
        self.sk_generator = TempSkGenerator(self.dftb_model, self.verbose)
        self.calc_dir = Path.cwd() / 'calc_dir'
        self.calc_dir.mkdir(exist_ok=True)
        self.all_elements = ['H', 'O']
        self.opt_elements = ['H']

    def tearDown(self):
        if self.sk_generator.pre_calculation_dir.is_dir():
            shutil.rmtree(self.sk_generator.pre_calculation_dir)
        if self.calc_dir.is_dir():
            shutil.rmtree(self.calc_dir)

    def test_prepare_skf_dir(self):
        skf_dir = self.sk_generator.prepare_skf_dir(self.all_elements, self.opt_elements, self.calc_dir)
        self.assertTrue(skf_dir.is_dir())
        self.assertTrue((skf_dir / 'H-H.skf').exists())
        self.assertTrue((skf_dir / 'O-O.skf').exists())

    def test_check_skf_files(self):
        skf_dir = self.sk_generator.prepare_skf_dir(self.all_elements, self.opt_elements, self.calc_dir)
        self.sk_generator.check_skf_files(self.all_elements, skf_dir)

    def test_dump_params(self):
        params = MagicMock()
        params.to_dict.return_value = {'H': {}, 'O': {}}
        self.sk_generator.dump_params(params, self.calc_dir)
        params_file = self.calc_dir / 'params.json'
        self.assertTrue(params_file.is_file())
        with params_file.open('r') as f:
            data = json.load(f)
        self.assertEqual(data, {'H': {}, 'O': {}})

    def test_prepare(self):
        with self.assertRaises(NotImplementedError):
            self.sk_generator.prepare()

    def test_generate_skf(self):
        with self.assertRaises(NotImplementedError):
            self.sk_generator.generate_skf()


class TestSkGenerator2:
    @pytest.fixture
    def mock_generator(self):
        # Create a concrete implementation of the abstract class for testing
        class ConcreteSkGenerator(SkGenerator):
            def prepare(self, *args, **kwargs):
                pass

            def generate_skf(self, *args, **kwargs):
                pass

        return ConcreteSkGenerator(dftb_model='dftb2')

    def test_prepare_skf_dir_creates_folder(self, mock_generator):
        """Test that prepare_skf_dir creates the skf folder"""
        with tempfile.TemporaryDirectory() as tmpdir:
            calc_dir = Path(tmpdir)
            skf_dir = mock_generator.prepare_skf_dir(['H', 'C'], ['H'], calc_dir)
            assert skf_dir.exists()
            assert skf_dir == calc_dir / 'skf'

    def test_prepare_skf_dir_with_existing_skfs(self, mock_generator):
        """Test symlinks are created correctly for core skf files"""
        with tempfile.TemporaryDirectory() as tmpdir:
            calc_dir = Path(tmpdir)

            # Create mock skf files in pre_calculation_dir
            mock_generator.pre_calculation_dir.mkdir(parents=True, exist_ok=True)
            skf_file = mock_generator.pre_calculation_dir / "C-C.skf"
            with open(skf_file, 'w') as f:
                f.write("Mock SKF content")

            # Test with H as optimized element, C as non-optimized
            skf_dir = mock_generator.prepare_skf_dir(['H', 'C'], ['H'], calc_dir)

            # Verify symlink was created for C-C.skf
            assert (skf_dir / "C-C.skf").is_symlink()
            assert (skf_dir / "C-C.skf").resolve() == skf_file.resolve()

    def test_prepare_skf_dir_with_multiple_elements(self, mock_generator):
        """Test with multiple elements"""
        with tempfile.TemporaryDirectory() as tmpdir:
            calc_dir = Path(tmpdir)

            # Create mock skf files in pre_calculation_dir
            pre_calc_dir = mock_generator.pre_calculation_dir
            pre_calc_dir.mkdir(parents=True, exist_ok=True)

            # Create skf files for non-optimized elements
            for pair in ["O-O", "O-N", "N-O", "N-N"]:
                skf_file = pre_calc_dir / f"{pair}.skf"
                with open(skf_file, 'w') as f:
                    f.write(f"Mock SKF content for {pair}")

            # Test with C, H as optimized elements, O, N as non-optimized
            skf_dir = mock_generator.prepare_skf_dir(['C', 'H', 'O', 'N'], ['C', 'H'], calc_dir)

            # Verify all expected symlinks were created
            for pair in ["O-O", "O-N", "N-O", "N-N"]:
                link_path = skf_dir / f"{pair}.skf"
                assert link_path.is_symlink()
                assert link_path.resolve() == (pre_calc_dir / f"{pair}.skf").resolve()

            # Verify no symlinks for optimized elements
            for pair in ["C-C", "C-H", "H-C", "H-H"]:
                assert not (skf_dir / f"{pair}.skf").exists()

    def test_prepare_skf_dir_with_no_skf_files(self, mock_generator):
        """Test behavior when no skf files exist in pre_calculation_dir"""
        with tempfile.TemporaryDirectory() as tmpdir:
            calc_dir = Path(tmpdir)

            # Clear pre_calculation_dir to make sure no skf files exist
            if mock_generator.pre_calculation_dir.exists():
                shutil.rmtree(mock_generator.pre_calculation_dir)
            mock_generator.pre_calculation_dir.mkdir()

            # Should create skf dir but not create any symlinks
            skf_dir = mock_generator.prepare_skf_dir(['C', 'H'], ['C'], calc_dir)

            assert skf_dir.exists()
            assert len(list(skf_dir.glob('*.skf'))) == 0

    def test_prepare_skf_dir_with_invalid_calc_dir(self, mock_generator):
        """Test that an error is raised when calc_dir is not a directory"""
        with tempfile.TemporaryDirectory() as tmpdir:
            invalid_path = Path(tmpdir) / "nonexistent"

            with pytest.raises(AssertionError, match=f"The path {invalid_path} is not a directory!"):
                mock_generator.prepare_skf_dir(['C', 'H'], ['C'], invalid_path)

    def test_prepare_skf_dir_with_missing_skf_file(self, mock_generator):
        """Test that an error is raised when a referenced skf file doesn't exist"""
        with tempfile.TemporaryDirectory() as tmpdir:
            calc_dir = Path(tmpdir)

            # Create pre_calculation_dir with one skf file but not others
            pre_calc_dir = mock_generator.pre_calculation_dir
            pre_calc_dir.mkdir(parents=True, exist_ok=True)

            # Only create N-N.skf, but not O-O.skf
            with open(pre_calc_dir / "N-N.skf", 'w') as f:
                f.write("Mock SKF content")

            # Should raise an error when trying to create symlinks
            with pytest.raises(AssertionError, match="does not exist"):
                mock_generator.prepare_skf_dir(['N', 'O'], [], calc_dir)


if __name__ == '__main__':
    unittest.main()
