import json
import os
import shutil
import subprocess
import sys
import unittest
from collections.abc import Mapping
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from typing import TypedDict
from unittest.mock import patch
from Blender.BlenderMesh import MeshPart
from Core.GenerationPipeline import ASSETS_DIRECTORY, DEFAULT_BLENDER_EXECUTABLE, UNITY_VERSION_FILE, runBlender
from Core.RecipeCatalog import RECIPES
from Core.RecipeContract import MAX_POLYGON_TARGET, MIN_POLYGON_TARGET, recipeValue, validateParameters
from ModelRecipes import House, Rock, Tree
from Unity.MaterialIntegration import installMaterialIntegration

CLI = Path(__file__).resolve().parents[1] / 'Cli' / 'GenerateModels.py'
PROBE = Path(__file__).with_name('BlenderProbe.py').resolve()
UNITY_PROBE = Path(__file__).with_name('UnityImportProbe.cs').resolve()
BLENDER_VARIABLE = 'BLENDER_EXECUTABLE'
BLENDER = Path(os.environ.get(BLENDER_VARIABLE, str(DEFAULT_BLENDER_EXECUTABLE)))
UNITY_VARIABLE = 'UNITY_EXECUTABLE'
UNITY_PATH = os.environ.get(UNITY_VARIABLE)
UNITY_PLAN_VARIABLE = 'BLENDER_MODEL_PROBE_PLAN'
UNITY_VERSION = 'm_EditorVersion: 6000.0.0f1\n'
CLI_TIMEOUT_SECONDS = 120
UNITY_TIMEOUT_SECONDS = 240
HEIGHTS = {'rock': 0.75, 'tree': 5.25}
VERTEX_TOLERANCE = 0.0002
EXPORT_PARAMETERS: dict[str, dict[str, recipeValue]] = {
	'rock': {'height': HEIGHTS['rock']},
	'tree': {'height': HEIGHTS['tree'], 'species': 'apple'},
	'house': {'height': 7.0, 'variant': 'artisan', 'floors': 3, 'form': 'u'},
	'shrub': {'height': 1.2},
	'flag': {'height': 2.8},
}
DETAILED_MATERIALS = {'rock': {'Stone'}, 'tree': {'AppleFruit'}, 'house': {'TimberFraming', 'SlateRoof'},
	'shrub': {'ShrubLeaves'}, 'flag': {'BannerIvory'}}


class ProbeSample(TypedDict):
	recipe: str
	parameters: dict[str, recipeValue]
	seed: int
	asset: str
	polygonTarget: int


class TestRecipeGeometry(unittest.TestCase):
	def buildParts(self, module: ModuleType, values: Mapping[str, object], target: int) -> list[MeshPart]:
		with patch.object(module, 'createMesh', side_effect=lambda name, parts: parts):
			return module.build(validateParameters(module.getSpec(), values), 23, target)

	def testRockHasOneSummitAtBothBudgets(self):
		for target in (MIN_POLYGON_TARGET, MAX_POLYGON_TARGET):
			with self.subTest(target=target):
				part, = self.buildParts(Rock, {}, target)
				summit = len(part.vertices) - 1
				self.assertEqual(part.vertices[summit][2], Rock.DEFAULT_HEIGHT)
				self.assertLess(max(vertex[2] for vertex in part.vertices[:summit]), Rock.DEFAULT_HEIGHT * 0.96)
				self.assertEqual([len(face) for face in part.faces if summit in face], [3] * len(part.faces[0]))

	def testHouseUpperStoreysProjectAndRoofOverhangs(self):
		floors = 5
		for form in House.HouseForm:
			with self.subTest(form=form):
				walls, roof, fascia, *details = self.buildParts(House, {House.FORM: form, House.FLOORS: floors}, MAX_POLYGON_TARGET)
				frontLevels: dict[float, set[float]] = {}
				for coordX, coordY, height in walls.vertices:
					if coordX > 0 and coordY < 0:
						frontLevels.setdefault(height, set()).add(coordY)
				self.assertGreaterEqual(sum(len(depths) > 1 for depths in frontLevels.values()), floors - 1)
				self.assertLess(min(vertex[1] for vertex in roof.vertices), min(vertex[1] for vertex in walls.vertices))
				self.assertTrue(any(len({fascia.vertices[index][2] for index in face}) == 2 for face in fascia.faces))
				self.assertTrue(any(len(part.vertices) == 6 and part.material == fascia.material for part in details))

	def testBirchHasMoreBranchesAndLessWidthThanOak(self):
		birch = self.buildParts(Tree, {Tree.SPECIES: Tree.TreeSpecies.BIRCH}, MAX_POLYGON_TARGET)
		oak = self.buildParts(Tree, {Tree.SPECIES: Tree.TreeSpecies.OAK}, MAX_POLYGON_TARGET)
		birchBranches = sum(part.material == Tree.BIRCH_BARK_MATERIAL for part in birch) - 1
		oakBranches = sum(part.material == Tree.BARK_MATERIAL for part in oak) - 1
		self.assertGreater(birchBranches, oakBranches)
		self.assertGreater(birchBranches, len(birch) - birchBranches - 1)
		birchWidth = max(vertex[0] for part in birch for vertex in part.vertices) - min(vertex[0] for part in birch for vertex in part.vertices)
		oakWidth = max(vertex[0] for part in oak for vertex in part.vertices) - min(vertex[0] for part in oak for vertex in part.vertices)
		self.assertLess(birchWidth, oakWidth * 0.6)


