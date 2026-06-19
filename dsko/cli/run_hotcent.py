import argparse
import json
from pathlib import Path

if __name__ == "__main__":
    argparse = argparse.ArgumentParser(description="Run hotcent")
    argparse.add_argument("-i", "--input", dest='input', help="Parameters file in json format")
    argparse.add_argument('-p', nargs=2, dest='elements', help='Elements to generate skf files for')
    argparse.add_argument('-o', '--output', dest='output', default=Path.cwd(), help='Output directory')

    args = argparse.parse_args()

    input_path = Path(args.input)
    assert input_path.exists(), f"Input file {input_path} does not exist"

    from dsko.common.params import DftbAtomsParameters
    from dsko.skgenerators.hotcent import Hotcent

    with open(input_path) as f:
        input_data = json.load(f)
        params = DftbAtomsParameters.from_dict(input_data)

    assert len(args.elements) == 2, "Elements are specified in wrong way. Should be like `H,O O`"
    opt_elements = args.elements[0].split(',')
    all_elements = args.elements[1].split(',')

    xc = 'GGA_X_PBE+GGA_C_PBE'
    hotcent = Hotcent(xc=xc, superposition='density', dftb_model='dftb2')
    hotcent.generate_skf(all_elements, opt_elements, params, outdir=Path(args.output))

    print(f"Generated skf files are stored in {args.output}")
