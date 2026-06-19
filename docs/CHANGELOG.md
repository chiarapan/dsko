# Changelog

All notable changes to this project will be documented in this file.

## [1.0.1] (2023-08-24)

### Added

- Improved error messages for configuration issues
- Added details in `pyproject.toml` to use `ruff` as a linter.

### Dependencies

- Added `dev` dependencies

### Documentation

- Added comprehensive installation guide
- Included detailed user manual

[1.0.1]: https://gitlab.mpcdf.mpg.de/asamt/dftb-params-optimization/-/tags/v1.0.1

## [1.0.0] - 2024-03-15

### Added

- Initial release of DSKO (DFTB Slater Koster Optimizer)
- Core functionality for optimizing DFTB Hamiltonian parameters
- Command-line interface with multiple subcommands:
  - `help`: Display help for any sub-command
  - `example`: Show examples of DSKO usage
  - `precheck`: Verify package and DFTB version installation
  - `refine`: Merge multiple skgen input files
  - `run`: Optimize DFTB parameters for specific systems
  - `prepare`: Prepare reference band structure
  - `generate`: Generate skf files for known parameterizations
- Support for F-orbital calculations
- Optimizable eigenvalues and U parameters
- Bayesian Optimization integration
- Comprehensive test suite
- Example configurations and documentation

### Changed

- Improved DFTB calculator implementation with spin support
- Enhanced energy difference checking for spins up and down
- Optimized Hubbard U and eigenvalues calculation process
- Added exponents and power to OnecenterParameters for each element
- Added exponents to TwocenterParameters for each element

### Fixed

- DFTB calculator issues with band structure calculation after SCF
- Energy difference checking for spins up and down
- Parameter generation efficiency improvements

### Documentation

- Added comprehensive installation guide
- Included detailed user manual
- Added examples documentation
- Created command-line tool documentation

[1.0.0]: https://gitlab.mpcdf.mpg.de/asamt/dftb-params-optimization/-/tags/v1.0.0
