import unittest

from dsko.common.confinements import (
    ConfinementType,
    PowerConfinement,
    QuadraticConfinement,
    WoodsSaxonConfinement,
)


class TestPowerConfinement(unittest.TestCase):
    def test_as_dict(self):
        confinement = PowerConfinement(r0=1.0, s=2.0)
        expected_dict = {'name': 'power', 'r0': 1.0, 's': 2.0}
        self.assertEqual(confinement.as_dict(), expected_dict)

        new_conf = PowerConfinement.from_dict(expected_dict)
        self.assertEqual(confinement, new_conf)


class TestQuadraticConfinement(unittest.TestCase):
    def test_as_dict(self):
        confinement = QuadraticConfinement(r0=2.0)
        expected_dict = {'name': 'quadratic', 'r0': 2.0}
        self.assertEqual(confinement.as_dict(), expected_dict)

    def test_power(self):
        confinement = QuadraticConfinement(r0=2.0)
        expected_power = 2.0
        self.assertEqual(confinement.s, expected_power)

    def test_values(self):
        confinement = QuadraticConfinement(r0=2.0)
        expected_values = [2.0]
        self.assertEqual(confinement.values, expected_values)


class TestWoodsSaxonConfinement(unittest.TestCase):
    def test_as_dict(self):
        confinement = WoodsSaxonConfinement(r0=3.0, a=1.0, W=100)
        expected_dict = {'name': 'ws', 'r0': 3.0, 'a': 1.0, 'W': 100}
        self.assertEqual(confinement.as_dict(), expected_dict)


class TestConfinementType(unittest.TestCase):
    def test_from_string(self):
        confinement_type = ConfinementType.from_string('ws')
        expected_type = WoodsSaxonConfinement
        self.assertEqual(confinement_type, expected_type)

        confinement_type = ConfinementType.from_string('quadratic')
        expected_type = QuadraticConfinement
        self.assertEqual(confinement_type, expected_type)

        confinement_type = ConfinementType.from_string('power')
        expected_type = PowerConfinement
        self.assertEqual(confinement_type, expected_type)

        with self.assertRaises(ValueError):
            ConfinementType.from_string('unknown')


if __name__ == '__main__':
    unittest.main()
