import json
from copy import deepcopy
from pathlib import Path

from dsko.calculators.dftb import calc_band
from dsko.common.atomic_data import PARAMETERS_3OB, PARAMETERS_MIO, PARAMETERS_QUASINANO
from dsko.common.bandstructure import align_band_structure, plot_diff_bands
from dsko.common.confinements import PowerConfinement
from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.common.system_input import SystemInput
from dsko.skgenerators import get_sk_generator

# TODO also here should be mio parameters, but I do not want to dig into the literature to find them :)
SUPPORTED_PARAMETER_TYPES = ['3ob', 'quasinano']
SUPPORTED_SK_GENERATORS = ['skprogs', 'hotcent']


def _parse_species(species: str | None) -> list[str]:
    if not species:
        return []
    return [el.strip() for el in species.split(',') if el.strip()]


def _load_published_parameters(dftb_params_type: str, species: list[str]) -> DftbAtomsParameters:
    msg = f'The type of parameters {dftb_params_type} is not supported!\nSee help for more information.'
    assert dftb_params_type in SUPPORTED_PARAMETER_TYPES, msg

    if '3ob' in dftb_params_type:
        default_params_set: dict = PARAMETERS_3OB
    elif 'mio' in dftb_params_type:
        default_params_set: dict = PARAMETERS_MIO
    else:
        default_params_set: dict = PARAMETERS_QUASINANO

    for el in species:
        assert el in default_params_set, f'The species {el} is not supported for {dftb_params_type} set!'

    params = DftbAtomsParameters()
    for el in species:
        default_el_params = default_params_set.get(el, None)
        wf_conf_params = default_el_params.get('wf_confinement', None)
        wf_confinement = {vo: PowerConfinement(**conf_params) for vo, conf_params in wf_conf_params.items()}
        dens_conf_params = default_el_params.get('dens_confinement', None)
        density_confinement = PowerConfinement(**dens_conf_params) if dens_conf_params else None
        hubbard_values = default_el_params.get('U', None)
        eigenvalues = default_el_params.get('E', None)
        hubbard_derivs = default_el_params.get('Uder', None)

        params.add(
            AtomParameters.from_args(
                element=el,
                density_confinement=density_confinement,
                wf_confinement=wf_confinement,
                eigenvalues=eigenvalues,
                hubbardus=hubbard_values,
                hubbard_derivs=hubbard_derivs,
            )
        )
    return params


def _load_json_parameters(params_json_path: Path) -> DftbAtomsParameters:
    with params_json_path.open() as handle:
        raw_params = json.load(handle)
    return DftbAtomsParameters.from_dict(raw_params)


def _subset_params(params: DftbAtomsParameters, elements: list[str]) -> DftbAtomsParameters:
    subset_params = DftbAtomsParameters()
    for el in elements:
        assert el in params.all_elements, f'The species {el} is not available in provided params.json!'
        subset_params.add(deepcopy(params[el]))
    return subset_params


def _build_skgenerator(args):
    skgenerator_class = get_sk_generator(args.skgenerator_type)
    if args.skgenerator_type == 'hotcent':
        return skgenerator_class(xc=args.xc, superposition=args.superposition, dftb_model=args.dftb_model)
    return skgenerator_class(xc=args.xc, superposition=args.superposition, verbose=args.verbose_skgen)


def _extract_plot_options(args) -> dict:
    plot_options = {}
    if args.fermi_label is not None:
        plot_options['fermi_label'] = args.fermi_label
    if args.emin is not None:
        plot_options['emin'] = args.emin
    if args.emax is not None:
        plot_options['emax'] = args.emax
    return plot_options


def _calc_dftb_n_val_electrons(params: DftbAtomsParameters, system_input: SystemInput) -> int:
    return sum(params[el].N_val_electrons for el in system_input.structure.get_chemical_symbols())


def _resolve_path(path_value: str | Path, base_dir: Path) -> Path:
    path = Path(path_value)
    return path if path.is_absolute() else (base_dir / path).resolve()


