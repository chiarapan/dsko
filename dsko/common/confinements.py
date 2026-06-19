from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

import numpy as np


class Confinement(ABC):
    @abstractmethod
    def as_dict(self):
        pass

    @abstractmethod
    def values(self) -> list[float]:
        pass

    @classmethod
    def from_dict(cls, d: dict):
        d.pop('name', None)
        return cls(**d)

    @staticmethod
    def diff(c1: 'Confinement', c2: 'Confinement', k: float = 1.0) -> list[str]:
        assert k >= 0, 'k must be non negative'
        p1, p2 = c1.as_dict(), c2.as_dict()
        assert p1.keys() == p2.keys()
        assert p1.pop('name', None) == p2.pop('name', None)
        return np.sum([k * np.power(p1[key] - p2[key], 2) for key in p1.keys()])

    def __eq__(self, value: 'Confinement') -> bool:
        return np.abs(Confinement.diff(self, value)) < 1e-6


class PowerConfinement(Confinement):
    name = 'PowerConfinement'
    params_names = ['r0', 's']

    def __init__(self, r0: float, s: float):
        assert r0 > 0
        assert s > 0
        self.r0 = r0
        self.s = s  # power

    @property
    def values(self) -> list[float]:
        return [self.r0, self.s]

    def as_dict(self):
        return {'name': 'power', 'r0': self.r0, 's': self.s}


class QuadraticConfinement(Confinement):
    name = 'QuadraticConfinement'
    params_names = ['r0']

    def __init__(self, r0: float):
        assert r0 > 0
        self.r0 = r0

    @property
    def values(self) -> list[float]:
        return [self.r0]

    @property
    def s(self):
        return 2

    def as_dict(self):
        return {'name': 'quadratic', 'r0': self.r0}


@dataclass
class WoodsSaxonConfinement(Confinement):
    name = 'WoodsSaxonConfinement'
    params_names = ['r0', 'a', 'W']

    def __init__(self, r0, a, W: float = 100):
        assert r0 > 0
        assert a > 0
        assert W > 0
        self.r0 = r0
        self.a = a
        self.W = W

    @property
    def values(self) -> list[float]:
        return [self.r0, self.a, self.W]

    def as_dict(self):
        return {'name': 'ws', 'r0': self.r0, 'a': self.a, 'W': self.W}


class ConfinementType(Enum):
    WS = 'ws'
    QUADRATIC = 'quadratic'
    POWER = 'power'

    @staticmethod
    def from_string(s: str):
        if s == 'ws':
            return WoodsSaxonConfinement
        elif s == 'quadratic':
            return QuadraticConfinement
        elif s == 'power':
            return PowerConfinement
        else:
            raise ValueError(f'Unknown confinement type: {s}')


ALL_CONFINEMENTS_NAMES = [PowerConfinement.name, QuadraticConfinement.name, WoodsSaxonConfinement.name]
