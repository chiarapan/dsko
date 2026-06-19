import json
import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from tempfile import _get_candidate_names as tmpname

from dsko.common import ALL_DFTB_MODELS
from dsko.common.params import DftbAtomsParameters


def get_sk_generator(name: str):
    if name == 'hotcent':
        from dsko.skgenerators.hotcent import Hotcent

        return Hotcent
    elif name == 'skprogs':
        from dsko.skgenerators.skprogs import SkProgs

        return SkProgs
    else:
        raise NotImplementedError(f'The sk generator {name} is not implemented yet!')


class SkGenerator(ABC):
    '''
    Abstract class for all optimizers to inherit from.
    '''

    def __init__(self, dftb_model: str = 'dftb2', verbose: bool = False):
        assert dftb_model in ALL_DFTB_MODELS, f'Unknown DFTB model {dftb_model}. Check it carefully.'
        self.dftb_model: str = dftb_model
        self.verbose: bool = verbose

        # Folder for precalculated data for skf generation
        self.pre_calculation_dir: Path = Path.cwd() / f'tmp{next(tmpname())}'
        self.pre_calculation_dir.mkdir(parents=True, exist_ok=True)

    def __del__(self):
        if self.pre_calculation_dir.is_dir():
            shutil.rmtree(self.pre_calculation_dir)

    @abstractmethod
    def prepare(self, *args, **kwargs):
        '''
        Abstract method for the preparation of the sk generator.
        '''
        pass

    @abstractmethod
    def generate_skf(self, *args, **kwargs):
        pass

    def prepare_skf_dir(self, all_elements: list[str], opt_elements: list[str], calc_dir: Path = Path.cwd()) -> Path:
        '''
        Prepare folder for the dftb parameters generation.
        The folder will be created in the `calc_dir`, where DFTB calculation will be performed.
        Also, the core skf files will be symlinked to the `calc_dir/skf` directory.

        Parameters:
        -----------
        all_elements: List[str]
            List of all chemical elements in the system.
        opt_elements: List[str]
            List of chemical elements for which we want to generate DFTB parameters.
        calc_dir: Path
            Path to the future DFTB calculation directory.

        Returns:
        --------
        Path
            Path to the directory where `skf` files will be generated.
        '''

        msg: str = f'The path {calc_dir} is not a directory!'
        assert calc_dir.is_dir(), msg

        calc_skf_fold: Path = calc_dir / 'skf'
        calc_skf_fold.mkdir(parents=True, exist_ok=True)

        # create a symlink of the core skf files to the calc folder
        if self.pre_calculation_dir is not None:
            if list(self.pre_calculation_dir.glob('*.skf')):
                for el1 in all_elements:
                    for el2 in all_elements:
                        if el2 not in opt_elements and el1 not in opt_elements:
                            src_skf_file = self.pre_calculation_dir / f'{el1}-{el2}.skf'
                            msg: str = f'{src_skf_file} does not exist. Check it carefully files in core skf folder.'
                            assert src_skf_file.is_file(), msg
                            target = calc_skf_fold / f'{el1}-{el2}.skf'
                            target.unlink(missing_ok=True)
                            target.symlink_to(src_skf_file)
        return calc_skf_fold

    def check_skf_files(self, all_elements: list[str], calc_skf_fold: Path = Path.cwd()):
        '''
        Check if all skf files are generated correctly.

        Parameters:
        -----------
        all_elements: List[str]
            List of all chemical elements in the system.
        calc_skf_fold: Path
            Path to the directory with `skf` files.
        '''

        assert calc_skf_fold.is_dir(), f'The path {calc_skf_fold} is not a directory!'
        for el1 in all_elements:
            for el2 in all_elements:
                skf_file = calc_skf_fold / f'{el1}-{el2}.skf'
                msg = f'{skf_file} does not exist. Check carefully if all skf files\
                        are generated correctly or exist in `core_skf_dir`.'
                assert skf_file.is_file(), msg

    def dump_params(self, params: DftbAtomsParameters, calc_dir: Path = Path.cwd()):
        '''
        Save parameters to the `calc_dir/params.json` file.

        Parameters:
        -----------
        params: DftbAtomsParameters
            Dictionary with parameters for each element.
        calc_dir: Path
            Path to the future DFTB calculation directory.
        '''

        assert calc_dir.is_dir(), f'The path {calc_dir} is not a directory!'
        calc_dir.mkdir(parents=True, exist_ok=True)

        params_file = calc_dir / 'params.json'
        with params_file.open('w') as f:
            json.dump(params.to_dict(), f, indent=4)
