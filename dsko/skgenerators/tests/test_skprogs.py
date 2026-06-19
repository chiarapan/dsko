import glob
import shutil
import unittest
from copy import copy
from pathlib import Path

from dsko.common.confinements import PowerConfinement, WoodsSaxonConfinement
from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.skgenerators.skprogs import SkProgs

OUTPUTS_DIR = Path.cwd() / 'outputs'


def atom_calc_files_same(pre_calc_dir: Path, out_dir: Path, el: str) -> bool:
    atom_calc_fold = pre_calc_dir / f'_build/{el.lower()}'
    assert atom_calc_fold.is_dir()
    atom_run_calcs = [Path(path).name for path in glob.glob(str(atom_calc_fold / 'atom.*'))]

    twocent_atom_calc_fold = out_dir / f'_build/{el.lower()}'
    assert twocent_atom_calc_fold.is_dir()
    twocent_atom_run_calcs = [Path(path).name for path in glob.glob(str(twocent_atom_calc_fold / 'atom.*'))]

    return atom_run_calcs == twocent_atom_run_calcs


class TestSkProgs_PowerConfinement(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.outdir = OUTPUTS_DIR / 'skgen_sktable_power'
        cls.outdir.mkdir(exist_ok=True, parents=True)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.outdir, ignore_errors=True)

    def test_H_O(self):
        all_elements = ['H', 'O']
        opt_elements = ['O']
        params = [
            AtomParameters.from_args('H', wf_confinement={'1s': PowerConfinement(r0=3.0, s=2.0)}),
            AtomParameters.from_args(
                'O', wf_confinement={'2s': PowerConfinement(r0=2.3, s=2.0), '2p': PowerConfinement(r0=2.3, s=2.0)}
            ),
        ]
        params = DftbAtomsParameters(params)
        outdir = self.outdir / 'H_O'

        skprogs = SkProgs(xc='PBE', superposition='potential')
        skprogs.prepare(params, elements=all_elements)
        skprogs.generate_skf(all_elements, opt_elements, params, outdir)

        # Check that skdef.hsd was created
        self.assertTrue((outdir / 'skdef.hsd').exists())

        # Check that sktable files were created for each element
        for el in all_elements:
            for el2 in opt_elements:
                self.assertTrue((outdir / f'{el}-{el2}.skf').exists())
                if el != el2:
                    self.assertTrue((outdir / f'{el2}-{el}.skf').exists())
        self.assertFalse((outdir / '_build').is_dir())

    def test_H_O_verbose(self):
        all_elements = ['H', 'O']
        opt_elements = ['O']
        params = [
            AtomParameters.from_args('H', wf_confinement={'1s': PowerConfinement(r0=3.0, s=2.0)}),
            AtomParameters.from_args(
                'O', wf_confinement={'2s': PowerConfinement(r0=2.3, s=2.0), '2p': PowerConfinement(r0=2.3, s=2.0)}
            ),
        ]
        params = DftbAtomsParameters(params)
        outdir = self.outdir / 'H_O_verbose'

        skprogs = SkProgs(xc='PBE', superposition='potential', verbose=True)
        skprogs.prepare(params, elements=all_elements)
        skprogs.generate_skf(all_elements, opt_elements, params, outdir)

        # Check whether atom.* files are the same in _build folder of pre_calc and out_dir
        for el in all_elements:
            self.assertTrue(atom_calc_files_same(outdir, outdir, el))

        # Check that skdef.hsd was created
        self.assertTrue((outdir / 'skdef.hsd').exists())

        # Check that sktable files were created for each element
        for el in all_elements:
            for el2 in opt_elements:
                self.assertTrue((outdir / f'{el}-{el2}.skf').exists())
                if el != el2:
                    self.assertTrue((outdir / f'{el2}-{el}.skf').exists())
        self.assertTrue((outdir / '_build').is_dir())

    def test_H_O_U_E(self):
        all_elements = ['H', 'O']
        opt_elements = ['O']
        default_params = [
            AtomParameters.from_args(
                'H',
                wf_confinement={'1s': PowerConfinement(r0=3.0, s=2.0)},
                eigenvalues={'1s': -0.23},
                hubbardus={'1s': 0.41},
            ),
            AtomParameters.from_args(
                'O', wf_confinement={'2s': PowerConfinement(r0=2.3, s=2.0), '2p': PowerConfinement(r0=2.3, s=2.0)}
            ),
        ]
        default_params = DftbAtomsParameters(default_params)
        outdir = self.outdir / 'H_O_U_E'

        skprogs = SkProgs(xc='PBE', superposition='potential')
        skprogs.prepare(default_params, elements=all_elements)
        params = copy(default_params)
        self.assertTrue(params['H'].eigenvalues == {'1s': -0.23})
        self.assertTrue(params['H'].hubbardus == {'1s': 0.41})
        skprogs.generate_skf(all_elements, opt_elements, params, outdir)

        # Check that skdef.hsd was created
        self.assertTrue((outdir / 'skdef.hsd').exists())

        # Check that sktable files were created for each element
        for el in all_elements:
            for el2 in opt_elements:
                self.assertTrue((outdir / f'{el}-{el2}.skf').exists())
                if el != el2:
                    self.assertTrue((outdir / f'{el2}-{el}.skf').exists())

    def test_Ti_Ti(self):
        all_elements = ['Ti']
        opt_elements = all_elements

        params = DftbAtomsParameters(
            [
                AtomParameters.from_args(
                    'Ti',
                    wf_confinement={
                        '4s': PowerConfinement(r0=4.3, s=2.0),
                        '4p': PowerConfinement(r0=4.3, s=2.0),
                        '3d': PowerConfinement(r0=4.3, s=2.0),
                    },
                )
            ]
        )
        log = None
        outdir = self.outdir / 'Ti_Ti'

        skprogs = SkProgs(xc='PBE', superposition='potential')
        skprogs.prepare(params, elements=all_elements)
        skprogs.generate_skf(all_elements, opt_elements, params, outdir, log)

        # Check that skdef.hsd was created
        self.assertTrue((outdir / 'skdef.hsd').exists())

        # Check that sktable files were created for each element
        for el in all_elements:
            for el2 in opt_elements:
                self.assertTrue((outdir / f'{el}-{el2}.skf').exists())
                if el != el2:
                    self.assertTrue((outdir / f'{el2}-{el}.skf').exists())

    def test_Ti_O(self):
        all_elements = ['Ti', 'O']
        opt_elements = ['O']

        params = DftbAtomsParameters(
            [
                AtomParameters.from_args(
                    'Ti',
                    wf_confinement={
                        '4s': PowerConfinement(r0=4.3, s=2.0),
                        '4p': PowerConfinement(r0=4.3, s=2.0),
                        '3d': PowerConfinement(r0=4.3, s=2.0),
                    },
                ),
                AtomParameters.from_args(
                    'O', wf_confinement={'2s': PowerConfinement(r0=2.3, s=2.0), '2p': PowerConfinement(r0=2.3, s=2.0)}
                ),
            ]
        )
        outdir = self.outdir / 'Ti_O'

        skprogs = SkProgs(xc='PBE', superposition='potential')
        skprogs.prepare(params, elements=all_elements)
        skprogs.generate_skf(all_elements, opt_elements, params, outdir)

        # Check that skdef.hsd was created
        self.assertTrue((outdir / 'skdef.hsd').exists())

        # Check that sktable files were created for each element
        for el in all_elements:
            for el2 in opt_elements:
                self.assertTrue((outdir / f'{el}-{el2}.skf').exists())
                if el != el2:
                    self.assertTrue((outdir / f'{el2}-{el}.skf').exists())


