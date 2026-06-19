from importlib import import_module
from importlib.util import find_spec

from dsko.calculators.dftb import _check_version as dftb_version

PACKAGES_AND_MIN_VERSIONS = [
    # ('package_name', 'min_version'),
    ('ase', '3.23.0'),
    ('hsd', '0.1'),
    ('hotcent', '2.0.0'),
]

MIN_PYLIBXC_VERSION = '6.2.2'
MIN_SKTOOLS_VERSION = '0.3'
MIN_DFTB_VERSION = '21.0'


class CLICommand:
    '''Precheck packages and DFTB version.'''

    @staticmethod
    def add_arguments(parser) -> None:
        pass

    @staticmethod
    def run(args) -> None:
        for package, version in PACKAGES_AND_MIN_VERSIONS:
            try:
                mod = import_module(package)
            except ImportError:
                raise ValueError(f'Package {package} is not installed!')
            if mod.__version__ < version:
                raise ValueError(f'Package {package} must be at least {version}')

        # pylibxc is not in PACKAGES_AND_MIN_VERSIONS because it does not have __version__ attribute
        try:
            import pylibxc

            if pylibxc.version.__version__ < MIN_PYLIBXC_VERSION:
                raise ValueError(f'Package pylibxc must be at least {MIN_PYLIBXC_VERSION}')
        except ImportError:
            raise ValueError('Package pylibxc is not installed!')

        # Sktools is not in PACKAGES_AND_MIN_VERSIONS because it does not have __version__ attribute
        try:
            from sktools import PACKAGE_VERSION

            if PACKAGE_VERSION < '0.3':
                raise ValueError('Package sktools must be at least 0.3')
        except ImportError:
            raise ValueError('Package sktools is not installed!')

        if dftb_version() < MIN_DFTB_VERSION:
            raise ValueError(f'DFTB version must be at least {MIN_DFTB_VERSION}')

        dptools_spec = find_spec('dptools')
        if dptools_spec is None:
            raise ValueError('Package dptools is not installed!')

        print('Everything work properly and you are good to go!\n Let\'s dsko!')
