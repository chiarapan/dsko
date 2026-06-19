# Configuration file

`DSKO` optimizes the parameters of a DFTB Hamiltonian for a given material.
The input file should be in `.yaml` format and consist of 5 sections:

- [System-related parameters](#systems)
- [Targets](#targets)
- [Bounds](#bounds-optional)
- [Optimizer parameters](#optimizer-required)
- [DFTB-related parameters](#dftb-required)

The project can be run by executing the `dsko run` script. The script takes the path to the `.yaml` file as an argument. For example, the project can be run by executing the following command:

```bash
dsko run -c input.yaml
```

where `input.yaml` is the file that contains the required inputs.

Here is an example of a `.yaml` file containing the required inputs:

```yaml
systems:
  - system1

system1:
  structure: './wz_ZnO.vasp'
  N_val_electrons: 36
  band_structure: './bs_wz_ZnO.json'
  decoding_mask: {'G': [-1, 0, 1, 2], 'M': [-1, 0, 1, 2]}

targets:
  wf_conf: 
    Zn: 'ws'
    O: 'ws'

bounds:
  wf_conf:
    Zn: { "r0": [1.7, 2.5], "s": [2, 12.5] }
    O: { "r0": [3.0, 6.0], "s": [3.1, 5.2] }

optimizer:
  type: "pso"
  n_iters: 20
  n_particles: 64
  n_jobs: 16

dftb:
  model: 'dftb3'
  params_type: 'mio'
  skgenerator:
    type: 'hotcent'
    xc: 'GGA_X_PBE+GGA_C_PBE'
    superposition: 'potential'

outdir: 'results'
```

## Systems

Users must specify inputs for each system, where the required parameters are:

- `structure`
- `N_val_electrons`
- `band_structure` and/or `dos_data`
  - `decoding_mask` for the band structure (optional, but highly recommended)

### Structure (Required)

The `structure` field specifies the path to the file containing the geometry of the reference structure.
The `structure` field must be a string.

### Number of valence electrons (Required)

The `N_val_electrons` field specifies the total number of valence electrons in the `structure`.
This is important to decode and properly evaluate differences between the reference band structure
and the band structure calculated using the optimized Hamiltonian.

**NOTE:** Ensure that you obtain reference `band_structure` and `dos_data` using the same *ab initio* code and the same set of pseudopotentials.

### Band structures (Required)

The `band_structure` field specifies the path to the `json` file containing the reference band structure for the `structure`.
The `json` format was chosen for the simplicity of obtaining band structures using the [ASE](https://wiki.fysik.dtu.dk/ase/index.html) Python package.

#### Decoding mask (Highly recommended)

The `decoding_mask` field specifies the decoding mask for each structure (and band structure) that will be used to decode the band structures.
Each decoding mask must be provided in the form of a dictionary.
The keys of the dictionary must be the names of special points of the band structure.
The values of the dictionary must be lists of integers that specify the indices of the points that will be taken to decode the band structure.

- `0` is the index of HOMO band in the band structure.
- `1` is the index of LUMO band in the band structure.
- A positive number `p` denotes the `p`-th band in the conduction band.

### DOS data

At this moment, the code supports only DOS data obtained by `VASP` or `QE`.
For the `VASP` inputs, inside the `dos_data` you need to specify:

- `dir` - the path to the `vaspout.h5` file.

For the `QE` inputs, inside the `dos_data` you need to specify:

- `prefix` - the prefix you used in your QE calculations (see `prefix` inside your input file for `projwfc.x`)
- `EFermi` - the value of the Fermi level your `SCF QE` calculation evaluated for a reference structure
- `dir` - the path to the folder where your DOS files obtained from QE are stored

## Targets

You must set `targets`, which consist of 3 parts:

1. Keyword of the target. Options include:

   - `wf_conf` - wave functions confinement. Can be different for each valence orbital. **By default**, the same value will be used for all valence orbitals.
   - `dens_conf` - electronic density confinement. Specified only for the atomic species.
   - `U` - Hubbard values. Can be different for each valence orbital. **By default**, the same value will be used for all valence orbitals.
   - `E` - eigenvalues. Can be different for each valence orbital. **By default**, the same value will be used for all valence orbitals.

2. List of elements + `shell_resolved` keyword that stands for the unique confinement parameters for each valence orbital.
3. List of orbitals (if needed).
4. Type of confinement potential. Can be `power`, `quadratic`, or `ws` (Woods-Saxon).

The last two are optional but provide flexibility for the optimized confinement parameters.

**Here are several examples:**

```yaml
targets:
  dens_conf:
    O: 'power'
    Zn: 'power'
  wf_conf:
    O:
      2s: 'power'
      2p: 'power'
    Zn:
      3p: 'power'
      4s: 'power'
  U:
    O: [2s,2p]
    Zn: [3p,4s]
```

**Default behavior:**

```yaml
target: ["wf_conf"]
```

Otherwise:

- If orbitals are not set for a specific atom in `wf_conf`, then the same value will be used for all valence orbitals.
- If elements are not set for `dens_conf`, then all elements will be used.
- If elements are not set for `U` or `E`, then all elements will be used.
- If orbitals are not set for a specific atom in `U` or `E`, then all valence orbitals will be used.

## Bounds (Optional)

```yaml
{
  'wf_conf': {
    "Zn": { "r0": [1.7, 2.5], "s": [2, 12.5] },
    "O": { "r0": [3.0, 6.0], "s": [3.1, 5.2] }
  }
}
```

## Optimizer (Required)

The `optimizer` field specifies the parameters of the optimizer to be used.
Currently, the code interfaces only with Bayesian Optimization (`type: 'bayesian'`) and Particle Swarm Optimization (`type: 'pso'`).

For both `bayesian` and `pso` optimization engines, users can set:

- `n_iter` - number of optimization iterations (default `n_iter: 100`)
- `n_jobs` - number of parallel calculations (default `n_jobs: 8`)

For the `pso` optimizer, users can also set the swarm population `n_particles` and hyperparameters `c1`, `c2`, and `w`.

## DFTB (Required)

### Model (Optional)

The `model` field specifies the DFTB model that will be used.
It can be `dftb2` or `dftb3`, which stand for second and third order corrections to DFTB.
By default, it is `dftb2`.

#### SkGenerator

Currently, there are implementations for integration with:

- [hotcent](https://gitlab.com/mvdb/hotcent)
- [SKProgs](https://github.com/dftbplus/skprogs)

These codes are used for `skf` files generation.

For both generators, you must set the following parameters:

```yaml
xc: "GGA_X_PBE+GGA_C_PBE"
superposition: "potential"
```

Where:

- `xc` is the exchange-correlation functional
- `superposition` is the superposition type - can be either `potential` or `density`

## Output

The `outdir` field specifies the path to the directory where results will be stored and calculation folders will be created. By default, it is `results`.

## Examples

For more examples, please see the [examples](./example.md)
