# Installation

## Pre-requisites

> [!IMPORTANT]
> **ALL** of the following packages and binaries must be installed to run the code properly

- Python version must be `>=3.10`
- install `numpy` and `scipy` libraries via `pip install numpy scipy`
- install `libxc` library (needed for `skprogs`) following [this documentation](https://github.com/dftbplus/skprogs#building-libxc-from-source)
- install `pylibxc` python library. To install `pylibxc`, just run `pip install .` from the `libxc` repository root directory.
- install `skprogs` code - the main package that generates `skf` files.
 Download from this [repository](https://github.com/dftbplus/skprogs) and follow [this instruction](https://github.com/dftbplus/skprogs?tab=readme-ov-file#building-from-source)
 **DO NOT FORGET** to run `source path/to/skprogs/bin/skprogs-activate.sh`
- install `DFTB+` code from the [DFTB repository](https://dftbplus.org)
- install `dp_tools` python library from the [DFTB git repo](https://github.com/dftbplus/dftbplus/tree/main/tools/dptools). Needs to work with DOS.

> [!NOTE]
> It would be better to install `libxc` and `skprogs` with [Intel compilers](https://www.intel.com/content/www/us/en/developer/tools/oneapi/dpc-compiler.html).

> [!NOTE]
> When installing `skprogs` with the `-DTOOLCHAIN=gnu` key, be sure you specify paths to `LAPACK` and `SCALAPACK` libraries in the `sys/gnu.cmake` file. The same applies to the `-DTOOLCHAIN=intel` key - update the `sys/intel.cmake` file.

<!-- > [!IMPORTANT]
> Check carefully whether the `libxc` library is installed correctly (directory where you installed library is in `$LD_LIBRARY_PATH`)
> and command `python3 -c "import pylibxc"` does not return an error -->

## Installation itself

1. Clone the repository to your local machine
2. Go to the directory with the code (`cd dsko`)
3. Install the required dependencies by running

```bash
pip install .
```

## Setting environment variables

**DSKO** is using [Atomic Simulation Environment (ASE) library](https://wiki.fysik.dtu.dk/ase/index.html),
thus, the user needs to set environment variables to run DFTB+.

The default command that ASE uses to start DFTB+ is `dftb+ > PREFIX.out`. You can change this command by setting the `ASE_DFTB_COMMAND` environment variable, e.g.:

```bash
export ASE_DFTB_COMMAND="/path/to/dftb+ > PREFIX.out"
```

## Testing

DSKO project uses `pytest` for testing. Thus, be sure you install it before running tests.

To check whether all packages are installed correctly, please run:

```bash
dsko precheck
```

To run all unit and integration tests from the project root folder, please run:

```bash
pytest .
```

If you want to run tests in parallel mode, install the `pytest-xdist` python library
and run tests like `pytest -n N .`, where `N` is the number of parallel jobs.

For a first run - please, follow [this instructions](./../README.md#first-run)
