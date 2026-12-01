import unittest
from Core.RecipeContract import Parameter, RecipeSpec, validateParameters

HEIGHT = 'height'
SAMPLE = RecipeSpec('sample', 'Sample', {HEIGHT: Parameter('Height', 2, 1, 3)})


class TestRecipeContract(unittest.TestCase):
	def testDefaultsAndNumericOverrides(self):
		self.assertEqual(validateParameters(SAMPLE, {}), {HEIGHT: 2.0})
		self.assertEqual(validateParameters(SAMPLE, {HEIGHT: 3}), {HEIGHT: 3.0})

	def testInvalidParameters(self):
		for values in ({'width': 2}, {HEIGHT: True}, {HEIGHT: '2'}, {HEIGHT: float('inf')}, {HEIGHT: float('nan')}, {HEIGHT: 4}):
			with self.subTest(values=values), self.assertRaises(ValueError):
				validateParameters(SAMPLE, values)