#!/usr/bin/env python3

import argparse
import json
from pathlib import Path

from dsko.calculators.dftb import calc_band
from dsko.common.bandstructure import align_band_structure, plot_diff_bands
from dsko.common.params import DftbAtomsParameters
from dsko.common.system_input import SystemInput
from dsko.skgenerators import get_sk_generator


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            'Generate .skf files from params.json, run a DFTB band-structure calculation, '
            'and plot a comparison against a reference band structure.'
        )
    )
    parser.add_argument(
        '--params-json',
        required=True,
        type=Path,
        help='Path to params.json with DFTB atom parameters.',
    )
    parser.add_argument(
        '--structure',
        required=True,
        type=Path,
        help='Path to the structure file readable by ASE (e.g., .vasp, .cif, .xyz).',
    )
    parser.add_argument(
        '--reference-bs',
        required=True,
        type=Path,
        help='Path to reference band structure JSON (ASE band-structure JSON).',
    )
    parser.add_argument(
        '--n-val-electrons',
        required=True,
        type=int,
        help='Total number of valence electrons for band alignment.',
    )
    parser.add_argument(
        '--outdir',
        default=Path.cwd() / 'band_compare_out',
        type=Path,
        help='Output directory for generated skf, DFTB calculation files, and comparison plots.',
    )
    parser.add_argument(
        '--name',
        default='system',
        type=str,
        help='Label used for DFTB run naming.',
    )
    parser.add_argument(
        '--skgenerator-type',
        default='skprogs',
        choices=['skprogs', 'hotcent'],
        help='SK generator backend used to produce .skf files.',
    )
    parser.add_argument(
        '--xc',
        default='PBE',
        type=str,
        help='Exchange-correlation setting for SK generation.',
    )
    parser.add_argument(
        '--superposition',
        default='potential',
        type=str,
        help='Superposition mode for SK generation.',
    )
    parser.add_argument(
        '--dftb-model',
        default='dftb2',
        choices=['dftb2', 'dftb3'],
        help='DFTB model used for the band calculation.',
    )
    parser.add_argument(
        '--npoints',
        default=200,
        type=int,
        help='Number of k-points for the calculated band path.',
    )
    parser.add_argument(
        '--scc-tolerance',
        default=1e-6,
        type=float,
        help='SCC tolerance passed to the DFTB calculator.',
    )
    parser.add_argument(
        '--fermi-temperature',
        default=1e-4,
        type=float,
        help='Fermi temperature passed to the DFTB calculator.',
    )
    parser.add_argument(
        '--no-shell-resolved-scc',
        action='store_true',
        help='Disable shell-resolved SCC in DFTB.',
    )
    parser.add_argument(
        '--verbose-skgen',
        action='store_true',
        help='Enable verbose mode for skprogs (keeps more intermediate files).',
    )
    return parser.parse_args()


def _load_params(params_json_path: Path) -> DftbAtomsParameters:
    with params_json_path.open() as handle:
        raw = json.load(handle)
    return DftbAtomsParameters.from_dict(raw)


def _build_skgenerator(generator_type: str, xc: str, superposition: str, dftb_model: str, verbose_skgen: bool):
    skgen_cls = get_sk_generator(generator_type)
    if generator_type == 'hotcent':
        return skgen_cls(xc=xc, superposition=superposition, dftb_model=dftb_model)
    return skgen_cls(xc=xc, superposition=superposition, verbose=verbose_skgen)


def _calc_dftb_n_val_electrons(params: DftbAtomsParameters, system_input: SystemInput) -> int:
    return sum(params[el].N_val_electrons for el in system_input.structure.get_chemical_symbols())


def main() -> None:
    args = _parse_args()

    for path in [args.params_json, args.structure, args.reference_bs]:
        assert path.exists(), f'Input path does not exist: {path}'

    outdir = args.outdir.resolve()
    skf_dir = outdir / 'skf'
    calc_dir = outdir / 'dftb_calculation'
    outdir.mkdir(parents=True, exist_ok=True)

    params = _load_params(args.params_json)
    system_input = SystemInput.from_args(
        structure=args.structure,
        band_structure=args.reference_bs,
        N_val_electrons=args.n_val_electrons,
        name=args.name,
    )

    structure_elements = sorted(set(system_input.structure.get_chemical_symbols()))
    missing_elements = [el for el in structure_elements if el not in params.all_elements]
    assert not missing_elements, (
        f'params.json is missing elements required by the structure: {", ".join(missing_elements)}'
    )

    skgenerator = _build_skgenerator(
        generator_type=args.skgenerator_type,
        xc=args.xc,
        superposition=args.superposition,
        dftb_model=args.dftb_model,
        verbose_skgen=args.verbose_skgen,
    )

    print(f'Generating .skf files in {skf_dir}...')
    skgenerator.prepare(params, elements=structure_elements)
    skgenerator.generate_skf(
        all_elements=structure_elements,
        opt_elements=structure_elements,
        params=params,
        outdir=skf_dir,
    )

    print(f'Running DFTB band calculation in {calc_dir}...')
    calc_bs = calc_band(
        system_input=system_input,
        dftb_atoms_params=params,
        npoints=args.npoints,
        dftb_model=args.dftb_model,
        calc_dir=calc_dir,
        skf_dir=skf_dir,
        name=args.name,
        ShellResolvedSCC=not args.no_shell_resolved_scc,
        SCCTolerance=args.scc_tolerance,
        fermi_temperature=args.fermi_temperature,
    )

    # Mirror the same comparison logic used in optimizer workflow:
    # align/subtract calculated BS and explicitly compare against a reference-subtracted BS.
    dftb_n_val_electrons = _calc_dftb_n_val_electrons(params, system_input)
    aligned_calc_bs = align_band_structure(
        calc_bs,
        dftb_n_val_electrons,
        **system_input.plot_options,
    ).subtract_reference()
    ref_bs = system_input.band_structure.subtract_reference()

    comparison_prefix = outdir / 'band_comparison'
    plot_diff_bands(
        ref_bs,
        aligned_calc_bs,
        filename_template=comparison_prefix,
        **system_input.plot_options,
    )
    aligned_calc_bs.write(outdir / 'dftb_bs_aligned.json')

    print(f'Wrote comparison plots to {comparison_prefix.with_suffix(".png")} and .pdf')
    print(f'Wrote aligned calculated BS to {outdir / "dftb_bs_aligned.json"}')
    print(f'Wrote raw calculated BS to {calc_dir / "bs.json"}')


if __name__ == '__main__':
    main()
