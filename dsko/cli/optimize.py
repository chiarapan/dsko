import shutil
from pathlib import Path
from time import perf_counter

from dsko.common.io import IOEngine
from dsko.common.params import DftbAtomsParameters
from dsko.common.system_input import SystemInput
from dsko.dftb_params_optimizer import DftbParamsOptimizer
from dsko.optimizers import get_optimizer

DEFAULT_OUT_DIR = Path.cwd() / 'results'


def _print_timing(enabled: bool, label: str, started_at: float):
    if enabled:
        print(f'[timing] {label}: {perf_counter() - started_at:.3f}s')


def prepare_args(input_args):
    from json import load

    from yaml import safe_load

    args: dict = vars(input_args)
    timing_enabled = bool(args.get('verbose', False))

    # ============================================================================ #
    if 'config' in args and Path(args['config']).exists():
        config_parse_timer = perf_counter()
        opt: dict = safe_load(open(input_args.config))
        args.update(opt)
        timing_enabled = bool(args.get('verbose', timing_enabled))
        _print_timing(timing_enabled, 'config load', config_parse_timer)

    # ============================================================================ #
    assert 'systems' in args, 'The inputs are not specified!'

    raw_system_inputs: list[str] = args.pop('systems')

    system_inputs: list[SystemInput] = []
    system_inputs_timer = perf_counter()
    for input_key in raw_system_inputs:
        assert input_key in args, f'The input {input_key} is not specified!'
        single_input_timer = perf_counter()
        system_input = args.pop(input_key)
        system_inputs.append(SystemInput.from_args(**system_input, name=input_key, verbose=timing_enabled))
        _print_timing(timing_enabled, f'system input `{input_key}` parse', single_input_timer)
    args['system_inputs'] = system_inputs
    _print_timing(timing_enabled, 'all system inputs parse', system_inputs_timer)

    # ============================================================================ #
    assert 'targets' in args, 'The targets are not specified!'
    assert any(
        [
            ['wf_conf' in target for target in args['targets']],
            ['dens_conf' in target for target in args['targets']],
            ['E' in target for target in args['targets']],
            ['U' in target for target in args['targets']],
        ]
    ), 'Something wrong with your input of `targets`'

    # ============================================================================ #
    # DFTB-parameters-related keys
    if 'reference' in args:
        assert 'params' in args['reference'], 'The reference params are not specified!'
        reference_params_path = Path(args['reference']['params'])
        msg = f'Seems that the file with reference params {reference_params_path} does not exists!'
        assert reference_params_path.exists(), msg
        if 'weights' not in args['reference']:
            args['reference']['weights'] = None
        args['reference']['params'] = DftbAtomsParameters.from_dict(load(open(reference_params_path)))

    # ============================================================================ #

    if 'dftb_model' in args:
        assert str(args['dftb_model']).lower() in ['dftb2', 'dftb3'], 'The DFTB model is wrong!'

    # ============================================================================ #
    # Check the optimizer parameters
    assert 'optimizer' in args, 'The optimizer parameters are not specified!'
    assert 'type' in args['optimizer'], 'The optimizer type is not specified!'
    # opt_parameters = args['optimizer']['parameters']

    # ============================================================================ #
    # Check the DFTB-related parameters
    assert 'dftb' in args, 'The skgenerator is not specified!'
    assert 'skgenerator' in args['dftb'], 'The skgenerator is not specified!'

    args['outdir'] = Path(args['outdir'])
    args['outdir'].mkdir(parents=True, exist_ok=True)

    # Copy input to the output dir
    shutil.copy(args['config'], args['outdir'])

    return args


