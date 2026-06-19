import argparse
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from dsko.cli.generate import CLICommand


def _make_args(**overrides):
    defaults = {
        'type': '3ob',
        'species': 'C,O',
        'params_json': None,
        'config': None,
        'skgenerator_type': 'skprogs',
        'xc': 'PBE',
        'superposition': 'potential',
        'verbose_skgen': False,
        'structure': None,
        'reference_bs': None,
        'n_val_electrons': None,
        'name': 'system',
        'dftb_model': 'dftb2',
        'npoints': 200,
        'scc_tolerance': 1e-6,
        'fermi_temperature': 1e-4,
        'no_shell_resolved_scc': False,
        'fermi_label': None,
        'emin': None,
        'emax': None,
        'outdir': 'test_output',
    }
    defaults.update(overrides)
    return argparse.Namespace(**defaults)


class TestCLICommand(unittest.TestCase):
    @patch('dsko.cli.generate.calc_band')
    @patch('dsko.cli.generate._build_skgenerator')
    @patch('dsko.cli.generate._load_published_parameters')
    @patch('dsko.cli.generate.Path.mkdir')
    def test_run_legacy_mode(self, mock_mkdir, mock_load_published, mock_build_skgenerator, mock_calc_band):
        args = _make_args()
        params = MagicMock()
        params.all_elements = ['O', 'C']
        skgenerator = MagicMock()

        mock_load_published.return_value = params
        mock_build_skgenerator.return_value = skgenerator

        CLICommand.run(args)

        mock_mkdir.assert_called_once_with(parents=True, exist_ok=True)
        mock_load_published.assert_called_once_with('3ob', ['C', 'O'])
        skgenerator.prepare.assert_called_once_with(params, elements=['C', 'O'])
        skgenerator.generate_skf.assert_called_once_with(
            all_elements=['C', 'O'],
            opt_elements=['C', 'O'],
            params=params,
            outdir=Path('test_output'),
        )
        mock_calc_band.assert_not_called()

    @patch('dsko.cli.generate._build_skgenerator')
    @patch('dsko.cli.generate._subset_params')
    @patch('dsko.cli.generate._load_json_parameters')
    @patch('dsko.cli.generate.Path.exists', return_value=True)
    @patch('dsko.cli.generate.Path.mkdir')
    def test_run_params_json_with_species_filter(
        self,
        mock_mkdir,
        _mock_exists,
        mock_load_json,
        mock_subset_params,
        mock_build_skgenerator,
    ):
        args = _make_args(type=None, params_json='params.json', species='C,O')
        loaded_params = MagicMock()
        subset_params = MagicMock()
        subset_params.all_elements = ['O', 'C']
        skgenerator = MagicMock()

        mock_load_json.return_value = loaded_params
        mock_subset_params.return_value = subset_params
        mock_build_skgenerator.return_value = skgenerator

        CLICommand.run(args)

        mock_mkdir.assert_called_once_with(parents=True, exist_ok=True)
        mock_load_json.assert_called_once_with(Path('params.json'))
        mock_subset_params.assert_called_once_with(loaded_params, ['C', 'O'])
        skgenerator.prepare.assert_called_once_with(subset_params, elements=['C', 'O'])
        skgenerator.generate_skf.assert_called_once_with(
            all_elements=['C', 'O'],
            opt_elements=['C', 'O'],
            params=subset_params,
            outdir=Path('test_output'),
        )

    @patch('dsko.cli.generate.plot_diff_bands')
    @patch('dsko.cli.generate.align_band_structure')
    @patch('dsko.cli.generate.calc_band')
    @patch('dsko.cli.generate.SystemInput.from_args')
    @patch('dsko.cli.generate._build_skgenerator')
    @patch('dsko.cli.generate._subset_params')
    @patch('dsko.cli.generate._load_json_parameters')
    @patch('dsko.cli.generate.Path.mkdir')
    def test_run_compare_mode(
        self,
        mock_mkdir,
        mock_load_json,
        mock_subset_params,
        mock_build_skgenerator,
        mock_system_input_from_args,
        mock_calc_band,
        mock_align_band_structure,
        mock_plot_diff_bands,
    ):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            params_json = tmp_path / 'params.json'
            structure = tmp_path / 'structure.vasp'
            reference_bs = tmp_path / 'ref_bs.json'
            outdir = tmp_path / 'generated'
            params_json.write_text('{}')
            structure.write_text('dummy')
            reference_bs.write_text('{}')

            args = _make_args(
                type=None,
                species=None,
                params_json=str(params_json),
                structure=str(structure),
                reference_bs=str(reference_bs),
                n_val_electrons=36,
                fermi_label='G',
                emin=-8.0,
                emax=6.0,
                outdir=str(outdir),
            )

            loaded_params = MagicMock()
            reduced_params = MagicMock()
            reduced_params.__getitem__.side_effect = lambda el: {
                'O': SimpleNamespace(N_val_electrons=6),
                'C': SimpleNamespace(N_val_electrons=4),
            }[el]
            skgenerator = MagicMock()
            system_input = MagicMock()
            system_input.structure.get_chemical_symbols.return_value = ['O', 'C', 'C']
            system_input.N_val_electrons = 36
            system_input.plot_options = {'plot_title': 'x'}
            ref_bs = MagicMock()
            system_input.band_structure = MagicMock()
            system_input.band_structure.subtract_reference.return_value = ref_bs
            calc_bs = MagicMock()
            aligned_bs = MagicMock()
            aligner = MagicMock()
            aligner.subtract_reference.return_value = aligned_bs

            mock_load_json.return_value = loaded_params
            mock_subset_params.return_value = reduced_params
            mock_build_skgenerator.return_value = skgenerator
            mock_system_input_from_args.return_value = system_input
            mock_calc_band.return_value = calc_bs
            mock_align_band_structure.return_value = aligner

            CLICommand.run(args)

            mock_mkdir.assert_called_once_with(parents=True, exist_ok=True)
            mock_subset_params.assert_called_once_with(loaded_params, ['C', 'O'])
            mock_system_input_from_args.assert_called_once_with(
                structure=structure,
                band_structure=reference_bs,
                N_val_electrons=36,
                name='system',
                plot_options={'fermi_label': 'G', 'emin': -8.0, 'emax': 6.0},
            )
            skgenerator.prepare.assert_called_once_with(reduced_params, elements=['C', 'O'])
            skgenerator.generate_skf.assert_called_once_with(
                all_elements=['C', 'O'],
                opt_elements=['C', 'O'],
                params=reduced_params,
                outdir=outdir,
            )
            mock_calc_band.assert_called_once_with(
                system_input=system_input,
                dftb_atoms_params=reduced_params,
                npoints=200,
                dftb_model='dftb2',
                calc_dir=outdir / 'dftb_calculation',
                skf_dir=outdir,
                name='system',
                ShellResolvedSCC=True,
                SCCTolerance=1e-6,
                fermi_temperature=1e-4,
            )
            mock_align_band_structure.assert_called_once_with(calc_bs, 14, **system_input.plot_options)
            system_input.band_structure.subtract_reference.assert_called_once_with()
            mock_plot_diff_bands.assert_called_once_with(
                ref_bs,
                aligned_bs,
                filename_template=outdir / 'band_comparison',
                **system_input.plot_options,
            )
            aligned_bs.write.assert_called_once_with(outdir / 'dftb_bs_aligned.json')

    @patch('dsko.cli.generate.plot_diff_bands')
    @patch('dsko.cli.generate.align_band_structure')
    @patch('dsko.cli.generate.calc_band')
    @patch('dsko.cli.generate._build_skgenerator_from_config')
    @patch('dsko.cli.generate._subset_params')
    @patch('dsko.cli.generate._load_json_parameters')
    @patch('dsko.cli.generate._load_generate_config')
    def test_run_config_mode(
        self,
        mock_load_generate_config,
        mock_load_json,
        mock_subset_params,
        mock_build_skgenerator_from_config,
        mock_calc_band,
        mock_align_band_structure,
        mock_plot_diff_bands,
    ):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            config_path = tmp_path / 'input.yaml'
            params_json = tmp_path / 'params.json'
            outdir = tmp_path / 'generated'
            config_path.write_text('dummy')
            params_json.write_text('{}')

            args = _make_args(
                type=None,
                species=None,
                params_json='params.json',
                config=str(config_path),
                structure=None,
                reference_bs=None,
                n_val_electrons=None,
                outdir=str(outdir),
            )

            loaded_params = MagicMock()
            reduced_params = MagicMock()
            reduced_params.__getitem__.side_effect = lambda el: {'Li': SimpleNamespace(N_val_electrons=1)}[el]
            skgenerator = MagicMock()
            system_input = MagicMock()
            system_input.name = 'bcc_li'
            system_input.structure.get_chemical_symbols.return_value = ['Li']
            system_input.N_val_electrons = 3
            system_input.plot_options = {}
            system_input.bs_weight = 1.0
            system_input.dm.diff.return_value = 0.5
            ref_bs = MagicMock()
            system_input.band_structure = MagicMock()
            system_input.band_structure.subtract_reference.return_value = ref_bs
            calc_bs = MagicMock()
            aligned_bs = MagicMock()
            aligner = MagicMock()
            aligner.subtract_reference.return_value = aligned_bs

            mock_load_generate_config.return_value = (
                [system_input],
                {'type': 'skprogs', 'xc': 'PBE', 'superposition': 'potential'},
                {'ShellResolvedSCC': True},
                'dftb2',
                None,
                None,
            )
            mock_load_json.return_value = loaded_params
            mock_subset_params.return_value = reduced_params
            mock_build_skgenerator_from_config.return_value = skgenerator
            mock_calc_band.return_value = calc_bs
            mock_align_band_structure.return_value = aligner

            CLICommand.run(args)

            mock_load_generate_config.assert_called_once_with(config_path)
            mock_load_json.assert_called_once()
            loaded_params_path = mock_load_json.call_args.args[0]
            self.assertTrue(loaded_params_path.samefile(params_json))
            mock_subset_params.assert_called_once_with(loaded_params, ['Li'])
            skgenerator.prepare.assert_called_once_with(reduced_params, elements=['Li'])
            skgenerator.generate_skf.assert_called_once_with(
                all_elements=['Li'],
                opt_elements=['Li'],
                params=reduced_params,
                outdir=outdir,
            )
            mock_calc_band.assert_called_once_with(
                system_input=system_input,
                dftb_atoms_params=reduced_params,
                npoints=200,
                dftb_model='dftb2',
                calc_dir=outdir / 'dftb_calculation' / 'bcc_li',
                skf_dir=outdir,
                name='bcc_li',
                ShellResolvedSCC=True,
                SCCTolerance=1e-6,
                fermi_temperature=1e-4,
            )
            mock_align_band_structure.assert_called_once_with(calc_bs, 1, **system_input.plot_options)
            mock_plot_diff_bands.assert_called_once_with(
                ref_bs,
                aligned_bs,
                filename_template=outdir / 'band_comparison',
                **system_input.plot_options,
            )
            system_input.dm.diff.assert_called_once_with(bs1=ref_bs, bs2=aligned_bs, N_val_e1=3, N_val_e2=1)
            bs_costs_path = outdir / 'bs_costs.json'
            self.assertTrue(bs_costs_path.exists())
            bs_costs_payload = json.loads(bs_costs_path.read_text())
            self.assertEqual(bs_costs_payload['bs_cost_per_system_raw']['bcc_li'], 0.5)
            self.assertEqual(bs_costs_payload['bs_cost_per_system_weighted']['bcc_li'], 0.5)
            self.assertEqual(bs_costs_payload['bs_cost_weights']['bcc_li'], 1.0)
            self.assertEqual(bs_costs_payload['bs_cost_mean_raw'], 0.5)
            self.assertEqual(bs_costs_payload['bs_cost_mean_weighted'], 0.5)

    def test_run_raises_exception_unsupported_type(self):
        args = _make_args(type='unsupported_type')

        with self.assertRaises(AssertionError) as cm:
            CLICommand.run(args)
        self.assertEqual(
            str(cm.exception),
            'The type of parameters unsupported_type is not supported!\nSee help for more information.',
        )

    def test_run_raises_exception_species(self):
        args = _make_args(species='C,O,unsupported_species')

        with self.assertRaises(AssertionError) as cm:
            CLICommand.run(args)
        self.assertEqual(str(cm.exception), 'The species unsupported_species is not supported for 3ob set!')

    def test_run_raises_if_type_and_params_json_used_together(self):
        args = _make_args(params_json='params.json')

        with self.assertRaises(AssertionError) as cm:
            CLICommand.run(args)
        self.assertEqual(str(cm.exception), 'Use either --params-json mode OR --type mode, not both.')

    def test_add_arguments(self):
        parser = MagicMock()
        CLICommand.add_arguments(parser)

        self.assertGreater(parser.add_argument.call_count, 10)
        option_map = {call[0]: call[1] for call in parser.add_argument.call_args_list}

        self.assertIn(('-t', '--type'), option_map)
        self.assertEqual(option_map[('-t', '--type')]['dest'], 'type')
        self.assertIn(('--params-json',), option_map)
        self.assertEqual(option_map[('--params-json',)]['dest'], 'params_json')
        self.assertIn(('-c', '--config'), option_map)
        self.assertEqual(option_map[('-c', '--config')]['dest'], 'config')
        self.assertIn(('--reference-bs',), option_map)
        self.assertEqual(option_map[('--reference-bs',)]['dest'], 'reference_bs')
        self.assertIn(('--fermi-label',), option_map)
        self.assertEqual(option_map[('--fermi-label',)]['dest'], 'fermi_label')
        self.assertIn(('--emin',), option_map)
        self.assertEqual(option_map[('--emin',)]['dest'], 'emin')
        self.assertIn(('--emax',), option_map)
        self.assertEqual(option_map[('--emax',)]['dest'], 'emax')
        self.assertIn(('-o', '--outdir'), option_map)
        self.assertEqual(option_map[('-o', '--outdir')]['default'], Path.cwd())


if __name__ == '__main__':
    unittest.main()
