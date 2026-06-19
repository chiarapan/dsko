import unittest
from unittest.mock import MagicMock, patch

from dsko.cli.precheck import (
    MIN_DFTB_VERSION,
    MIN_PYLIBXC_VERSION,
    MIN_SKTOOLS_VERSION,
    PACKAGES_AND_MIN_VERSIONS,
    CLICommand,
)


class TestCLICommand(unittest.TestCase):
    def test_add_arguments(self):
        parser_mock = MagicMock()
        CLICommand.add_arguments(parser_mock)
        # Since add_arguments is empty, this test just ensures it doesn't raise errors

    @patch('dsko.cli.precheck.import_module')
    def test_run_success_all_packages(self, mock_import_module):
        # Mock all required packages
        mods = {}
        for package, version in PACKAGES_AND_MIN_VERSIONS:
            mod_mock = MagicMock()
            mod_mock.__version__ = version
            mods[package] = mod_mock

        # Configure import_module to return our mocks
        mock_import_module.side_effect = lambda name: mods.get(name)

        # Mock pylibxc
        pylibxc_mock = MagicMock()
        pylibxc_mock.version = MagicMock()
        pylibxc_mock.version.__version__ = MIN_PYLIBXC_VERSION

        # Mock sktools
        sktools_mock = MagicMock()
        sktools_mock.PACKAGE_VERSION = MIN_SKTOOLS_VERSION

        # Mock dptools
        dptools_mock = MagicMock()
        dptools_mock.__spec__ = MagicMock()

        # Mock DFTB version check
        with patch.dict('sys.modules', {'pylibxc': pylibxc_mock, 'sktools': sktools_mock, 'dptools': dptools_mock}):
            with patch('dsko.cli.precheck.dftb_version', return_value=MIN_DFTB_VERSION):
                CLICommand.run(None)  # args are not used

    @patch('dsko.cli.precheck.import_module')
    def test_package_missing(self, mock_import_module):
        # Simulate import error for a package
        mock_import_module.side_effect = ImportError("Package not found")

        with self.assertRaisesRegex(ValueError, 'Package .* is not installed!'):
            CLICommand.run(None)  # args are not used

    @patch('dsko.cli.precheck.import_module')
    def test_package_outdated_version(self, mock_import_module):
        # Mock first package with outdated version
        package, version = PACKAGES_AND_MIN_VERSIONS[0]
        mod_mock = MagicMock()
        mod_mock.__version__ = '0.1.0'  # Lower version
        mock_import_module.return_value = mod_mock

        with self.assertRaisesRegex(ValueError, f'Package {package} must be at least {version}'):
            CLICommand.run(None)  # args are not used

    def test_sktools_missing(self):
        # Mock all imports except sktools
        original_import = __import__

        def mock_import(name, *args, **kwargs):
            if name == 'sktools':
                raise ImportError("No module named 'sktools'")
            # For all other imports, use the real import function
            return original_import(name, *args, **kwargs)

        with patch('builtins.__import__', mock_import):
            with self.assertRaisesRegex(ValueError, 'Package sktools is not installed!'):
                CLICommand.run(None)

    def test_pylibxc_missing(self):
        # Mock all imports except pylibxc
        original_import = __import__

        def mock_import(name, *args, **kwargs):
            if name == 'pylibxc':
                raise ImportError("No module named 'pylibxc'")
            # For all other imports, use the real import function
            return original_import(name, *args, **kwargs)

        with patch('builtins.__import__', mock_import):
            with self.assertRaisesRegex(ValueError, 'Package pylibxc is not installed!'):
                CLICommand.run(None)

    def test_dptools_missing(self):
        # Mock all imports except dptools

        def mock_find_spec(name, *args, **kwargs):
            if name == 'dptools':
                return None

        with patch('dsko.cli.precheck.find_spec', mock_find_spec):
            with self.assertRaisesRegex(ValueError, 'Package dptools is not installed!'):
                CLICommand.run(None)


if __name__ == '__main__':
    unittest.main()
