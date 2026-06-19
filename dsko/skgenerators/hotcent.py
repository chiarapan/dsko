from pathlib import Path

from ase.data import chemical_symbols
from hotcent.atomic_dft import AtomicDFT
from hotcent.confinement import PowerConfinement, WoodsSaxonConfinement
from hotcent.offsite_twocenter import Offsite2cTable as SlaterKosterTable

from dsko.common.params import AtomParameters, DftbAtomsParameters
from dsko.skgenerators import SkGenerator


class Hotcent(SkGenerator):
    def __init__(self, xc: str, superposition: str, dftb_model: str = 'dftb2'):
        super().__init__(dftb_model=dftb_model)
        self.xc = xc
        self.superposition = superposition

    def __del__(self):
        super().__del__()

    def generate_skf(
        self,
        all_elements: list[str],
        opt_elements: list[str],
        params: DftbAtomsParameters,
        outdir: Path = Path.cwd(),
        log: Path | None = None,
    ):
        """
        Generate skf file(s) for given elements

        Parameters:
            params: dictionary of parameters for each element
            outdir: folder to store skf files

        Return:
            skf file
        """

        for el in params.all_elements:
            assert el in chemical_symbols, f"Element {el} does not exist in the periodic table"

        outdir.mkdir(parents=True, exist_ok=True)

        if log is None:
            log = outdir / 'hotpot.log'
        hot_log = open(log, 'w')
        rmin, dr, N = 0.4, 0.02, 600

        for ela in opt_elements:
            p_a = params[ela]
            for elb in all_elements:
                p_b = params[elb]

                skf_file = outdir / f'{ela}-{elb}.skf'
                if skf_file.is_symlink() or (skf_file.exists() and skf_file.stat().st_size):
                    # if `skf_file` exists already, we skip it and continue to the next element pair
                    continue

                # print(f"Hi, {skf_file.name} not existed! I am gonna create it")
                hot_log.write(f'writing {ela}_{elb}.skf\n')
                hot_log.flush()
                hot_log.write(f'{str(p_a)}\n')
                hot_log.write(f'{str(p_b)}\n')

                if p_a == p_b:
                    # print(f"Hi, {ela} and {elb} are the same! I just need to calculate it once")
                    atom_a = self.atom_params(dftb_params=p_a, log=outdir / f'{ela}_hotcent.log')
                    atom_b = atom_a
                else:
                    # print(f"Hi, {ela} and {elb} are different! I need to calculate both")
                    atom_a = self.atom_params(dftb_params=p_a, log=outdir / f'{ela}_hotcent.log')
                    atom_b = self.atom_params(dftb_params=p_b, log=outdir / f'{elb}_hotcent.log')

                # run SlaterKosterTable
                sk = SlaterKosterTable(atom_a, atom_b, txt=str(outdir / f'{ela}-{elb}_hotcent.log'))
                sk.run(rmin, dr, N, superposition=self.superposition, xc=self.xc)

                # when ela == elb (eg. H-H or C-C),
                # writing hubbardvalues, eigenvalues, occupations to skf file.
                if ela == elb:
                    sk.write(
                        eigenvalues=p_a.eigenvalues,
                        hubbardvalues=p_a.hubbardus,
                        occupations={
                            key: p_a.el_configuration[key] for key in p_a.el_configuration.keys() if key in p_a.valences
                        },
                        spe=0.0,
                        filename_template=str(outdir) + '/{el1}-{el2}.skf',
                    )
                else:
                    # when ela != elb, don't need write this information to `.skf` file.
                    sk.write(filename_template=str(outdir) + '/{el1}-{el2}.skf')

                    # A-B is written, now we need to write B-A
                    sk = SlaterKosterTable(atom_b, atom_a, txt=str(outdir / f'{elb}-{ela}_hotcent.log'))
                    sk.run(rmin, dr, N, superposition=self.superposition, xc=self.xc)
                    sk.write(filename_template=str(outdir) + '/{el1}-{el2}.skf')

                hot_log.write(f'config_a={p_a.config}\n')
                hot_log.write(f'config_b={p_b.config}\n')
        hot_log.close()

    def prepare(self, *args, **kwargs):
        pass

    def atom_params(self, dftb_params: AtomParameters, log: Path | None = None):
        """
        Run Kohn-Sham all-electron calculations for a given atom

        Parameter:
            dftb_params: wf, density confinement parameters + hubbard correction, eigenvalues, occupations and so on

        Returns:
            AtomicDFT
        """

        el = dftb_params.element

        if log is None:
            log = Path.cwd() / f'{el}_hotcent.log'

        # print(f'{el} info:')

        # set confinement for each valence
        conf_wf = {}
        if dftb_params.wf_confinement is not None:
            for vo, conf in dftb_params.wf_confinement.items():
                if conf.name == 'WoodsSaxonConfinement':
                    conf_wf[vo] = WoodsSaxonConfinement(w=conf.W, r0=conf.r0, a=conf.a)
                elif conf.name == 'PowerConfinement':
                    conf_wf[vo] = PowerConfinement(r0=conf.r0, s=conf.s)
                elif conf.name == 'QuadraticConfinement':
                    conf.name = 'PowerConfinement'  ## hotcent does not support QuadraticConfinement
                    conf_wf[vo] = PowerConfinement(r0=conf.r0, s=2)
                else:
                    raise NotImplementedError

        conf_dens = {}
        if dftb_params.density_confinement is not None:
            if dftb_params.density_confinement.name == 'WoodsSaxonConfinement':
                conf_dens = WoodsSaxonConfinement(
                    w=dftb_params.density_confinement.W,
                    r0=dftb_params.density_confinement.r0,
                    a=dftb_params.density_confinement.a,
                )
            elif dftb_params.density_confinement.name == 'PowerConfinement':
                conf_dens = PowerConfinement(r0=dftb_params.density_confinement.r0, s=dftb_params.density_confinement.s)
            elif dftb_params.density_confinement.name == 'QuadraticConfinement':
                conf.name = 'PowerConfinement'  ## hotcent does not support QuadraticConfinement
                conf_dens = PowerConfinement(r0=dftb_params.density_confinement.r0, s=2)
            else:
                raise NotImplementedError

        atom = AtomicDFT(
            symbol=el,
            xc=self.xc,
            configuration=dftb_params.config,
            valence=dftb_params.valences,
            scalarrel=False,
            confinement=conf_dens,
            wf_confinement=conf_wf,
            txt=str(log),
        )
        atom.run()

        return atom
