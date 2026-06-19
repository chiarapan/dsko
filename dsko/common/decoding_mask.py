import logging
from copy import deepcopy
from dataclasses import dataclass
from enum import Enum
from math import ceil

import numpy as np
from ase.spectrum.band_structure import BandStructure as BS
from scipy.spatial import minkowski_distance

from dsko.common.bandstructure import special_points_energies as sp_energies


class Spin(Enum):
    up = 1  # spin up
    none = 0  # no spin
    dn = -1  # spin down

    # Used only to sort the spins in the decoding mask
    def __lt__(self, other):
        return self.value <= other.value


@dataclass
class SpecialPointPairs:
    sp1: str
    id1: int
    sp2: str
    id2: int
    spin1: Spin = Spin.none
    spin2: Spin = Spin.none

    def __post_init__(self):
        assert isinstance(self.sp1, str)
        assert isinstance(self.sp2, str)
        assert isinstance(self.id1, int)
        assert isinstance(self.id2, int)
        assert isinstance(self.spin1, Spin)
        assert isinstance(self.spin2, Spin)

    @property
    def p1(self) -> tuple[str, Spin, int]:
        return (self.sp1, self.spin1, self.id1)

    @property
    def p2(self) -> tuple[str, Spin, int]:
        return (self.sp2, self.spin2, self.id2)

    def __eq__(self, other):
        return (
            self.sp1 == other.sp1
            and self.spin1 == other.spin1
            and self.id1 == other.id1
            and self.sp2 == other.sp2
            and self.spin2 == other.spin2
            and self.id2 == other.id2
        ) or (
            self.sp1 == other.sp2
            and self.spin1 == other.spin2
            and self.id1 == other.id2
            and self.sp2 == other.sp1
            and self.spin2 == other.spin1
            and self.id2 == other.id1
        )


