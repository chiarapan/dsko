from pathlib import Path

import numpy as np
from scipy.interpolate import interp1d
from scipy.signal import correlate
from scipy.stats import wasserstein_distance

# Bound for the DOS plotting
EMIN: float = -15
EMAX: float = 15


def align_dos(ref_energy, ref_dos, target_energy, target_dos):
    """Align target DOS to reference DOS using cross-correlation."""
    # Interpolate target DOS to match reference energy grid
    f = interp1d(target_energy, target_dos, kind='cubic', fill_value='extrapolate')
    target_dos_interp = f(ref_energy)

    # Perform cross-correlation
    correlation = correlate(ref_dos, target_dos_interp, mode='same')
    max_corr_index = np.argmax(correlation)
    shift = ref_energy[max_corr_index] - ref_energy[len(ref_energy) // 2]

    # Apply shift
    aligned_energy = target_energy + shift

    # Interpolate shifted DOS
    f_aligned = interp1d(aligned_energy, target_dos, kind='cubic', fill_value='extrapolate')
    aligned_dos = f_aligned(ref_energy)

    return ref_energy, aligned_dos, shift


def integrate_up_to_fermi(energy, dos, fermi_energy):
    """Integrate DOS up to Fermi energy."""
    # TODO: This is a temporary solution. We need to find a better way to integrate DOS up to Fermi energy.
    EMIN = -50
    mask = (energy <= fermi_energy) & (energy >= EMIN)
    return np.trapezoid(dos[mask], energy[mask])


def compare_dos(energy1, dos1, energy2, dos2, emin: float = EMIN, emax: float = EMAX) -> float:
    # Ensure the energy ranges are the same
    DEF_EMIN, DEF_EMAX = -15, 5
    e_min = max([energy1.min(), energy2.min(), DEF_EMIN])
    e_max = min([energy1.max(), energy2.max(), DEF_EMAX])

    # Interpolate DOS2 onto DOS1's energy grid for comparison
    dos2_interp = np.interp(energy1, energy2, dos2)

    # Trim both DOS to the common energy range
    mask = (energy1 >= e_min) & (energy1 <= e_max)
    energy = energy1[mask]
    dos1_trimmed = dos1[mask]
    dos2_trimmed = dos2_interp[mask]

    # some pDOS are just 0, like d orbital for Si, so we need to normalize it properly
    # Normalize DOS
    sum_dos1, sum_dos2 = np.sum(dos1_trimmed), np.sum(dos2_trimmed)
    if sum_dos1 < 0.1:
        dos1_trimmed += 1e-6
        sum_dos1 = np.sum(dos1_trimmed)
    if sum_dos2 < 0.1:
        dos2_trimmed += 1e-6
        sum_dos2 = np.sum(dos2_trimmed)
    dos1_norm = dos1_trimmed / sum_dos1
    dos2_norm = dos2_trimmed / sum_dos2
    dos1_norm = np.maximum(dos1_norm, 0)
    dos2_norm = np.maximum(dos2_norm, 0)

    # Calculate RMSE
    # rmse = np.sqrt(np.mean((dos1_trimmed - dos2_trimmed) ** 2))

    # Calculate correlation coefficient
    # corr, _ = stats.pearsonr(dos1_trimmed, dos2_trimmed)

    # Calculate integrated absolute difference
    # iad = np.trapezoid(np.abs(dos1_trimmed - dos2_trimmed), energy)

    # Anderson-Darling Test
    # ad_stat, ad_crit, ad_sig = stats.anderson_ksamp([dos1_trimmed, dos2_trimmed])

    # Kullback-Leibler Divergence
    # kl_div = stats.entropy(dos1_norm, dos2_norm)

    # Kolmogorov-Smirnov Test
    # ks_stat, ks_p_value = stats.ks_2samp(dos1_trimmed, dos2_trimmed)

    # Jensen-Shannon Divergence
    # m = 0.5 * (dos1_norm + dos2_norm)
    # js_div = 0.5 * (stats.entropy(dos1_norm, m) + stats.entropy(dos2_norm, m))

    # Wasserstein Distance
    wass_dist = wasserstein_distance(energy, energy, dos1_norm, dos2_norm)

    # Find peak positions
    # peaks1 = energy[np.argmax(dos1_trimmed)]
    # peaks2 = energy[np.argmax(dos2_trimmed)]

    # Calculate DOS at Fermi level (assuming Fermi level is at E=0)
    # fermi_index = np.argmin(np.abs(energy))
    # dos_at_fermi1 = dos1_trimmed[fermi_index]
    # dos_at_fermi2 = dos2_trimmed[fermi_index]

    # Prepare data for trajectory comparison
    # traj1 = np.column_stack((energy, dos1_trimmed))
    # traj2 = np.column_stack((energy, dos2_trimmed))

    # Trajectory comparison metrics
    # pcm = SM.pcm(traj1, traj2)
    # area_between_curves = SM.area_between_two_curves(traj1, traj2)
    # curve_length_measure = SM.curve_length_measure(traj1, traj2)
    # dtw_distance = SM.dtw(traj1, traj2)
    # frechet_dist = SM.frechet_dist(traj1, traj2)

    # Plot comparison
    # plt.figure(figsize=(10, 6))
    # plt.plot(energy, dos1_trimmed, label='DOS 1')
    # plt.plot(energy, dos2_trimmed, label='DOS 2')
    # plt.xlabel('Energy (eV)')
    # plt.ylabel('DOS')
    # plt.legend()
    # plt.title('DOS Comparison')
    # plt.show()

    # Print results
    # print(f"RMSE: {rmse:.4f}")
    # print(f"Correlation Coefficient: {corr:.4f}")
    # print(f"Integrated Absolute Difference: {iad:.4f}")
    # print(f"Anderson-Darling Statistic: {ad_stat:.4f}")
    # print(f"Anderson-Darling Critical Values: {ad_crit}")
    # print(f"Anderson-Darling Significance Levels: {ad_sig}")
    # print(f"Kullback-Leibler Divergence: {kl_div:.4f}")
    # print(f"Kolmogorov-Smirnov Statistic: {ks_stat:.4f}")
    # print(f"Kolmogorov-Smirnov p-value: {ks_p_value:.4f}")
    # print(f"Jensen-Shannon Divergence: {js_div:.4f}")
    # print(f"Wasserstein Distance: {wass_dist:.4f}")
    # # Print trajectory comparison results
    # print(f"\nTrajectory Comparison Metrics:")
    # print(f"Partial Curve Mapping (PCM): {pcm:.4f}")
    # print(f"Area Between Curves: {area_between_curves:.4f}")
    # print(f"Curve Length Measure: {curve_length_measure:.4f}")
    # print(f"Dynamic Time Warping (DTW) Distance: {dtw_distance[0]:.4f}")
    # print(f"Frechet Distance: {frechet_dist:.4f}")

    return wass_dist


def plot_diff_dos(
    energy1,
    dos1,
    energy2,
    dos2,
    filename_template: Path,
    ref_fermi: float = 0.0,
    emin: float = EMIN,
    emax: float = EMAX,
    **kwargs,
):
    """
    Function to plot the difference between two density of states (DOS) curves.
    Args:
        energy1 (array): Energy values for the first DOS.
        dos1 (array): DOS values for the first DOS.
        energy2 (array): Energy values for the second DOS.
        dos2 (array): DOS values for the second DOS.
        filename_template (Path): Path to save the plot.
        ref_fermi (float): Reference Fermi energy. Default is 0.0.
        emin (float): Minimum energy value for plotting. Default is EMIN.
        emax (float): Maximum energy value for plotting. Default is EMAX.
    """

    import matplotlib

    matplotlib.use('Agg')

    from matplotlib import pyplot as plt

    plt.clf()
    plt.figure(figsize=(6, 15))

    fig = plt.gcf()
    fig.clf()

    # plt.plot(energy_qe, dos_qe, linewidth=0.75, color='red')
    plt.plot(dos1, energy1 - ref_fermi, label='REF', color='blue')
    plt.plot(dos2, energy2 - ref_fermi, label='DFTB (aligned)', color='black')

    plt.fill_between(dos1, 0, energy1, where=(energy1 < ref_fermi), facecolor='blue', alpha=0.25)
    plt.fill_between(dos2, 0, energy2, where=(energy2 < ref_fermi), facecolor='black', alpha=0.25)

    plt.legend(['REF', 'DFTB'], loc='upper right')

    mask1 = (energy1 < emax) & (energy1 > emin)
    mask2 = (energy2 < emax) & (energy2 > emin)
    xmax = 1.2 * max([np.max(dos1[mask1]), np.max(dos2[mask2])])

    plt.xlabel('DOS')
    plt.ylabel('Energy (eV)')
    plt.axhline(y=ref_fermi, linewidth=0.5, color='k', linestyle=(0, (8, 10)))
    plt.ylim(emin, emax)
    plt.xlim(0, xmax)

    # plt.text(6, 1.7, 'Fermi energy', fontsize=med, rotation=90)
    plt.savefig(filename_template.with_suffix('.pdf'), dpi=300)
    plt.savefig(filename_template.with_suffix('.png'), dpi=300)
    plt.close(fig)
