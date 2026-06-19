# Refine

A script that helps refine SKF files using a denser grid.
It also merges multiple SKF files into one (if needed).

This is also important for having more precise `.skf` Slater-Koster files for validation calculations.
This should be done for the optimized parameters (see the `best_results/skf/` folder in your results).

To refine optimized DFTB parameters, run:

```bash
dsko refine -i skdef.hsd -r -o outdir
```

Where:

- `skdef.hsd` - input file with parameters for each atomic species and two-center parameters
  (usually found in the `best_results/skf/` folder in your results)
- `outdir` - folder where refined Slater-Koster files will be stored
- The `-r` key tells the script to perform calculations on a denser grid and generate `.skf` files

In case you want just to merge several `.hsd` files, you can run:

```bash
dsko refine -i input1.hsd input2.hsd input3.hsd -o outdir
```

You can still add the `-r` key to get Slater-Koster files calculated on a denser grid.
