# Generate
Generate Slater-Koster (`.skf`) files either from a published parameter family or from an existing `params.json`.
Optionally, the same command can run a DFTB band-structure calculation and plot the comparison to a reference band structure JSON.

## Mode 1: published parameter family
Use this mode when you want default parameters from a supported family (`3ob`, `quasinano`) for selected species.

```bash
dsko generate -t 3ob -s H,O,N -o output
```

Notes:
- `-s/--species` must be a comma-separated list with no spaces.
- The command generates pairwise SKF files for the selected species in `output`.

## Mode 2: existing params.json
Use this mode when you already have a parameter file to export to SKF.

```bash
dsko generate --params-json params.json -o output
```

Optional species filtering (otherwise all elements in the json are used):

```bash
dsko generate --params-json params.json --species C,O -o output
```

## Mode 3: optimize-style input.yaml
Use this mode to reuse the same `input.yaml` used for `dsko run`/PSO.  
Systems, reference band structures, decoding masks, and DFTB/skgenerator settings are taken from the config.

```bash
dsko generate -c input.yaml --params-json params.json
```

If `--params-json` is omitted, `reference.params` from the config is used when present.

## Optional band-structure comparison
Add a structure and reference band-structure JSON to also run DFTB and plot the difference:

```bash
dsko generate \
  --params-json params.json \
  --structure structure.vasp \
  --reference-bs ref_bs.json \
  --n-val-electrons 36 \
  --fermi-label G \
  --emin -6 \
  --emax 4 \
  -o output
```

The optional `--fermi-label`, `--emin`, and `--emax` flags mirror `input.yaml` `plot_options` behavior and are applied to both alignment and comparison plotting.
In comparison mode, `--n-val-electrons` is used for the reference band-structure alignment, while the calculated DFTB alignment uses the valence-electron count implied by `params.json` and the provided structure.

Comparison mode writes:
- `output/dftb_calculation/` (DFTB run outputs, including computed bands)
- `output/dftb_bs_aligned.json`
- `output/band_comparison.png` and `output/band_comparison.pdf`

Config mode comparison writes:
- `output/dftb_calculation/<system_name>/...` per system
- `output/dftb_bs_aligned_<system_name>.json` per system (or `output/dftb_bs_aligned.json` for a single system)
- `output/band_comparison_<system_name>.png/.pdf` per system (or `output/band_comparison.*` for a single system)
- `output/bs_costs.json` with per-system and mean band-structure costs, both raw and weighted