class DecodingMask:
    '''
    Class for the mask to decode the band structure.

    Input parameter must be a dictionary, where
        * keys = special point names
        * values = list of indices of the bands to be decoded
            `0` - fermi level in case of insulator or semi-conductor
            `1` - first conduction band
    '''

    def __init__(self, mask: dict | list | None = None) -> None:
        '''
        Constructor

        Parameters:
        -----------
        mask (dict or list):
            The mask to decode the band structure.
            if `mask` is a dictionary, then
                * keys = special point names
                * spin = spin num (0,1)
                * values = list of indices of the bands to be decoded
                    `0` - fermi level in case of insulator or semi-conductor
                    `1` - first conduction band
            if `mask` is a list, then
                * each element is a pair of [`special point name` +`spin up or spin down`(optional) + `index`]'s
            [G_u_1,G_d_0],G_[0,1,..]
        '''

        # Special points pairs for the band structure decoding
        sps: list[SpecialPointPairs] = []

        if isinstance(mask, dict):
            for key, idx in mask.items():
                assert isinstance(key, str), 'The key must be a string'
                assert isinstance(idx, list), 'The mask must be a dictionary of lists'
                assert all(isinstance(i, int) for i in idx), 'The mask must be a dictionary of lists of integers'

            for sp1, idx1 in mask.items():
                for sp2, idx2 in mask.items():
                    try:
                        sp1, spin1 = sp1.split('_')
                        sp2, spin2 = sp2.split('_')
                        spin1, spin2 = Spin[spin1], Spin[spin2]
                    except ValueError:
                        spin1, spin2 = Spin.none, Spin.none

                    for id1 in idx1:
                        for id2 in idx2:
                            spp = SpecialPointPairs(sp1, id1, sp2, id2, spin1, spin2)
                            if not (id1 == id2 and sp1 == sp2 and spin1 == spin2) and spp not in sps:
                                sps.append(spp)

        elif isinstance(mask, list):
            for p1, p2 in mask:
                assert isinstance(p1, str)
                assert isinstance(p2, str)
                data1 = p1.split('_')
                data2 = p2.split('_')
                assert len(data1) == len(data2)
                if len(data1) == 3:
                    (sp1, spin1, id1), (sp2, spin2, id2) = data1, data2
                    spin1 = {'u': Spin.up, 'd': Spin.dn}[spin1]
                    spin2 = {'u': Spin.up, 'd': Spin.dn}[spin2]
                elif len(data1) == 2:
                    (sp1, id1), (sp2, id2) = data1, data2
                    spin1 = spin2 = Spin.none
                else:
                    raise ValueError('The special point must be in the format `G_0` or `G_u_0`')

                msg = f'The spins must be both None or both not None, Check the line in the mask:\n{p1, p2}'
                assert spin1 == spin2 == Spin.none or (spin1 != Spin.none and spin2 != Spin.none), msg
                id1, id2 = int(id1), int(id2)

                spp = SpecialPointPairs(sp1, id1, sp2, id2, spin1, spin2)
                if not (id1 == id2 and sp1 == sp2 and spin1 == spin2) and spp not in sps:
                    sps.append(spp)
        else:
            logging.warning('WARNING: Default decoding mask will be used for the calculation')

        self.base_sps: list[SpecialPointPairs] = sps

    @property
    def all_special_points(self) -> list:
        all_sp_pts = []
        # for spp in self.sps:
        for spp in self.base_sps:
            all_sp_pts.extend([spp.sp1, spp.sp2])
        return list(sorted(set(all_sp_pts)))

    @property
    def all_points(self) -> list[tuple[str, Spin, int]]:
        '''
        Return all special points with their indices
        '''
        res = []
        for spp in self.base_sps:
            res.append(spp.p1)
            res.append(spp.p2)

        res = list(sorted(set(res)))
        return res

    def _default_mask(self, special_points_names: list[str], homo_id: int) -> list[SpecialPointPairs]:
        sps: list[SpecialPointPairs] = []
        for i, sp1 in enumerate(special_points_names):
            for sp2 in special_points_names[i:]:
                for id1 in range(homo_id + 3):
                    for id2 in range(homo_id + 3):
                        if not (id1 > id2 and sp1 == sp2):
                            sps.append(SpecialPointPairs(sp1, id1, sp2, id2))
        return sps

    def __call__(self, band_structure: BS, N_val_e: int):
        '''
        Decode the whole band structure into a distance matrix.
        '''

        # Convert spin into idx of the BandStructure
        # spin down is by index 1, spin up is by index 0
        def bs_id(x: Spin) -> int:
            return {-1: 1, 1: 0}[x.value]

        sps: list[SpecialPointPairs] = deepcopy(self.base_sps)

        sp_pts_names = [key for key in band_structure.path.special_points.keys() if len(key) == 1]
        is_spin = band_structure.energies.shape[0] > 1  # whether 2 channels there (spin up and down)

        kpts_energies: dict[str, list] = sp_energies(band_structure)

        # index of the highest occupied molecular orbital in band structure
        homo_id = ceil(N_val_e / 2) - 1

        # Decoding mask is not set and thus we take a default.
        # All special points * [all valence bands + 2 conduction bands]
        if not sps:
            sps = self._default_mask(sp_pts_names, homo_id)
        else:
            for spp in sps:
                spp.id1 += homo_id
                spp.id2 += homo_id

        # 1D array of distances between band structure
        feature: list[float] = []
        for spp in sps:
            (sp1, spin1, id1), (sp2, spin2, id2) = spp.p1, spp.p2
            # TODO check that with ASE inputs-outputs
            if spin1 == Spin.none and spin2 == Spin.none:
                # All possible combinations of pairs for particular band structure
                # if spin-polarized - [(0,0), (1,1)], else - just [(0,0)]
                all_pairs = [(0, 0), (1, 1)] if is_spin else [(0, 0)]
            elif spin1 != Spin.none and spin2 != Spin.none:
                all_pairs = [[bs_id(spin1), bs_id(spin2)]]

            for spin1, spin2 in all_pairs:
                e1, e2 = kpts_energies[sp1][spin1, id1], kpts_energies[sp2][spin2, id2]
                feature.append(minkowski_distance(e1, e2))
        return np.array(feature)

    def diff(self, bs1: BS, bs2: BS, N_val_e1: int, N_val_e2: int) -> float:
        '''
        Difference between band structures calculation using decoding mask
        '''

        assert bs1.energies.shape[0] == bs2.energies.shape[0], 'BandStructures have different spin channels'
        assert N_val_e1 > 0, 'Number of valence electrons for the first structure is not >0'
        assert N_val_e2 > 0, 'Number of valence electrons for the second structure is not >0'

        if set(bs1.path.special_points.keys()) != set(bs2.path.special_points.keys()):
            logging.warning('WARNING: The special points are not the same for specified BandStructures')
            return np.inf

        # Comparing bands
        f1 = self.__call__(bs1, N_val_e1)
        f2 = self.__call__(bs2, N_val_e2)
        return np.sqrt(((f1 - f2) ** 2).mean())