def _resolve_system_input_paths(raw_system_input: dict, base_dir: Path) -> dict:
    system_input = deepcopy(raw_system_input)
    if 'structure' in system_input and system_input['structure'] is not None:
        system_input['structure'] = _resolve_path(system_input['structure'], base_dir)
    if 'band_structure' in system_input and system_input['band_structure'] is not None:
        system_input['band_structure'] = _resolve_path(system_input['band_structure'], base_dir)
    if (
        'dos_data' in system_input
        and isinstance(system_input['dos_data'], dict)
        and 'dir' in system_input['dos_data']
        and system_input['dos_data']['dir'] is not None
    ):
        system_input['dos_data']['dir'] = _resolve_path(system_input['dos_data']['dir'], base_dir)
    return system_input


def _load_generate_config(config_path: Path) -> tuple[list[SystemInput], dict, dict, str, Path | None, dict | None]:
    from yaml import safe_load

    with config_path.open() as handle:
        config = safe_load(handle)

    assert isinstance(config, dict), 'The config file must contain a dictionary.'
    assert 'systems' in config and config['systems'], 'The systems are not specified in config.'

    config_dir = config_path.parent.resolve()
    raw_system_inputs: list[str] = config['systems']
    system_inputs = []
    for input_key in raw_system_inputs:
        assert input_key in config, f'The system `{input_key}` is not specified in config.'
        system_input = _resolve_system_input_paths(config[input_key], config_dir)
        system_inputs.append(SystemInput.from_args(**system_input, name=input_key))

    dftb = deepcopy(config.get('dftb', {}))
    assert isinstance(dftb, dict), 'The `dftb` config must be a dictionary.'
    assert 'skgenerator' in dftb, 'The `dftb.skgenerator` section is required in config mode.'
    skgenerator_config = deepcopy(dftb.pop('skgenerator'))
    dftb_model = str(dftb.pop('model', 'dftb2')).lower()

    config_outdir = config.get('outdir')
    if config_outdir is not None:
        config_outdir = _resolve_path(config_outdir, config_dir)

    reference = deepcopy(config.get('reference'))
    return system_inputs, skgenerator_config, dftb, dftb_model, config_outdir, reference


def _build_skgenerator_from_config(skgenerator_config: dict, args):
    config = deepcopy(skgenerator_config)
    skgenerator_type = str(config.pop('type')).lower()
    skgenerator_class = get_sk_generator(skgenerator_type)
    if skgenerator_type == 'hotcent':
        config.setdefault('dftb_model', args.dftb_model)
        return skgenerator_class(**config)
    config.setdefault('verbose', args.verbose_skgen)
    return skgenerator_class(**config)


def _build_dftb_calc_params(args, dftb_params_from_config: dict | None = None) -> dict:
    if dftb_params_from_config is None:
        return {
            'ShellResolvedSCC': not args.no_shell_resolved_scc,
            'SCCTolerance': args.scc_tolerance,
            'fermi_temperature': args.fermi_temperature,
        }

    dftb_calc_params = deepcopy(dftb_params_from_config)
    dftb_calc_params.setdefault('ShellResolvedSCC', not args.no_shell_resolved_scc)
    dftb_calc_params.setdefault('SCCTolerance', args.scc_tolerance)
    dftb_calc_params.setdefault('fermi_temperature', args.fermi_temperature)
    return dftb_calc_params