@unittest.skipUnless(BLENDER.is_file(), f'Blender was not found. Set {BLENDER_VARIABLE} to the Blender executable.')
class TestToolchain(unittest.TestCase):
	def setUp(self):
		workingDirectory = self.enterContext(TemporaryDirectory())
		self.root = Path(workingDirectory).resolve()
		self.project = self.root / 'Sample Unity Project'
		(self.project / ASSETS_DIRECTORY).mkdir(parents=True)
		(self.project / UNITY_VERSION_FILE).parent.mkdir()
		(self.project / UNITY_VERSION_FILE).write_text(UNITY_VERSION, encoding='utf-8')
		self.jobs = self.root / 'Input Jobs'
		self.jobs.mkdir()

	def runCli(self, fields: Mapping[str, object], *options: str) -> subprocess.CompletedProcess[str]:
		job = self.jobs / 'Sample.json'
		job.write_text(json.dumps(fields), encoding='utf-8')
		return subprocess.run([sys.executable, str(CLI), str(job), '--blender', str(BLENDER.resolve()), *options],
			cwd=self.project, capture_output=True, text=True, timeout=CLI_TIMEOUT_SECONDS, check=False)

	def testEachRecipeRoundTripsThroughFbx(self):
		samples: list[ProbeSample] = []
		for recipe, parameters in EXPORT_PARAMETERS.items():
			for folder, seeds in (('First', (23, 24)), ('Repeat', (23,))):
				with self.subTest(recipe=recipe, folder=folder):
					fields = dict(recipe=recipe, parameters=parameters, variantCount=len(seeds), seed=seeds[0], polygonTarget=MAX_POLYGON_TARGET,
						unityProject=f'../{self.project.name}', outputFolder=f'Generated/{recipe}/{folder}')
					process = self.runCli(fields)
					self.assertEqual(process.returncode, 0, process.stderr)
					result = json.loads(process.stdout)
					self.assertEqual(result['unityProject'], str(self.project))
					expected = [f'Assets/Generated/{recipe}/{folder}/{recipe}_{index + 1:03d}.fbx' for index in range(len(seeds))]
					self.assertEqual(result['assets'], expected)
					for relative, seed in zip(result['assets'], seeds, strict=True):
						asset = self.project / relative
						self.assertGreater(asset.stat().st_size, 0)
						samples.append(ProbeSample(recipe=recipe, parameters=parameters, seed=seed, asset=str(asset), polygonTarget=MAX_POLYGON_TARGET))
		planPath = self.root / 'Probe.json'
		resultPath = self.root / 'Measurements.json'
		planPath.write_text(json.dumps(samples), encoding='utf-8')
		runBlender(BLENDER, PROBE, [planPath, resultPath])
		measurements = json.loads(resultPath.read_text(encoding='utf-8'))
		self.assertEqual(len(measurements), len(samples))
		for sample, result in zip(samples, measurements, strict=True):
			with self.subTest(asset=sample['asset']):
				model = result['imported']
				built = result['built']
				self.assertFalse(result['repaired'])
				self.assertEqual(model['triangles'], built['triangles'])
				self.assertEqual(model['materials'], built['materials'])
				self.assertEqual(model['origin'], built['origin'])
				self.assertEqual(len(model['vertices']), len(built['vertices']))
				for vertex in built['vertices']:
					self.assertTrue(any(dist(vertex, imported) <= VERTEX_TOLERANCE for imported in model['vertices']), vertex)
				self.assertEqual(model['origin'], [0, 0, 0])
				self.assertGreater(model['triangles'], 0)
				self.assertLessEqual(model['triangles'], sample['polygonTarget'])
				self.assertLessEqual(DETAILED_MATERIALS[sample['recipe']], set(model['materials']))
				self.assertEqual(min(vertex[2] for vertex in model['vertices']), 0)
				self.assertAlmostEqual(max(vertex[2] for vertex in model['vertices']), float(sample['parameters']['height']))
		for index in range(0, len(measurements), 3):
			first, variant, repeat = (result['imported'] for result in measurements[index:index + 3])
			self.assertEqual(first, repeat)
			self.assertNotEqual(first['vertices'], variant['vertices'])

	def testPolygonTargetChangesExportedTriangleCounts(self):
		samples: list[ProbeSample] = []
		for recipe in RECIPES:
			for target in (MIN_POLYGON_TARGET, MAX_POLYGON_TARGET):
				process = self.runCli(dict(recipe=recipe, variantCount=1, seed=23, polygonTarget=target, outputFolder=f'Budget{target}/{recipe}'))
				self.assertEqual(process.returncode, 0, process.stderr)
				asset, = json.loads(process.stdout)['assets']
				samples.append(ProbeSample(recipe=recipe, parameters={}, seed=23, asset=asset, polygonTarget=target))
		planPath = self.root / 'PolygonProbe.json'
		resultsPath = self.root / 'PolygonResults.json'
		planPath.write_text(json.dumps(samples), encoding='utf-8')
		runBlender(BLENDER, PROBE, [planPath, resultsPath])
		counts: dict[str, list[int]] = {recipe: [] for recipe in RECIPES}
		for sample, result in zip(samples, json.loads(resultsPath.read_text(encoding='utf-8')), strict=True):
			with self.subTest(sample=sample):
				self.assertFalse(result['repaired'])
				triangles = result['imported']['triangles']
				self.assertLessEqual(triangles, sample['polygonTarget'])
				counts[sample['recipe']].append(triangles)
		for recipe, (low, high) in counts.items():
			with self.subTest(recipe=recipe):
				self.assertGreater(high, low * 2)

	def testCliRejectsInvalidJobWithoutDeliveringAssets(self):
		process = self.runCli(dict(recipe='tree', parameters={'height': -1}, variantCount=1, seed=23, outputFolder='Rejected'),
			'--unity-project', str(self.project))
		self.assertNotEqual(process.returncode, 0)
		self.assertFalse(process.stdout.strip())
		self.assertTrue(process.stderr.strip())
		self.assertEqual(list((self.project / ASSETS_DIRECTORY).iterdir()), [])

	def testCliExportsDirectlyToStandaloneFolder(self):
		target = self.jobs / 'Standalone Export'
		asset = target / 'rock_001.fbx'
		process = self.runCli(dict(recipe='rock', variantCount=1, seed=23, outputFolder=target.name))
		self.assertEqual(process.returncode, 0, process.stderr)
		self.assertEqual(json.loads(process.stdout), {'recipe': 'rock', 'assets': [asset.as_posix()]})
		self.assertGreater(asset.stat().st_size, 0)
		self.assertEqual(list(target.iterdir()), [asset])
		self.assertEqual(list((self.project / ASSETS_DIRECTORY).iterdir()), [])

	def testUnityImportsGroundedModelsAtMeterScale(self):
		if not UNITY_PATH:
			self.skipTest(f'Set {UNITY_VARIABLE} to a licensed Unity editor executable to verify real Unity imports.')
		unity = Path(UNITY_PATH).resolve(strict=True)
		(self.project / UNITY_VERSION_FILE).write_text(f'm_EditorVersion: {unity.parent.parent.name}\n', encoding='utf-8')
		packages = self.project / 'Packages'
		packages.mkdir()
		(packages / 'manifest.json').write_text(json.dumps({'dependencies': {}}), encoding='utf-8')
		editor = self.project / ASSETS_DIRECTORY / 'Editor'
		editor.mkdir()
		shutil.copyfile(UNITY_PROBE, editor / UNITY_PROBE.name)
		with installMaterialIntegration(self.project, []):
			pass
		fixture = self.runCli(dict(recipe='rock', variantCount=1, seed=23, outputFolder='Fixture'))
		self.assertEqual(fixture.returncode, 0, fixture.stderr)
		fixturePath, = json.loads(fixture.stdout)['assets']
		shutil.copyfile(fixturePath, self.project / ASSETS_DIRECTORY / 'PaletteSource.fbx')
		plan = self.root / 'UnityProbe.txt'
		self.runUnityProbe(unity, plan, 'CreateExistingMaterial')
		checks: list[str] = []
		for recipe, height in HEIGHTS.items():
			process = self.runCli(dict(recipe=recipe, parameters={'height': height}, variantCount=2, seed=23, outputFolder='Generated'),
				'--unity-project', str(self.project))
			self.assertEqual(process.returncode, 0, process.stderr)
			checks.extend(f'{asset}|{height}' for asset in json.loads(process.stdout)['assets'])
		plan.write_text('\n'.join(checks), encoding='utf-8')
		logText = self.runUnityProbe(unity, plan, 'Verify')
		self.assertIn('Verified generated Unity meshes.', logText)

	def runUnityProbe(self, unity: Path, plan: Path, method: str) -> str:
		log = self.root / 'Unity.log'
		result = subprocess.run([str(unity), '-batchmode', '-nographics', '-quit', '-projectPath', str(self.project), '-executeMethod',
			f'UnityImportProbe.{method}', '-logFile', str(log)], env=os.environ | {UNITY_PLAN_VARIABLE: str(plan)},
			capture_output=True, text=True, timeout=UNITY_TIMEOUT_SECONDS, check=False)
		logText = log.read_text(encoding='utf-8', errors='replace') if log.exists() else result.stderr
		self.assertEqual(result.returncode, 0, logText[-10000:])
		return logText