class TestSkProgs_WSConfinement(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.outdir = OUTPUTS_DIR / 'skgen_sktable_ws'
        if cls.outdir.is_dir():
            shutil.rmtree(cls.outdir)
        cls.outdir.mkdir(exist_ok=True, parents=True)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.outdir, ignore_errors=True)

    def test_H_O_verbose(self):
        all_elements = ['H', 'O']
        opt_elements = ['O']
        params = [
            AtomParameters.from_args('H', wf_confinement={'1s': WoodsSaxonConfinement(r0=3.0, a=2.0, W=100)}),
            AtomParameters.from_args(
                'O',
                wf_confinement={
                    '2s': WoodsSaxonConfinement(r0=2.3, a=2.0, W=100),
                    '2p': WoodsSaxonConfinement(r0=2.3, a=2.0, W=100),
                },
            ),
        ]
        params = DftbAtomsParameters(params)
        outdir = self.outdir

        skprogs = SkProgs(xc='PBE', superposition='potential', verbose=True)
        skprogs.prepare(params, elements=all_elements)
        skprogs.generate_skf(all_elements, opt_elements, params, outdir)

        # Check whether atom.* files are the same in _build folder of pre_calc and out_dir
        for el in all_elements:
            self.assertTrue(atom_calc_files_same(outdir, outdir, el))

        # Check that skdef.hsd was created
        self.assertTrue((outdir / 'skdef.hsd').exists())

        # Check that sktable files were created for each element
        for el in all_elements:
            for el2 in opt_elements:
                self.assertTrue((outdir / f'{el}-{el2}.skf').exists())
                if el != el2:
                    self.assertTrue((outdir / f'{el2}-{el}.skf').exists())
        self.assertTrue((outdir / '_build').is_dir())
