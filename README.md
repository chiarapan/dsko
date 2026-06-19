<h1 align="center">
  <picture>
    <!-- <img alt="Logo" src="./docs/assets/dsco_logo_black.svg" height="180"> -->
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/gifs/white.gif" height="180">
    <img alt="Logo" src="./docs/assets/gifs/black.gif" height="180">
  </picture>
</h1>

<h4 align="center">

[![Requires Python 3.10+](https://img.shields.io/badge/python-3.10+-blue)](https://python.org/downloads)
[![pipeline status](https://gitlab.mpcdf.mpg.de/fhi-theory/DSKO/badges/main/pipeline.svg)](https://gitlab.mpcdf.mpg.de/fhi-theory/DSKO/-/commits/main)
[![coverage](https://gitlab.mpcdf.mpg.de/fhi-theory/DSKO/badges/main/coverage.svg)](https://gitlab.mpcdf.mpg.de/fhi-theory/DSKO/-/commits/main)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/charliermarsh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
<!-- [![PyPI Downloads](https://img.shields.io/pypi/dm/pymatgen?logo=pypi&logoColor=white&color=blue&label=PyPI)](https://pypi.org/project/pymatgen) -->
<!-- [![Paper](https://img.shields.io/badge/J.ComMatSci-2012.10.028-blue?logo=elsevier&logoColor=white)](https://doi.org/10.1016/j.commatsci.2012.10.028) -->

</h4>

**DSKO (DFTB Slater Koster Optimizer)** is a Python-based tool that optimizes the parameters of
a DFTB (Density Functional Tight Binding) Hamiltonian to match the reference electronic properties of a given material.
The tool uses a genetic algorithm to optimize the Hamiltonian parameters by
minimizing the difference between the reference electronic properties and
those calculated using DFTB with the optimized parameters.

## Installation

See the [installation guide](./docs/installation.md) for detailed instructions and prerequisites.

## Command line tools

> [!NOTE]
> Each subcommand below links to its specific documentation

DSKO operations are performed using the syntax `dsko {sub-command}`, where `sub-command` can be:

| Sub-command | Description |
|-------------|-------------|
| help                              | Display help for any sub-command |
| [example](./docs/example.md)      | Show examples of DSKO usage and copy a specific example to the current folder |
| [precheck](./docs/precheck.md)    | Verify that packages and DFTB version are properly installed before optimization |
| [refine](./docs/refine.md)        | Merge multiple skgen input files into one |
| [run](./docs/usage.md)            | Optimize DFTB parameters for specific systems |
| [prepare](./docs/prepare.md)      | Prepare reference band structure to properly specify `decoding_mask` |
| [generate](./docs/generate.md)    | Generate skf files for known parameterization sets like `mio` or `3ob` |

## Getting Started

### 1. Verify Installation

```bash
dsko precheck
```

This command verifies that all required packages are correctly installed and available.

### 2. Set Up an Example

```bash
dsko example -e 1
```

This command copies the first example to your current directory. To see all available examples, run `dsko example --list`.

### 3. Prepare the Decoding Mask

```bash
dsko prepare -c input.yaml
```

This generates visualization files named `dm_{name_of_the_system}.png` that show which points have been selected in the `decoding_mask` and whether they accurately represent the band structure as expected.

If needed, adjust the `input.yaml` file according to the [user manual](./docs/usage.md).

### 4. Run the Optimization

```bash
dsko run -c input.yaml
```

> [!NOTE]
> If you encounter error messages like the one below, it indicates that your parametrization is far from optimal. The cost value `10000` is assigned as a default large penalty value:
> ```
> Abort(1) on node 0 (rank 0 in comm 0): application called MPI_Abort(MPI_COMM_WORLD, 1) - process 0
> Error in grid_search_band for band structure calculation!
> Dir params_2a3aa6c5 Calculator "dftb" failed with command "dftb+ > scf_simple_Zn.out" failed in dsko/examples/05_Zn_with_bounds/res_simple_Zn_with_bounds/calc_folds/params_2a3aa6c5/dftb_calculations with error code 1
> Calculation folder: params_2a3aa6c5
> Total cost: 10000.0
> ```

### 5. Analyze the Results

After optimization completes, you'll find the following files and directories in the output folder:

```bash
.
├── calc_folds/  [Optional]
├── best_results/
├── convergence.png
├── input.yaml
├── out.dat
└── results.csv
```

- `convergence.png`: Shows the convergence progress of the optimization. If you don't see a plateau,
  increase the number of steps and restart your calculation.
- `out.dat`: Contains all tunable parameter values and cost components for each system
- `results.csv`: Same information as `out.dat` but in CSV format for easy analysis
- `input.yaml`: A copy of the input file used for this calculation
- `best_results/`: Folder containing the best parametrization:
  - `skf/`: Folder with optimized DFTB parameters
  - `dftb_calculations/`: Folder with the outputs from `DFTB+` runs
  - `comp_*.(png|pdf)`: Visual comparisons between reference and optimized DFTB band structures
  - `params.json`: Details of confinement potentials for wave functions,
      electron density, eigenenergies, and Hubbard values

## Change Log

See [GitLab releases](https://gitlab.mpcdf.mpg.de/fhi-theory/DSKO/-/releases) or [`docs/CHANGELOG.md`](docs/CHANGELOG.md).

## Contributing

Contributions to the DSKO project are welcome. To contribute:

1. Fork the repository
2. Create a new branch for your feature or bug fix
3. Make your changes and commit them
4. Push your changes to your fork
5. Submit a pull request

## License

The DSKO project is licensed under the MIT License. See the LICENSE file for more information.
