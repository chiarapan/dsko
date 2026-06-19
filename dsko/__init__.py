'''
dsko is a package for training and refining DFTB Slater-Koster parameters.
'''

try:
    from importlib.metadata import version

    __version__ = version("dsko")
except ImportError:
    __version__ = "unknown"