class CLICommand:
    """Optimize DFTB parameters for specific systems.

    This script optimizes the DFTB parameters for the target the combination of electronic properties
    like, band structures, total DOS and pDOS.
    Using the DFTB calculator, the script calculates electronic properties for the given structures.
    The script uses the Bayesian (BO) or Particle Swarm optimization (PSO) to find the best parameters
    that minimize the difference between the electronic properties obtained from DFTB and the reference ones.

    Usage:\n

    dsko run -c input.yaml -o outdir

        where `input.yaml` is the file that contains the required inputs.
    """

    @staticmethod
    def add_arguments(parser):
        parser.add_argument('-c', dest='config', help='path to the config file with common parameters')
        parser.add_argument('-v', '--verbose', dest='verbose', action='store_true', help='increase output verbosity')
        parser.add_argument('-o', '--outdir', dest='outdir', default=DEFAULT_OUT_DIR, help='path to output directory')

    @staticmethod
    def run(args):
        if not Path(args.config).exists():
            raise FileNotFoundError(f'\n! The input file \'{args.config}\' does not exist !')
        timing_enabled = getattr(args, 'verbose', False) is True
        prepare_args_timer = perf_counter()

        args: dict = prepare_args(args)
        timing_enabled = bool(args.get('verbose', timing_enabled))
        _print_timing(timing_enabled, 'prepare_args', prepare_args_timer)

        opt_params = args['optimizer']
        opt_type = args['optimizer'].pop('type')

        workdir: Path = Path(args['outdir'])
        optimizer_init_timer = perf_counter()

        dftb_params_optimizer = DftbParamsOptimizer(**args)
        _print_timing(timing_enabled, 'DftbParamsOptimizer init', optimizer_init_timer)

        # Output engine
        # names of systems and targets are used to create the output file
        cost_names = dftb_params_optimizer.cost_names
        io_init_timer = perf_counter()
        ioEngine = IOEngine(cost_names=cost_names, targets=dftb_params_optimizer.targets, outdir=workdir)
        _print_timing(timing_enabled, 'IOEngine init', io_init_timer)
        # Numerical Optimizer engine
        numerical_optimizer_init_timer = perf_counter()
        num_optimizer = get_optimizer(opt_type)(ioEngine=ioEngine)
        _print_timing(timing_enabled, 'numerical optimizer init', numerical_optimizer_init_timer)

        dftb_params_optimizer.set_optimizer(num_optimizer)
        dftb_params_optimizer.set_ioEngine(ioEngine)

        # 2. Optimization
        optimization_timer = perf_counter()
        best_cost, best_pos = dftb_params_optimizer.run(workdir=workdir, **opt_params)
        _print_timing(timing_enabled, 'optimizer run', optimization_timer)
        dftb_params_optimizer.plot_results(workdir=workdir)

        all_results = ioEngine.read_all_results()
        all_results.print_best()

        best_calc_fold = all_results.best_folder()
        shutil.copytree(best_calc_fold, workdir / 'best_results', dirs_exist_ok=True)

        print(f'The best results are saved in {workdir / "best_results"}')
        print(40 * '=')

        print(
            '\n** WARNING **\n\
            The flavour of PSO we are using does not check convergence by itself\n\
            and just executes the requested number of iterations.\n\
            Please check if any of the following criteria is met:\n\
                1) The best value has not changed for many of the last iterations\n\
                    see `convergence.png` file in the results folder\n\
                2) The whole swarm has converged to the same point\n\
                3) You are happy with the results\n\
                \n\
            If not, consider increasing the number of iterations or modifying\n\
            the particle swarm hyperparameters towards more aggressive convergence,\n\
            but at risk of getting stuck in a local minimum\n\
            (see https://ieeexplore.ieee.org/document/699146)\n\
            *************\n'
        )

        print(
            '\n** WARNING **\n\
            The PSO uses loose grid settings for the SK integration.\n\
            Please tighten your grid settings for production .skf files.\n\
            You can do that with e.g.\n\
                `dsko refine -i path/to/results/skdef.hsd -o ./skdef_refined.hsd`\n\
            This can be also used to merge results from different PSO runs, e.g.\n\
                `dsko refine -i skdef1.hsd skdef2.hsd skdef3.hsd -o ./skdef_merged_refined.hsd`\n\
            If you want to also re-rerun generation of skf files, add `-r` key to the command.\n\
                `dsko refine -i skdef1.hsd skdef2.hsd skdef3.hsd -r -o ./skdef_merged_refined.hsd`\n\
            *************\n'
        )
