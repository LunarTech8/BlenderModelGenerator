import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from tkinter import END, TclError, Tk, ttk
from unittest.mock import patch
from Core.GenerationPipeline import DEFAULT_BLENDER_EXECUTABLE
from Core.RecipeCatalog import RECIPES
from Desktop.GeneratorWindow import GeneratorWindow, LogLevel, TOOL_DIRECTORY

DESKTOP_EXPORT_TIMEOUT_SECONDS = 30


class TestDesktop(unittest.TestCase):
	def setUp(self):
		try:
			root = Tk()
		except TclError as error:
			self.skipTest(str(error))
		self.addCleanup(root.destroy)
		self.root = root
		self.root.withdraw()
		self.executor = self.enterContext(ThreadPoolExecutor())
		self.settingsPath = Path(self.enterContext(TemporaryDirectory())) / 'Settings.json'
		self.window = GeneratorWindow(self.root, self.executor, self.settingsPath)
		self.root.update_idletasks()

	def testSettingsFollowTheSelectedRecipe(self):
		self.root.deiconify()
		for recipeId, recipe in RECIPES.items():
			with self.subTest(recipe=recipeId):
				self.window.recipe.set(recipe.spec.label)
				self.window.showParameters()
				self.assertEqual(self.window.readParameters(recipeId), {name: parameter.default for name, parameter in recipe.spec.parameters.items()})
				self.assertEntriesAlign()
				self.window.unitySwitch.invoke()
				self.assertEntriesAlign()
				self.window.unitySwitch.invoke()

	def assertEntriesAlign(self):
		self.root.update()
		entries = [widget for widget in self.window.form.grid_slaves() if isinstance(widget, ttk.Entry)]
		self.assertGreater(len(entries), len(self.window.parameterFields))
		self.assertGreater(min(entry.winfo_width() for entry in entries), 1)
		self.assertEqual(len({(entry.winfo_x(), entry.winfo_width()) for entry in entries}), 1)

	def testUnitySwitchSelectsStandaloneTarget(self):
		target = Path(self.enterContext(TemporaryDirectory())).resolve()
		self.window.project.set('Not a Unity project')
		self.assertTrue(all(widget.winfo_manager() for widget in self.window.unityFields))
		self.assertFalse(any(widget.winfo_manager() for widget in self.window.targetFields))
		self.window.unitySwitch.invoke()
		self.assertFalse(any(widget.winfo_manager() for widget in self.window.unityFields))
		self.assertTrue(all(widget.winfo_manager() for widget in self.window.targetFields))
		self.window.targetFolder.set(str(target))
		with patch.object(self.executor, 'submit') as submit:
			self.window.start()
			submit.assert_called_once()
			job = submit.call_args.args[1]
			self.assertIsNone(job.unityProject)
			self.assertEqual(job.outputFolder, target)
		self.window.unitySwitch.invoke()
		self.assertTrue(all(widget.winfo_manager() for widget in self.window.unityFields))
		self.assertFalse(any(widget.winfo_manager() for widget in self.window.targetFields))
		self.assertEqual(self.window.project.get(), 'Not a Unity project')
		self.assertEqual(self.window.targetFolder.get(), str(target))

	def testLogShowsFullOutputPathsAndErrors(self):
		asset = TOOL_DIRECTORY / 'Sample Target' / 'rock_001.fbx'
		completed: Future[list[Path]] = Future()
		completed.set_result([asset])
		self.window.pending = completed
		self.window.logMessages.put('12:00 | WARNING: Example Blender diagnostic')
		self.window.poll()
		self.assertIn(str(asset), self.window.logView.get('1.0', END))
		failed: Future[list[Path]] = Future()
		failed.set_exception(RuntimeError('Blender diagnostic line one\nBlender diagnostic line two'))
		self.window.pending = failed
		self.window.poll()
		self.assertIn('Blender diagnostic line one\nBlender diagnostic line two', self.window.logView.get('1.0', END))
		self.assertIn(str(asset), self.window.logView.get('1.0', END))
		for level in (LogLevel.WARNING, LogLevel.ERROR, LogLevel.SUCCESS):
			self.assertTrue(self.window.logView.tag_ranges(level))

	def testSettingsRestorePathsOptionsAndEachRecipesValues(self):
		self.window.blender.set('Alternate Blender.exe')
		self.window.project.set('A Unity project')
		self.window.outputFolder.set('Models/Sample')
		self.window.targetFolder.set('A standalone folder')
		self.window.variantCount.set('7')
		self.window.polygonTarget.set(180)
		self.window.overwrite.set(True)
		self.window.unitySwitch.invoke()
		with patch('Desktop.GeneratorWindow.randbelow', return_value=12345):
			self.window.randomizeSeed()
		self.window.parameterFields['height'].set('1.4')
		self.window.recipe.set(RECIPES['tree'].spec.label)
		self.window.showParameters()
		self.window.parameterFields['height'].set('6.0')
		self.assertTrue(self.window.trySaveSettings())
		restored = GeneratorWindow(self.root, self.executor, self.settingsPath)
		self.assertEqual(restored.recipe.get(), RECIPES['tree'].spec.label)
		self.assertEqual(restored.parameterFields['height'].get(), '6.0')
		restored.recipe.set(RECIPES['rock'].spec.label)
		restored.showParameters()
		self.assertEqual(restored.parameterFields['height'].get(), '1.4')
		self.assertEqual(restored.seed.get(), '12345')
		self.assertEqual(restored.variantCount.get(), '7')
		self.assertEqual(restored.polygonTarget.get(), 180)
		self.assertTrue(restored.overwrite.get())
		self.assertFalse(restored.useUnity.get())
		self.assertEqual(restored.blender.get(), 'Alternate Blender.exe')
		self.assertEqual(restored.project.get(), 'A Unity project')
		self.assertEqual(restored.outputFolder.get(), 'Models/Sample')
		self.assertEqual(restored.targetFolder.get(), 'A standalone folder')

	@unittest.skipUnless(DEFAULT_BLENDER_EXECUTABLE.is_file(), 'Blender is not installed at the default path.')
	def testStandaloneExportLogsWhereBlenderDeliveredFiles(self):
		target = Path(self.enterContext(TemporaryDirectory())).resolve() / 'Selected Target'
		self.window.unitySwitch.invoke()
		self.window.targetFolder.set(str(target))
		self.window.variantCount.set('1')
		self.window.start()
		assert self.window.pending is not None
		assets = self.window.pending.result(timeout=DESKTOP_EXPORT_TIMEOUT_SECONDS)
		self.window.poll()
		asset, = assets
		self.assertEqual(asset.parent, target)
		self.assertGreater(asset.stat().st_size, 0)
		log = self.window.logView.get('1.0', END)
		self.assertIn(f'Export destination: {target}', log)
		self.assertIn('Blender output:', log)
		self.assertIn(f'Created: {asset}', log)