import json
import shutil
import unittest
from copy import copy
from pathlib import Path

from dsko.common.confinements import PowerConfinement
from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.skgenerators.hotcent import Hotcent

INPUTS_DIR = Path(__file__).parent / "inputs"
OUTPUTS_DIR = Path.cwd() / "outputs"


class TestSkProgs_PowerConfinement(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.outdir = OUTPUTS_DIR / 'hotcent_power'
        if cls.outdir.is_dir():
            shutil.rmtree(cls.outdir)
        cls.outdir.mkdir(exist_ok=True, parents=True)

        cls.params_H_O = DftbAtomsParameters.from_dict(json.load(open(INPUTS_DIR / 'dftb_params_H_O.json')))

        cls.xc = 'GGA_X_PBE+GGA_C_PBE'
        cls.superposition = 'density'

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.outdir, ignore_errors=True)

    def test_H_O(self):
        all_elements = ['H', 'O']
        opt_elements = ['O']
        outdir = self.outdir / 'H_O'

        hotcent = Hotcent(xc=self.xc, superposition=self.superposition)
        hotcent.prepare(self.params_H_O)
        hotcent.generate_skf(all_elements, opt_elements, self.params_H_O, outdir)

        # Check that sktable files were created for each element
        for el in all_elements:
            for el2 in opt_elements:
                self.assertTrue((outdir / f'{el}-{el2}.skf').exists())
                if el != el2:
                    self.assertTrue((outdir / f'{el2}-{el}.skf').exists())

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

        hotcent = Hotcent(xc=self.xc, superposition=self.superposition)
        hotcent.prepare(default_params)
        params = copy(default_params)
        params['H'].eigenvalues = {'1s': -0.23}
        params['H'].hubbardus = {'1s': 0.41}
        hotcent.generate_skf(all_elements, opt_elements, params, outdir)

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

        hotcent = Hotcent(xc=self.xc, superposition=self.superposition)
        hotcent.prepare(params)
        hotcent.generate_skf(all_elements, opt_elements, params, outdir, log)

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

        hotcent = Hotcent(xc=self.xc, superposition=self.superposition)
        hotcent.prepare(params)
        hotcent.generate_skf(all_elements, opt_elements, params, outdir)

        # Check that sktable files were created for each element
        for el in all_elements:
            for el2 in opt_elements:
                self.assertTrue((outdir / f'{el}-{el2}.skf').exists())
                if el != el2:
                    self.assertTrue((outdir / f'{el2}-{el}.skf').exists())


class TestSkProgs_WSConfinement(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.outdir = OUTPUTS_DIR / 'hotcent_ws'
        if cls.outdir.is_dir():
            shutil.rmtree(cls.outdir)
        cls.outdir.mkdir(exist_ok=True)

        cls.params_H_O = DftbAtomsParameters.from_dict(json.load(open(INPUTS_DIR / 'dftb_params_H_O.json')))

        cls.xc = 'GGA_X_PBE+GGA_C_PBE'
        cls.superposition = 'density'

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.outdir, ignore_errors=True)

    def test_H_O(self):
        all_elements = ['H', 'O']
        opt_elements = ['O']
        outdir = self.outdir

        hotcent = Hotcent(xc=self.xc, superposition=self.superposition)
        hotcent.prepare(self.params_H_O)
        hotcent.generate_skf(all_elements, opt_elements, self.params_H_O, outdir)

        # Check that sktable files were created for each element
        for el in all_elements:
            for el2 in opt_elements:
                self.assertTrue((outdir / f'{el}-{el2}.skf').exists())
                if el != el2:
                    self.assertTrue((outdir / f'{el2}-{el}.skf').exists())
