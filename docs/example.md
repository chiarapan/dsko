# Examples

## List of examples

| Example  | Description |
|----------|-------------|
| `01_Zn` | Simplest example with Zn, where we optimize only wavefunction (wf) confinement, which has a form of a power law function. |
| `02_Zn_O` | Simplest example with Zn and O species. Their wf and density confinements are the objects of optimization. Both of them have a form of Woods-Saxon functions. |
| `03_several_systems` | Example with several input systems. The same as example `02_Zn_O`, but with additional input structure provided. |
| `04_spin_polarized_Zn` | Example with spin-polarized Zn. Structure is the same as in example `01_Zn`, but band structure is spin-polarized. Thus, a few new parameters are added to the input file. |
| `05_Zn_with_bounds` | Example with Zn, where we optimize only wf confinement with parameter bounds set. |
| `06_Zn_with_reference` | Example with Zn, where we optimize parameters to be as close as possible to the reference values. It only takes into account values that are set in the target values. |
| `07_mio_Zn_extended` | Example with Zn, where we optimize wf and density confinements, but also take the values for O from the MIO set. |
| `08_extended_basis_Si` | Example with Si, where we set an extended basis set - we take into account 3d orbitals. |
| `09_bo_optimization` | Example with Zn, the same as `01_Zn` but using Bayesian optimization. |
| `10_bs_and_dos_Si`  | Example with Si that performs both band structure (BS) and total density of states (DOS) optimization. |

To copy a specific example, please run:

```bash
dsko example -e ID
```

where `ID` is the number of the example.
