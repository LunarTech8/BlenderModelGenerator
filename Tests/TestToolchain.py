import json
import os
import shutil
import subprocess
import sys
import unittest
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict
from Core.GenerationPipeline import ASSETS_DIRECTORY, DEFAULT_BLENDER_EXECUTABLE, UNITY_VERSION_FILE, runBlender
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
LOW_POLY_TRIANGLE_BUDGET = 100
HEIGHTS = {'rock': 0.75, 'tree': 5.25}


class ProbeSample(TypedDict):
	recipe: str
	parameters: dict[str, float]
	seed: int
	asset: str
	polygonTarget: int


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

	def testBothRecipesRoundTripThroughFbx(self):
		samples: list[ProbeSample] = []
		for recipe, height in HEIGHTS.items():
			for folder, seeds in (('First', (23, 24)), ('Repeat', (23,))):
				with self.subTest(recipe=recipe, folder=folder):
					parameters = {'height': height}
					fields = dict(recipe=recipe, parameters=parameters, variantCount=len(seeds), seed=seeds[0], polygonTarget=64,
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
						samples.append(ProbeSample(recipe=recipe, parameters=parameters, seed=seed, asset=str(asset), polygonTarget=64))
		planPath = self.root / 'Probe.json'
		resultPath = self.root / 'Measurements.json'
		planPath.write_text(json.dumps(samples), encoding='utf-8')
		runBlender(BLENDER, PROBE, [planPath, resultPath])
		measurements = json.loads(resultPath.read_text(encoding='utf-8'))
		self.assertEqual(len(measurements), len(samples))
		for sample, result in zip(samples, measurements, strict=True):
			with self.subTest(asset=sample['asset']):
				model = result['imported']
				self.assertFalse(result['repaired'])
				self.assertEqual(model, result['built'])
				self.assertEqual(model['origin'], [0, 0, 0])
				self.assertGreater(model['triangles'], 0)
				self.assertLessEqual(model['triangles'], LOW_POLY_TRIANGLE_BUDGET)
				self.assertTrue(model['materials'])
				self.assertEqual(min(vertex[2] for vertex in model['vertices']), 0)
				self.assertAlmostEqual(max(vertex[2] for vertex in model['vertices']), HEIGHTS[sample['recipe']])
		rockFirst, rockVariant, rockRepeat, treeFirst, treeVariant, treeRepeat = (result['imported'] for result in measurements)
		for first, variant, repeat in ((rockFirst, rockVariant, rockRepeat), (treeFirst, treeVariant, treeRepeat)):
			self.assertEqual(first, repeat)
			self.assertNotEqual(first['vertices'], variant['vertices'])

	def testPolygonTargetChangesExportedTriangleCounts(self):
		samples: list[ProbeSample] = []
		for recipe in HEIGHTS:
			for target in (32, 256):
				process = self.runCli(dict(recipe=recipe, variantCount=1, seed=23, polygonTarget=target, outputFolder=f'Budget{target}'))
				self.assertEqual(process.returncode, 0, process.stderr)
				asset, = json.loads(process.stdout)['assets']
				samples.append(ProbeSample(recipe=recipe, parameters={}, seed=23, asset=asset, polygonTarget=target))
		planPath = self.root / 'PolygonProbe.json'
		resultsPath = self.root / 'PolygonResults.json'
		planPath.write_text(json.dumps(samples), encoding='utf-8')
		runBlender(BLENDER, PROBE, [planPath, resultsPath])
		for sample, result in zip(samples, json.loads(resultsPath.read_text(encoding='utf-8')), strict=True):
			with self.subTest(sample=sample):
				self.assertLessEqual(abs(result['imported']['triangles'] - sample['polygonTarget']), 5)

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