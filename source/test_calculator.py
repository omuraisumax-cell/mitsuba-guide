import unittest
from calculator import medical_deduction, inheritance_basic_deduction

class TestCalculator(unittest.TestCase):
    def test_medical_standard(self):
        self.assertEqual(medical_deduction(3_000_000,[(300_000,80_000)]).yen,120_000)
    def test_medical_low_income(self):
        self.assertEqual(medical_deduction(1_500_000,[(200_000,0)]).yen,125_000)
    def test_medical_compensation_matched(self):
        self.assertEqual(medical_deduction(2_000_000,[(200_000,250_000),(250_000,0)]).yen,150_000)
    def test_medical_max_min(self):
        self.assertEqual(medical_deduction(3_000_000,[(3_500_000,0)]).yen,2_000_000)
        self.assertEqual(medical_deduction(3_000_000,[(80_000,0)]).yen,0)
    def test_medical_bad_inputs(self):
        for amount in (True,-1,3.3,1_500_001):
            with self.assertRaises(ValueError): medical_deduction(amount,[(1,0)])
    def test_inheritance_official_example(self):
        self.assertEqual(inheritance_basic_deduction(2026,2).yen,42_000_000)
    def test_inheritance_year(self):
        for year in (2014,2027):
            with self.assertRaises(ValueError): inheritance_basic_deduction(year,2)
    def test_inheritance_invalid_heirs(self):
        with self.assertRaises(ValueError): inheritance_basic_deduction(2026,True)
