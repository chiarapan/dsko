from math import ceil
from pathlib import Path

from ase.spectrum.band_structure import BandStructure

from dsko.common.bandstructure import special_points_energies as sp_energies
from dsko.common.decoding_mask import Spin
from dsko.common.system_input import SystemInput

EMIN, EMAX = -5, 5


def extract_system_inputs(input_args) -> list[SystemInput]:
    from yaml import safe_load

    args: dict = vars(input_args)

    # ============================================================================ #
    if 'config' in args and Path(args['config']).exists():
        opt: dict = safe_load(open(input_args.config))
        args.update(opt)

    # ============================================================================ #
    assert 'systems' in args, 'The inputs are not specified!'

    raw_system_inputs: list[str] = args.pop('systems')

    system_inputs: list[SystemInput] = []
    for input_key in raw_system_inputs:
        assert input_key in args, f'The input {input_key} is not specified!'
        system_input = args.pop(input_key)
        system_inputs.append(SystemInput.from_args(**system_input, name=input_key))
    return system_inputs


class CLICommand:
    '''Prepare band structure to build Decoding mask properly.
    It provides a plot of the band structure with highlighted homo and lumo bands

    Usage:\n

    dsko prepare -c input.yaml

        where `input.yaml` is the input file for which the decoding mask is plotted
    '''

    @staticmethod
    def add_arguments(parser):
        parser.add_argument('-c', dest='config', help='Path to the input band structure file')
        msg = 'Show labeled Band Structures'
        parser.add_argument('--show', dest='show', default=False, action='store_true', help=msg)

    @staticmethod
    def run(args):
        if not Path(args.config).exists():
            raise FileNotFoundError(f'\n! The input file \'{args.config}\' does not exist!')

        system_inputs: list[SystemInput] = extract_system_inputs(args)

        outdir = Path(args.config).parent
        outdir.mkdir(parents=True, exist_ok=True)

        import matplotlib

        matplotlib.use('Agg')

        from matplotlib import pyplot as plt

        for si in system_inputs:
            print(f'Preparing {si.name}')
            bs: BandStructure = si.band_structure
            energies = sp_energies(bs)

            homo_id, lumo_id = ceil(si.N_val_electrons / 2) - 1, ceil(si.N_val_electrons / 2)
            homo_bs = BandStructure(path=bs.path, energies=bs.energies[:, :, [homo_id]])
            lumo_bs = BandStructure(path=bs.path, energies=bs.energies[:, :, [lumo_id]])

            fig = plt.gcf()
            fig.clf()
            ax = plt.gca()

            common_params = {'ax': ax}
            common_params.update(si.plot_options)
            if 'fermi_label' in common_params:
                del common_params['fermi_label']

            bs.plot(linewidth=1.0, color='grey', linestyle='dotted', **common_params)
            homo_bs.plot(linewidth=1.5, color='blue', label='homo', **common_params)
            lumo_bs.plot(linewidth=1.5, color='red', label='lumo', **common_params)

            xcoords, label_xcoords, orig_labels = bs.get_labels()

            # Plotting decoding mask
            all_points: list[tuple[str, int, Spin]] = si.dm.all_points

            for sp_name, spin, idx in all_points:
                spp_x_coords = [x for x, lbl in zip(label_xcoords, orig_labels, strict=True) if lbl == sp_name]

                if si.is_spin_polarized:
                    spins_id = [0, 1] if spin == Spin.none else [{Spin.up: 0, Spin.dn: 1}[spin]]
                else:
                    spins_id = [0]

                X, Y, labels = [], [], []
                for coord in spp_x_coords:
                    for sp_id in spins_id:
                        X.append(coord)
                        Y.append(energies[sp_name][sp_id, homo_id + idx])
                        labels.append(f'{sp_name}_{idx}')

                ax.scatter(X, Y, s=50, c='yellow', edgecolors='black', zorder=3)
                for x1, y1, lbl in zip(X, Y, labels, strict=True):
                    ax.annotate(lbl, (x1, y1))

            if args.show:
                fig.show()

            fig.savefig(outdir / f'dm_{si.name}.png', dpi=300)
