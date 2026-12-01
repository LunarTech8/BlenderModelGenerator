import unittest
from Core.RecipeContract import MAX_POLYGON_TARGET, ChoiceParameter, Parameter, RecipeSpec, validateParameters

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

	def testNamedOptionsAndWholeNumbers(self):
		spec = RecipeSpec('house', 'House', {'form': ChoiceParameter('Form', 'l', {'l': 'L', 'u': 'U'}),
			'floors': Parameter('Floors', 2, 1, 5, whole=True)})
		self.assertEqual(validateParameters(spec, {}), {'form': 'l', 'floors': 2.0})
		self.assertEqual(validateParameters(spec, {'form': 'u', 'floors': 5}), {'form': 'u', 'floors': 5.0})
		for values in ({'form': 'U'}, {'form': 1}, {'floors': 2.5}, {'floors': 6}):
			with self.subTest(values=values), self.assertRaises(ValueError):
				validateParameters(spec, values)
		self.assertEqual(MAX_POLYGON_TARGET, 512)