class CLICommand:
    '''Generate parameters for a set of chemical species within specific parameters set

    This script can:
    * generate SKF files from published sets (e.g. `3ob`) for selected species.
    * generate SKF files from an existing `params.json`.
    * optionally run a DFTB band-structure calculation and plot comparison against a reference BS.

    Usage:\n
    Generate parameters for the specific chemical species within the 3ob parameters set:

        dsko generate -t 3ob -s H,C,N,O -o outdir

    Generate from existing params.json and compare with a reference band structure:

        dsko generate --params-json params.json --structure structure.vasp --reference-bs ref_bs.json --n-val-electrons 36
    '''

    @staticmethod
    def add_arguments(parser):
        msg = 'Type of parameters to generate. Available types: ' + ', '.join(SUPPORTED_PARAMETER_TYPES)
        parser.add_argument('-t', '--type', dest='type', type=str, help=msg)
        msg = (
            'Chemical species to generate parameters for. Should be a comma-separated list with no spaces. '
            'In --params-json mode this is optional (defaults to all elements from params.json).'
        )
        parser.add_argument('-s', '--species', dest='species', type=str, help=msg)
        parser.add_argument(
            '--params-json',
            dest='params_json',
            type=str,
            default=None,
            help='Path to existing params.json to generate SKF files from.',
        )
        parser.add_argument(
            '-c',
            '--config',
            dest='config',
            type=str,
            default=None,
            help='Path to optimize-style input.yaml; enables config mode for systems and DFTB settings.',
        )
        parser.add_argument(
            '--skgenerator-type',
            dest='skgenerator_type',
            choices=SUPPORTED_SK_GENERATORS,
            default='skprogs',
            help='SK generator backend to use.',
        )
        parser.add_argument('--xc', dest='xc', type=str, default='PBE', help='Exchange-correlation setting.')
        parser.add_argument(
            '--superposition', dest='superposition', type=str, default='potential', help='Superposition mode.'
        )
        parser.add_argument(
            '--verbose-skgen',
            dest='verbose_skgen',
            action='store_true',
            help='Enable verbose SK generator mode when supported.',
        )

        parser.add_argument(
            '--structure',
            dest='structure',
            type=str,
            default=None,
            help='Path to structure file used for optional DFTB band-structure comparison.',
        )
        parser.add_argument(
            '--reference-bs',
            dest='reference_bs',
            type=str,
            default=None,
            help='Path to reference band-structure JSON for optional comparison plotting.',
        )
        parser.add_argument(
            '--n-val-electrons',
            dest='n_val_electrons',
            type=int,
            default=None,
            help='Number of valence electrons required for optional comparison alignment.',
        )
        parser.add_argument(
            '--name',
            dest='name',
            type=str,
            default='system',
            help='Name label used for optional band-structure run outputs.',
        )
        parser.add_argument(
            '--dftb-model',
            dest='dftb_model',
            choices=['dftb2', 'dftb3'],
            default='dftb2',
            help='DFTB model for optional band-structure run.',
        )
        parser.add_argument(
            '--npoints',
            dest='npoints',
            type=int,
            default=200,
            help='Number of k-points for optional calculated band structure.',
        )
        parser.add_argument(
            '--scc-tolerance',
            dest='scc_tolerance',
            type=float,
            default=1e-6,
            help='SCC tolerance for optional calculated band structure.',
        )
        parser.add_argument(
            '--fermi-temperature',
            dest='fermi_temperature',
            type=float,
            default=1e-4,
            help='Fermi temperature for optional calculated band structure.',
        )
        parser.add_argument(
            '--no-shell-resolved-scc',
            dest='no_shell_resolved_scc',
            action='store_true',
            help='Disable shell-resolved SCC for optional calculated band structure.',
        )
        parser.add_argument(
            '--fermi-label',
            dest='fermi_label',
            type=str,
            default=None,
            help='Optional k-point label used as fermi reference for BS alignment (like plot_options.fermi_label).',
        )
        parser.add_argument(
            '--emin',
            dest='emin',
            type=float,
            default=None,
            help='Minimum energy window for BS plotting/comparison (like plot_options.emin).',
        )
        parser.add_argument(
            '--emax',
            dest='emax',
            type=float,
            default=None,
            help='Maximum energy window for BS plotting/comparison (like plot_options.emax).',
        )
        msg = 'Path to the output directory'
        parser.add_argument('-o', '--outdir', dest='outdir', default=Path.cwd(), type=str, help=msg)

    @staticmethod
    def run(args):
        config_mode = args.config is not None
        has_params_json = args.params_json is not None
        assert not (config_mode and args.type is not None), 'Do not combine --config with --type.'
        assert not (config_mode and args.species is not None), 'Do not combine --config with --species.'
        assert not (
            config_mode and any(v is not None for v in [args.structure, args.reference_bs, args.n_val_electrons])
        ), 'In --config mode, structure/reference/N_val are read from config systems.'
        assert not (not config_mode and has_params_json and args.type is not None), (
            'Use either --params-json mode OR --type mode, not both.'
        )

        if config_mode:
            config_path = Path(args.config)
            assert config_path.exists(), f'Config file {config_path} does not exist!'
            system_inputs, skgenerator_config, dftb_calc_cfg, dftb_model, config_outdir, reference_cfg = (
                _load_generate_config(config_path)
            )
            config_dir = config_path.parent.resolve()

            if has_params_json:
                params_json_path = _resolve_path(args.params_json, config_dir)
            else:
                reference_cfg = reference_cfg if isinstance(reference_cfg, dict) else {}
                params_json_from_config = reference_cfg.get('params')
                assert params_json_from_config is not None, (
                    'In --config mode, provide --params-json or set `reference.params` in config.'
                )
                params_json_path = _resolve_path(params_json_from_config, config_dir)
            assert params_json_path.exists(), f'Input file {params_json_path} does not exist!'

            params = _load_json_parameters(params_json_path)
            required_species = sorted({el for si in system_inputs for el in si.structure.get_chemical_symbols()})
            params = _subset_params(params, required_species)

            outdir = Path(args.outdir)
            if outdir == Path.cwd() and config_outdir is not None:
                outdir = config_outdir
            outdir.mkdir(parents=True, exist_ok=True)

            skgenerator = _build_skgenerator_from_config(skgenerator_config, args)
            skgenerator.prepare(params, elements=required_species)
            skgenerator.generate_skf(
                all_elements=required_species,
                opt_elements=required_species,
                params=params,
                outdir=outdir,
            )

            dftb_calc_params = _build_dftb_calc_params(args, dftb_calc_cfg)
            plot_overrides = _extract_plot_options(args)
            single_system = len(system_inputs) == 1
            bs_costs_raw = {}
            bs_costs_weighted = {}
            bs_weights = {}

            for system_input in system_inputs:
                if plot_overrides:
                    system_input.plot_options.update(plot_overrides)

                calc_dir = outdir / 'dftb_calculation' / system_input.name
                calc_bs = calc_band(
                    system_input=system_input,
                    dftb_atoms_params=params,
                    npoints=args.npoints,
                    dftb_model=dftb_model,
                    calc_dir=calc_dir,
                    skf_dir=outdir,
                    name=system_input.name,
                    **dftb_calc_params,
                )

                dftb_n_val_electrons = _calc_dftb_n_val_electrons(params, system_input)
                ref_bs = system_input.band_structure.subtract_reference()
                aligned_calc_bs = align_band_structure(
                    calc_bs,
                    dftb_n_val_electrons,
                    **system_input.plot_options,
                ).subtract_reference()

                comparison_prefix = outdir / 'band_comparison'
                aligned_bs_path = outdir / 'dftb_bs_aligned.json'
                if not single_system:
                    comparison_prefix = outdir / f'band_comparison_{system_input.name}'
                    aligned_bs_path = outdir / f'dftb_bs_aligned_{system_input.name}.json'

                plot_diff_bands(
                    ref_bs,
                    aligned_calc_bs,
                    filename_template=comparison_prefix,
                    **system_input.plot_options,
                )
                aligned_calc_bs.write(aligned_bs_path)

                bs_cost = system_input.dm.diff(
                    bs1=ref_bs,
                    bs2=aligned_calc_bs,
                    N_val_e1=system_input.N_val_electrons,
                    N_val_e2=dftb_n_val_electrons,
                )
                bs_costs_raw[system_input.name] = float(bs_cost)
                bs_costs_weighted[system_input.name] = float(bs_cost * system_input.bs_weight)
                bs_weights[system_input.name] = float(system_input.bs_weight)

            if bs_costs_weighted:
                mean_cost_raw = sum(bs_costs_raw.values()) / len(bs_costs_raw)
                mean_cost_weighted = sum(bs_costs_weighted.values()) / len(bs_costs_weighted)
                bs_costs_payload = {
                    'bs_cost_per_system_raw': bs_costs_raw,
                    'bs_cost_per_system_weighted': bs_costs_weighted,
                    'bs_cost_weights': bs_weights,
                    'bs_cost_mean_raw': mean_cost_raw,
                    'bs_cost_mean_weighted': mean_cost_weighted,
                    # Backward-compatible aliases to weighted metrics.
                    'bs_cost_per_system': bs_costs_weighted,
                    'bs_cost_mean': mean_cost_weighted,
                }
                with (outdir / 'bs_costs.json').open('w') as handle:
                    json.dump(bs_costs_payload, handle, indent=2)
                print('Band-structure costs:')
                for name in bs_costs_weighted:
                    print(
                        f'  {name}: raw={bs_costs_raw[name]}, '
                        f'weighted={bs_costs_weighted[name]} (weight={bs_weights[name]})'
                    )
                print(f'  mean_raw: {mean_cost_raw}')
                print(f'  mean_weighted: {mean_cost_weighted}')
            return

        if has_params_json:
            params_json_path = Path(args.params_json)
            assert params_json_path.exists(), f'Input file {params_json_path} does not exist!'
            params = _load_json_parameters(params_json_path)
            species = _parse_species(args.species)
            if species:
                params = _subset_params(params, species)
        else:
            assert args.type is not None and args.species is not None, (
                'Please provide either --params-json, or both --type and --species.'
            )
            dftb_params_type = str(args.type).lower()
            species = _parse_species(args.species)
            params = _load_published_parameters(dftb_params_type, species)

        outdir = Path(args.outdir)
        outdir.mkdir(parents=True, exist_ok=True)

        compare_mode = args.reference_bs is not None
        system_input = None
        if compare_mode:
            assert args.structure is not None, '--structure is required when --reference-bs is provided.'
            assert args.n_val_electrons is not None, '--n-val-electrons is required when --reference-bs is provided.'
            reference_bs_path = Path(args.reference_bs)
            assert reference_bs_path.exists(), f'Reference BS file {reference_bs_path} does not exist!'
            structure_path = Path(args.structure)
            assert structure_path.exists(), f'Structure file {structure_path} does not exist!'
            plot_options = _extract_plot_options(args)

            system_input = SystemInput.from_args(
                structure=structure_path,
                band_structure=reference_bs_path,
                N_val_electrons=args.n_val_electrons,
                name=args.name,
                plot_options=plot_options,
            )
            calc_species = sorted(set(system_input.structure.get_chemical_symbols()))
            params = _subset_params(params, calc_species)
        else:
            calc_species = sorted(params.all_elements)

        skgenerator = _build_skgenerator(args)
        skgenerator.prepare(params, elements=calc_species)
        skgenerator.generate_skf(all_elements=calc_species, opt_elements=calc_species, params=params, outdir=outdir)

        if compare_mode:
            dftb_calc_params = _build_dftb_calc_params(args)
            calc_dir = outdir / 'dftb_calculation'
            calc_bs = calc_band(
                system_input=system_input,
                dftb_atoms_params=params,
                npoints=args.npoints,
                dftb_model=args.dftb_model,
                calc_dir=calc_dir,
                skf_dir=outdir,
                name=args.name,
                **dftb_calc_params,
            )
            dftb_n_val_electrons = _calc_dftb_n_val_electrons(params, system_input)
            ref_bs = system_input.band_structure.subtract_reference()

            aligned_calc_bs = align_band_structure(
                calc_bs,
                dftb_n_val_electrons,
                **system_input.plot_options,
            ).subtract_reference()
            comparison_prefix = outdir / 'band_comparison'
            plot_diff_bands(
                ref_bs,
                aligned_calc_bs,
                filename_template=comparison_prefix,
                **system_input.plot_options,
            )
            aligned_calc_bs.write(outdir / 'dftb_bs_aligned.json')
