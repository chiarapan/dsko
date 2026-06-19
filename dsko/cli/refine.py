from copy import copy
from itertools import combinations_with_replacement

import hsd
from ase.data import atomic_numbers

from dsko.skgenerators.skprogs import SkProgs

DEFAULT_OUT_FILE = 'merged.hsd'


def merge_skgen_inputs(orig_dict: dict, res_dict: dict) -> dict:
    symbols1 = list(orig_dict['AtomParameters'].keys())
    symbols2 = list(res_dict['AtomParameters'].keys())
    all_elements = sorted(set(symbols1 + symbols2), key=lambda x: atomic_numbers[x])

    # update AtomParameters
    for key, value in orig_dict['AtomParameters'].items():
        if key in res_dict['AtomParameters']:
            res_dict['AtomParameters'][key].update(value)
        else:
            res_dict['AtomParameters'][key] = value.copy()

    # Update OnecenterParameters
    for key, value in orig_dict['OnecenterParameters'].items():
        if key in res_dict['OnecenterParameters']:
            res_dict['OnecenterParameters'][key].update(value)
        else:
            res_dict['OnecenterParameters'][key] = value.copy()

    # Update TwocenterParameters
    ref_two_center_key = '$SkTwocnt_300_150'
    if ref_two_center_key in res_dict['TwoCenterParameters']:
        ref_2c_params = ref_two_center_key
    else:
        print(f'Warning: Reference 2-center parameters {ref_two_center_key} not found')
        ref_2c_params = {'Sktwocnt': {'IntegrationPoints': [400, 200]}}
    assert ref_2c_params is not None, 'Reference 2-center parameters not found'

    all_paired_elements = list(combinations_with_replacement(all_elements, 2))
    prev_keys = list(res_dict['TwoCenterParameters'].keys())
    for key in prev_keys:
        if not key.startswith('$'):
            del res_dict['TwoCenterParameters'][key]

    for s1, s2 in all_paired_elements:
        key = f'{s1}-{s2}'
        if key not in res_dict['TwoCenterParameters']:
            ## the first pair is in the first dictionary
            res_dict['TwoCenterParameters'][key] = {'Grid': '$EqGrid', 'Calculator': copy(ref_2c_params)}

    return res_dict


def tighten_grid(res_dict: dict):
    res_dict['TwoCenterParameters']['$EqGrid']['EquidistantGrid']['GridStart'] = 0.1
    res_dict['TwoCenterParameters']['$EqGrid']['EquidistantGrid']['GridSeparation'] = 0.01


class CLICommand:
    '''Script that help to refine SKF files using more dense grid.
    It also merges multiple SKF files into one.

    Usage:\n
    ------

    dsko refine -i skdef.hsd -r -o outdir

        where `skdef.hsd` - input file with parameters for each atomic specie and two center parameters
        (usually,`best_results/skf/` folder in your results)
        `output` - folder where refined Slater-Koster files will be stored
        `-r` key says to perform a calculation on a denser grid

    dsko refine -i input1.hsd input2.hsd input3.hsd -o outdir

        merging several `.hsd` files into one
    '''

    @staticmethod
    def add_arguments(parser):
        parser.add_argument('-i', '--inputs', dest='inputs', nargs='+', help='Input files to merge')
        parser.add_argument('-r', '--refine', dest='refine', action='store_true', help='Refine the grid')
        parser.add_argument('-o', '--output', dest='output', help='Output file', default=DEFAULT_OUT_FILE)

    @staticmethod
    def run(args):
        from pathlib import Path

        for input_file in args.inputs:
            if not Path(input_file).is_file():
                raise FileNotFoundError(f'File {input_file} not found')

        skgen_dicts = [hsd.load(input_file) for input_file in args.inputs]
        res_dict = skgen_dicts[0].copy()
        for skgen_dict in skgen_dicts[1:]:
            res_dict = merge_skgen_inputs(res_dict, skgen_dict)

        tighten_grid(res_dict)

        # Write the new input file
        hsd.dump(res_dict, args.output)
        print(f'File {args.output} written')

        if args.refine:
            all_elements = list(set(res_dict['AtomParameters'].keys()))
            build_dir = Path.cwd() / '_build'
            out_dir = Path.cwd() / 'skf'
            SkProgs.run_skgen(
                all_elements=all_elements, config_file=Path(args.output), build_dir=build_dir, output_dir=out_dir
            )

            print(f'SK files are generated in {out_dir}')
