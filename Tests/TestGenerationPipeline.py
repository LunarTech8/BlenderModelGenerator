import json
import unittest
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired
from tempfile import TemporaryDirectory
from unittest.mock import patch
from Core.GenerationPipeline import ASSETS_DIRECTORY, UNITY_VERSION_FILE, createJob, deliverAssets, generate, generateBatch, planVariants, replaceAssets, runBlender

ROCK_FILENAMES = ('rock_001.fbx', 'rock_002.fbx')
EXPORTED_DATA = b'FBX fixture'
PREVIEW_DATA = b'PNG fixture'
UNITY_VERSION = 'm_EditorVersion: 6000.0.0f1\n'


class TestGenerationPipeline(unittest.TestCase):
	def setUp(self):
		workingDirectory = self.enterContext(TemporaryDirectory())
		self.root = Path(workingDirectory)
		self.project = self.root / 'Unity Project'
		(self.project / ASSETS_DIRECTORY).mkdir(parents=True)
		(self.project / UNITY_VERSION_FILE).parent.mkdir()
		(self.project / UNITY_VERSION_FILE).write_text(UNITY_VERSION, encoding='utf-8')
		self.fields = dict(recipe='rock', parameters={'height': 0.5}, variantCount=2, seed=10,
			unityProject=self.project.name, outputFolder='Generated/Test')

	def testDeterministicPlanAndRelativeProject(self):
		job = createJob(self.fields, self.root)
		self.assertEqual(job.unityProject, self.project.resolve())
		self.assertEqual(planVariants(job), [dict(filename=ROCK_FILENAMES[0], seed=10), dict(filename=ROCK_FILENAMES[1], seed=11)])

	def testRejectsInvalidJobs(self):
		for update in (dict(recipe='missing'), dict(parameters=[]), dict(seed=True), dict(variantCount=0),
				dict(polygonTarget=31), dict(polygonTarget=True), dict(overwrite='true'),
				dict(unityProject='missing'), dict(unityProject=''), dict(outputFolder='../outside'), dict(outputFolder=str(self.root))):
			with self.subTest(update=update), self.assertRaises(ValueError):
				createJob(self.fields | update, self.root)

	def testStandaloneFolderDoesNotRequireUnity(self):
		folder = 'Standalone/Exports'
		fields = self.fields.copy()
		del fields['unityProject']
		job = createJob(fields | dict(outputFolder=folder), self.root)
		self.assertIsNone(job.unityProject)
		self.assertEqual(job.outputFolder, self.root.resolve() / folder)
		self.assertFalse(job.outputFolder.exists())
		file = self.root / 'Not a directory'
		file.touch()
		with self.assertRaises(ValueError):
			createJob(fields | dict(outputFolder=str(file)), self.root)

	def testCollisionPreservesExistingAssetAndMeta(self):
		job = createJob(self.fields, self.root)
		destination = self.project / ASSETS_DIRECTORY / job.outputFolder
		destination.mkdir(parents=True)
		asset = destination / ROCK_FILENAMES[0]
		meta = asset.with_suffix('.fbx.meta')
		asset.write_bytes(EXPORTED_DATA)
		meta.write_bytes(EXPORTED_DATA)
		with patch('Core.GenerationPipeline.runBlender') as blender, self.assertRaises(FileExistsError):
			generate(job)
		blender.assert_not_called()
		self.assertEqual(asset.read_bytes(), EXPORTED_DATA)
		self.assertEqual(meta.read_bytes(), EXPORTED_DATA)

	def testExplicitOverwriteReplacesOnlyFbx(self):
		job = createJob(self.fields | dict(overwrite=True, polygonTarget=100), self.root)
		destination = self.project / ASSETS_DIRECTORY / job.outputFolder
		destination.mkdir(parents=True)
		asset = destination / ROCK_FILENAMES[0]
		meta = asset.with_suffix('.fbx.meta')
		asset.write_bytes(b'old')
		meta.write_bytes(b'keep GUID')
		def exportAll(executable: Path, script: Path, arguments: list[Path]):
			planPath, = arguments
			plan = json.loads(planPath.read_text(encoding='utf-8'))
			self.assertEqual(plan['polygonTarget'], 100)
			self.assertNotIn('renderPreviews', plan)
			for variant in plan['variants']:
				(planPath.parent / variant['filename']).write_bytes(EXPORTED_DATA)
		with patch('Core.GenerationPipeline.runBlender', side_effect=exportAll):
				self.assertEqual(generate(job), [destination.resolve() / name for name in ROCK_FILENAMES])
		self.assertEqual(asset.read_bytes(), EXPORTED_DATA)
		self.assertEqual(meta.read_bytes(), b'keep GUID')

	def testMissingPreviewDoesNotBlockAssetDelivery(self):
		job = createJob(self.fields, self.root)
		messages: list[str] = []
		def exportWithOnePreview(executable: Path, script: Path, arguments: list[Path]) -> str:
			planPath, = arguments
			plan = json.loads(planPath.read_text(encoding='utf-8'))
			self.assertTrue(plan['renderPreviews'])
			for filename in ROCK_FILENAMES:
				(planPath.parent / filename).write_bytes(EXPORTED_DATA)
			(planPath.parent / ROCK_FILENAMES[1]).with_suffix('.png').write_bytes(PREVIEW_DATA)
			return ''
		with patch('Core.GenerationPipeline.runBlender', side_effect=exportWithOnePreview):
			result = generateBatch(job, onLog=messages.append, renderPreviews=True)
		self.assertEqual([asset.name for asset in result.assets], list(ROCK_FILENAMES))
		self.assertEqual([asset.read_bytes() for asset in result.assets], [EXPORTED_DATA, EXPORTED_DATA])
		self.assertEqual(result.previews, [None, PREVIEW_DATA])
		self.assertFalse(any(asset.with_suffix('.png').exists() for asset in result.assets))
		self.assertTrue(any(message.startswith('WARNING: Preview unavailable') for message in messages))

	def testOverwriteRollbackRestoresCompletedReplacements(self):
		destination = self.root / 'Overwrite'
		destination.mkdir()
		sources = [self.root / name for name in ROCK_FILENAMES]
		targets = [destination / name for name in ROCK_FILENAMES]
		for source, target in zip(sources, targets, strict=True):
			source.write_bytes(EXPORTED_DATA)
			target.write_bytes(b'old')
		replace = Path.replace
		def failSecondReplacement(source: Path, target: Path):
			if target == targets[-1]:
				raise PermissionError(target)
			return replace(source, target)
		with patch.object(type(destination), 'replace', failSecondReplacement), self.assertRaises(PermissionError):
			replaceAssets(sources, targets, destination)
		self.assertEqual([target.read_bytes() for target in targets], [b'old', b'old'])

	def testBlenderFailuresIncludeExecutableAndDiagnostics(self):
		executable = self.root / 'Blender.exe'
		executable.touch()
		for outcome, expected in ((CompletedProcess([], 17, stdout='Blender crashed'), 'exited with code 17'),
				(TimeoutExpired([], 1, output=b'Blender still working'), 'timed out')):
			with self.subTest(outcome=outcome), patch('Core.GenerationPipeline.subprocess.run') as run:
				if isinstance(outcome, TimeoutExpired):
					run.side_effect = outcome
				else:
					run.return_value = outcome
				with self.assertRaises(RuntimeError) as failure:
					runBlender(executable, executable, [])
				self.assertIn(str(executable.resolve()), str(failure.exception))
				self.assertIn(expected, str(failure.exception))
				self.assertIn('Blender still working' if isinstance(outcome, TimeoutExpired) else 'Blender crashed', str(failure.exception))

	def testIncompleteCopyIsRemoved(self):
		source = self.root / 'Source.fbx'
		target = self.root / 'Target.fbx'
		source.write_bytes(EXPORTED_DATA)
		with patch('Core.GenerationPipeline.shutil.copyfileobj'), self.assertRaisesRegex(OSError, 'Exported file size does not match'):
			deliverAssets([source], [target])
		self.assertFalse(target.exists())

	def testIncompleteExportDeliversNothing(self):
		job = createJob(self.fields, self.root)
		def exportOne(executable: Path, script: Path, arguments: list[Path]):
			planPath, = arguments
			plan = json.loads(planPath.read_text(encoding='utf-8'))
			(planPath.parent / plan['variants'][0]['filename']).write_bytes(EXPORTED_DATA)
		with patch('Core.GenerationPipeline.runBlender', side_effect=exportOne), self.assertRaises(RuntimeError):
			generate(job)
		self.assertFalse((self.project / ASSETS_DIRECTORY / job.outputFolder).exists())