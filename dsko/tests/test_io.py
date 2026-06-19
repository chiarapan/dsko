import shutil
import unittest
from pathlib import Path

from dsko.common.confinements import PowerConfinement
from dsko.common.io import AllResults, IOEngine
from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.common.targets import Targets

OUTPUTS_DIR = Path.cwd() / 'outputs'


class TestIOEngine(unittest.TestCase):
    def setUp(self):
        self.valences = {'H': ['1s'], 'O': ['2s', '2p']}
        targets = {'wf_conf': {'O': 'power'}, 'dens_conf': 'power', 'U': ['H', 'O'], 'E': ['H', 'O']}
        self.targets = Targets(targets=targets, valences=self.valences)
        self.outdir = OUTPUTS_DIR / 'test_io'
        cost_names = ['cost_H2O']
        self.io_engine = IOEngine(cost_names=cost_names, targets=self.targets, outdir=self.outdir)
        self.params = DftbAtomsParameters()
        self.params.add(
            AtomParameters.from_args(
                element='H',
                wf_confinement={'1s': PowerConfinement(r0=0.1, s=0.2)},
                density_confinement=PowerConfinement(r0=0.3, s=0.4),
                hubbardus=0.5,
                eigenvalues=0.6,
            )
        )
        self.params.add(
            AtomParameters.from_args(
                element='O',
                wf_confinement={'2s': PowerConfinement(r0=0.7, s=0.8), '2p': PowerConfinement(r0=0.9, s=1.0)},
                density_confinement=PowerConfinement(r0=1.1, s=1.2),
                hubbardus=1.3,
                eigenvalues=1.4,
            )
        )

    def tearDown(self):
        del self.io_engine
        shutil.rmtree(self.outdir)

    def test_write(self):
        costs: list[float] = [0.12345]
        calc_dir = self.outdir / 'calculation'
        step = 99
        self.io_engine.write(step=step, params=self.params, costs=costs, calc_dir=calc_dir)

        # Assert that the output file is created
        self.assertTrue(self.io_engine.out_file.exists())

        # Assert that the output file contains the correct data
        with open(self.io_engine.out_file) as f:
            lines = f.readlines()
            self.assertEqual(len(lines), 2)  # Header + data row
            self.assertIn(str(costs[0]), lines[1])
            self.assertIn(str(step), lines[1])
            self.assertIn(str(calc_dir.name), lines[1])

    def test_read_all_results(self):
        # Create a test CSV file
        csv_file = self.outdir / 'results.csv'
        with open(csv_file, 'w') as f:
            f.write('cost_total,cost_H2O,step,H_1s_r_wf,H_1s_s_wf,O_2s_r_wf,O_2s_s_wf,O_2p_r_wf,O_2p_s_wf,calc_dir\n')
            f.write('0.12345,0.12345,99,0.1,0.2,0.3,0.4,0.5,0.6,calculation\n')

        # Read the results from the CSV file
        results: AllResults = self.io_engine.read_all_results()

        # Assert that the results are correct
        self.assertEqual(len(results.params), 1)
        self.assertEqual(len(results.total_costs), 1)
        self.assertEqual(len(results.calc_dirs), 1)
        self.assertEqual(len(results.steps), 1)
        self.assertEqual(results.params[0]['H_1s_r_wf'], 0.1)
        self.assertEqual(results.total_costs[0], 0.12345)
        self.assertEqual(results.calc_dirs[0], Path('calculation'))
        self.assertEqual(results.steps[0], 99)


class TestAllResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = AllResults()
        cls.results.append(
            total_cost=0.12345,
            costs={'cost_H2O': 0.12345},
            step=99,
            params={
                'H_1s_r_wf': 0.1,
                'H_1s_s_wf': 0.2,
                'H_2s_r_wf': 0.3,
                'H_2s_s_wf': 0.4,
                'O_2s_r_wf': 0.5,
                'O_2s_s_wf': 0.6,
                'O_2p_r_wf': 0.7,
                'O_2p_s_wf': 0.8,
            },
            calc_dir=Path('calculation'),
        )

    def test_best(self):
        best_total_cost, best_costs, step, best_params, best_calc_dir = self.results.best()

        self.assertEqual(best_total_cost, 0.12345)
        self.assertEqual(best_costs, {'cost_H2O': 0.12345})
        self.assertEqual(best_params['H_1s_r_wf'], 0.1)
        self.assertEqual(best_calc_dir, Path('calculation'))
        self.assertEqual(step, 99)

    def test_print_best(self):
        import io
        import sys

        capturedOutput = io.StringIO()
        sys.stdout = capturedOutput
        self.results.print_best()
        sys.stdout = sys.__stdout__
        res_printed = capturedOutput.getvalue()
        self.assertIn('Best cost function: 0.12345', res_printed)
        self.assertIn('Step: 99', res_printed)

    def test_best_folder(self):
        self.assertEqual(self.results.best_folder(), Path('calculation'))
