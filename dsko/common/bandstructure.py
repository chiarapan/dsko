from math import ceil
from pathlib import Path

import numpy as np
from ase.spectrum.band_structure import BandStructure as BS

from dsko.common.utils import round_to_unit_cell

# Bound for the band structure plotting
EMIN: float = -15
EMAX: float = 15


def special_points_energies(band_structure: BS) -> dict[str, list]:
    '''
    Extract the energies of the special points from the band structure.
    '''

    special_pts = band_structure.path.special_points
    sp_pts_names = [key for key in special_pts if len(key) == 1]
    kpts = round_to_unit_cell(band_structure.path.kpts)
    energies = band_structure.energies

    kpts_energies: dict[str, list] = {}
    for sp_pt_name, sp_pt_coord in special_pts.items():
        # Skipping the special points with the same name,
        # e.g. if we have `L` and `L1` on a band structure, we skip `L1`,
        # because it is the same as `L`
        if len(sp_pt_name) > 1:
            continue

        for i, kpt in enumerate(kpts):
            if np.allclose(round_to_unit_cell(sp_pt_coord), kpt, atol=1e-3):
                kpts_energies[sp_pt_name] = energies[:, i, :]
                break
    msg = 'The number of special points is not the same as the number of k-points'
    assert len(kpts_energies) == len(sp_pts_names), msg
    return kpts_energies


def align_band_structure(band_structure: BS, N_val_e: int, fermi_label: str | None = None, **kwargs) -> BS:
    assert N_val_e > 0, 'Number of valence electrons should be larger than 0'

    homo_id = ceil(N_val_e / 2) - 1
    # lumo_id = ceil(N_val_e / 2)
    # lumo_e = band_structure.energies[:, :, lumo_id]
    # homo_e = band_structure.energies[:, :, homo_id]

    if fermi_label is not None:
        assert fermi_label in band_structure.path.special_points
        # align to chosen/arbitrary special point;
        # e.g. for conductors: if the position of the fermi level in the bandpath is known, align to it
        kpts_energies: dict[str, list] = special_points_energies(band_structure)
        # Aligning always by the spin up bands
        band_structure._reference = kpts_energies[fermi_label][0, homo_id]
    # else:
    #     # Aligning always by the spin up bands
    #     band_structure._reference = np.max(homo_e[0])

    return band_structure


def plot_diff_bands(bs1: BS, bs2: BS, filename_template: Path, emin: float = EMIN, emax: float = EMAX, **kwargs):
    import matplotlib

    matplotlib.use('Agg')

    from matplotlib import pyplot as plt

    plt.figure(figsize=(10, 6))

    fig = plt.gcf()
    fig.clf()
    ax = plt.gca()

    common_params = {'ax': ax, 'show': False, 'linewidth': 1.0, 'emin': emin, 'emax': emax}

    if bs1.energies.shape[0] == 1:
        bs1.plot(color='blue', label='DFT', **common_params)
        bs2.plot(color='red', label='DFTB', **common_params)
    elif bs1.energies.shape[0] == 2:
        bs1.plot(color='blue', label='DFT spin up', spin=0, **common_params)
        bs1.plot(color='blue', label='DFT spin down', linestyle='--', spin=1, **common_params)
        bs2.plot(color='red', label='DFTB spin up', spin=0, **common_params)
        bs2.plot(color='red', label='DFTB spin down', linestyle='--', spin=1, **common_params)

    fig.savefig(filename_template.with_suffix('.pdf'), dpi=300)
    fig.savefig(filename_template.with_suffix('.png'), dpi=300)
    plt.close(fig)
