import tkinter as tk
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from enum import Enum, StrEnum, auto
from itertools import count
from pathlib import Path
from queue import SimpleQueue
from re import compile as compilePattern
from secrets import randbelow
from subprocess import SubprocessError
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from traceback import format_exception
from Blender.BlenderWorker import PREVIEW_SIZE
from Core.GenerationPipeline import (DEFAULT_BLENDER_EXECUTABLE, DEFAULT_OUTPUT_FOLDER, DEFAULT_SEED, DEFAULT_VARIANT_COUNT,
	OUTPUT_FOLDER_FIELD, OVERWRITE_FIELD, PARAMETERS_FIELD, POLYGON_TARGET_FIELD, RECIPE_FIELD, SEED_FIELD, UNITY_PROJECT_FIELD,
	VARIANT_COUNT_FIELD, GenerationResult, createJob, generateBatch)
from Core.RecipeCatalog import RECIPES
from Core.RecipeContract import DEFAULT_POLYGON_TARGET, MAX_POLYGON_TARGET, MIN_POLYGON_TARGET, ChoiceParameter, Parameter, recipeValue
from Desktop.Settings import BLENDER_SETTING, DEFAULT_SETTINGS_PATH, PREVIEW_SETTING, RECIPE_SETTINGS, TARGET_SETTING, UNITY_SETTING, loadSettings, saveSettings

TOOL_DIRECTORY = Path(__file__).resolve().parent.parent
WINDOW_CLOSE_PROTOCOL = 'WM_DELETE_WINDOW'
COMBOBOX_SELECTED_EVENT = '<<ComboboxSelected>>'
COMBOBOX_READONLY_STATE = 'readonly'
INDETERMINATE_PROGRESS_MODE = 'indeterminate'
BUTTON_ENABLED_STATE = f'!{tk.DISABLED}'
GRID_LABEL_COLUMN = 0
GRID_INPUT_COLUMN = 1
GRID_BROWSE_COLUMN = 2
GRID_COLUMN_COUNT = GRID_BROWSE_COLUMN + 1
DEFAULT_ENTRY_VALUE = ''
PARAMETER_DISPLAY_FORMAT = 'g'
LOG_LINE_ENDING = '\n'
BLENDER_SEVERITY = compilePattern(r'^(?:.*\|\s*)?(error|fatal|warning|warn)\b')
BLENDER_WARNING_ABBREVIATION = 'warn'

# Configurables:
DEFAULT_UNITY_INTEGRATION = True
DEFAULT_SHOW_PREVIEWS = True
GRID_EXPAND_WEIGHT = 1
FORM_PADDING = 12
FIELD_PADDING = 4
ENTRY_WIDTH = 52
POLL_INTERVAL_MS = 100
LOG_HEIGHT = 10
GENERATE_PADDING = 8
RANDOM_SEED_RANGE = 4_294_967_296
LOG_ERROR_COLOR = '#a32121'
LOG_WARNING_COLOR = '#865100'
LOG_SUCCESS_COLOR = '#176339'


# Data code:
class DesktopText(Enum):
	TITLE = auto()
	COMMON_SETTINGS = auto()
	MODEL_SETTINGS = auto()
	GENERATION = auto()
	RECIPE = auto()
	VARIANT_COUNT = auto()
	SEED = auto()
	RANDOMIZE = auto()
	POLYGONS = auto()
	OVERWRITE = auto()
	UNITY_INTEGRATION = auto()
	UNITY_PROJECT = auto()
	OUTPUT_FOLDER = auto()
	TARGET_FOLDER = auto()
	BLENDER = auto()
	BROWSE = auto()
	GENERATE = auto()
	RUNNING = auto()
	COMPLETE = auto()
	LOG = auto()
	CREATED_FILE = auto()
	FAILED = auto()
	ERROR_DETAIL = auto()
	INTEGER_FIELDS = auto()
	NUMBER_FIELD = auto()
	SETTINGS_LOAD_ERROR = auto()
	SETTINGS_SAVE_ERROR = auto()
	CLOSE_WITHOUT_SAVING = auto()
	SHOW_PREVIEWS = auto()
	PREVIEW = auto()
	PREVIOUS = auto()
	NEXT = auto()
	PREVIEW_POSITION = auto()
	PREVIEW_UNAVAILABLE = auto()
	PREVIEW_LOAD_ERROR = auto()


class LogLevel(StrEnum):
	INFO = auto()
	SUCCESS = auto()
	WARNING = auto()
	ERROR = auto()

def lookupDesktopText(key: DesktopText, detail: str = '', count: int = 0, index: int = 0) -> str:
	match key:
		case DesktopText.TITLE:
			return 'Blender Model Generator'
		case DesktopText.COMMON_SETTINGS:
			return 'Common settings'
		case DesktopText.MODEL_SETTINGS:
			return 'Model settings'
		case DesktopText.GENERATION:
			return 'Generation'
		case DesktopText.RECIPE:
			return 'Model type'
		case DesktopText.VARIANT_COUNT:
			return 'Variants'
		case DesktopText.SEED:
			return 'Seed'
		case DesktopText.RANDOMIZE:
			return 'Randomize'
		case DesktopText.POLYGONS:
			return 'Target triangles'
		case DesktopText.OVERWRITE:
			return 'Allow overwriting'
		case DesktopText.UNITY_INTEGRATION:
			return 'Unity integration'
		case DesktopText.UNITY_PROJECT:
			return 'Unity project'
		case DesktopText.OUTPUT_FOLDER:
			return 'Subfolder under Assets'
		case DesktopText.TARGET_FOLDER:
			return 'Target folder'
		case DesktopText.BLENDER:
			return 'Blender executable'
		case DesktopText.BROWSE:
			return 'Browse...'
		case DesktopText.GENERATE:
			return 'Generate FBX'
		case DesktopText.RUNNING:
			return 'Generating variants in Blender...'
		case DesktopText.COMPLETE:
			return f'FBX files created: {count}.'
		case DesktopText.LOG:
			return 'Generation log'
		case DesktopText.CREATED_FILE:
			return f'Created: {detail}'
		case DesktopText.FAILED:
			return 'Generation failed'
		case DesktopText.ERROR_DETAIL:
			return f'Generation failed: {detail}'
		case DesktopText.INTEGER_FIELDS:
			return 'Variants and seed must be whole numbers.'
		case DesktopText.NUMBER_FIELD:
			return f'{detail} must be a number.'
		case DesktopText.SETTINGS_LOAD_ERROR:
			return f'Could not load preferences. Using defaults. {detail}'
		case DesktopText.SETTINGS_SAVE_ERROR:
			return f'Could not save preferences: {detail}'
		case DesktopText.CLOSE_WITHOUT_SAVING:
			return 'Preferences could not be saved. Close without saving?'
		case DesktopText.SHOW_PREVIEWS:
			return 'Render variant previews'
		case DesktopText.PREVIEW:
			return 'Variant preview'
		case DesktopText.PREVIOUS:
			return 'Previous'
		case DesktopText.NEXT:
			return 'Next'
		case DesktopText.PREVIEW_POSITION:
			return f'{detail} ({index}/{count})'
		case DesktopText.PREVIEW_UNAVAILABLE:
			return 'Preview unavailable'
		case DesktopText.PREVIEW_LOAD_ERROR:
			return f'Could not display preview: {detail}'


# Functional code:
class GeneratorWindow:
	def __init__(self, root: tk.Tk, executor: ThreadPoolExecutor, settingsPath: Path = DEFAULT_SETTINGS_PATH):
		self.root = root
		self.executor = executor
		self.settingsPath = settingsPath
		self.settingsWarning = DEFAULT_ENTRY_VALUE
		try:
			settings = loadSettings(settingsPath)
		except (ValueError, OSError) as error:
			settings = {}
			self.settingsWarning = lookupDesktopText(DesktopText.SETTINGS_LOAD_ERROR, str(error))
		self.pending: Future[GenerationResult] | None = None
		self.previewBatch: GenerationResult | None = None
		self.previewIndex = 0
		self.previewImage: tk.PhotoImage | None = None
		self.logMessages: SimpleQueue[str] = SimpleQueue()
		self.recipeIds = {recipe.spec.label: name for name, recipe in RECIPES.items()}
		self.activeRecipe = self.readSetting(settings, RECIPE_FIELD, next(iter(RECIPES)))
		if self.activeRecipe not in RECIPES:
			self.activeRecipe = next(iter(RECIPES))
		self.recipe = tk.StringVar(root, RECIPES[self.activeRecipe].spec.label)
		self.status = tk.StringVar(root)
		self.useUnity = tk.BooleanVar(root, settings.get(UNITY_SETTING, DEFAULT_UNITY_INTEGRATION) is True)
		self.overwrite = tk.BooleanVar(root, settings.get(OVERWRITE_FIELD) is True)
		self.showPreviews = tk.BooleanVar(root, settings.get(PREVIEW_SETTING, DEFAULT_SHOW_PREVIEWS) is True)
		savedTarget = settings.get(POLYGON_TARGET_FIELD)
		self.polygonTarget = tk.IntVar(root, savedTarget if type(savedTarget) is int and MIN_POLYGON_TARGET <= savedTarget <= MAX_POLYGON_TARGET else DEFAULT_POLYGON_TARGET)
		storedParameters = settings.get(RECIPE_SETTINGS)
		self.savedParameters: dict[str, dict[str, object]] = {name: values for name, values in storedParameters.items()
			if name in RECIPES and isinstance(values, dict)} if isinstance(storedParameters, dict) else {}
		self.parameterFields: dict[str, tk.StringVar] = {}
		root.title(lookupDesktopText(DesktopText.TITLE))
		root.protocol(WINDOW_CLOSE_PROTOCOL, self.close)
		root.columnconfigure(GRID_LABEL_COLUMN, weight=GRID_EXPAND_WEIGHT)
		root.rowconfigure(GRID_LABEL_COLUMN, weight=GRID_EXPAND_WEIGHT)
		self.form = form = ttk.Frame(root, padding=FORM_PADDING)
		form.grid(sticky=tk.NSEW)
		form.columnconfigure(GRID_INPUT_COLUMN, weight=GRID_EXPAND_WEIGHT)
		rows = count()
		self.addSection(next(rows), DesktopText.COMMON_SETTINGS)
		self.variantCount = self.addEntry(form, next(rows), lookupDesktopText(DesktopText.VARIANT_COUNT),
			self.readSetting(settings, VARIANT_COUNT_FIELD, str(DEFAULT_VARIANT_COUNT)))
		self.seed = self.addEntry(form, next(rows), lookupDesktopText(DesktopText.SEED), self.readSetting(settings, SEED_FIELD, str(DEFAULT_SEED)),
			self.randomizeSeed, DesktopText.RANDOMIZE)
		polygonRow = next(rows)
		ttk.Label(form, text=lookupDesktopText(DesktopText.POLYGONS)).grid(row=polygonRow, column=GRID_LABEL_COLUMN, sticky=tk.W)
		tk.Scale(form, variable=self.polygonTarget, from_=MIN_POLYGON_TARGET, to=MAX_POLYGON_TARGET,
			orient=tk.HORIZONTAL).grid(row=polygonRow, column=GRID_INPUT_COLUMN, sticky=tk.EW)
		ttk.Checkbutton(form, text=lookupDesktopText(DesktopText.OVERWRITE), variable=self.overwrite).grid(row=next(rows),
			column=GRID_INPUT_COLUMN, sticky=tk.W, pady=FIELD_PADDING)
		self.unitySwitch = ttk.Checkbutton(form, text=lookupDesktopText(DesktopText.UNITY_INTEGRATION), variable=self.useUnity,
			command=self.updateDestinationFields)
		self.unitySwitch.grid(row=next(rows), column=GRID_INPUT_COLUMN, sticky=tk.W, pady=FIELD_PADDING)
		destinationRow, assetsRow = next(rows), next(rows)
		self.project = self.addEntry(form, destinationRow, lookupDesktopText(DesktopText.UNITY_PROJECT),
			self.readSetting(settings, UNITY_PROJECT_FIELD), lambda: self.chooseFolder(self.project))
		self.outputFolder = self.addEntry(form, assetsRow, lookupDesktopText(DesktopText.OUTPUT_FOLDER),
			self.readSetting(settings, OUTPUT_FOLDER_FIELD, DEFAULT_OUTPUT_FOLDER))
		self.unityFields = form.grid_slaves(row=destinationRow) + form.grid_slaves(row=assetsRow)
		self.targetFolder = self.addEntry(form, destinationRow, lookupDesktopText(DesktopText.TARGET_FOLDER),
			self.readSetting(settings, TARGET_SETTING), lambda: self.chooseFolder(self.targetFolder))
		self.targetFields = [widget for widget in form.grid_slaves(row=destinationRow) if widget not in self.unityFields]
		self.updateDestinationFields()
		self.blender = self.addEntry(form, next(rows), lookupDesktopText(DesktopText.BLENDER),
			self.readSetting(settings, BLENDER_SETTING, str(DEFAULT_BLENDER_EXECUTABLE)), self.chooseBlender)
		self.addSection(next(rows), DesktopText.MODEL_SETTINGS)
		recipeRow = next(rows)
		ttk.Label(form, text=lookupDesktopText(DesktopText.RECIPE)).grid(row=recipeRow, column=GRID_LABEL_COLUMN, sticky=tk.W, pady=FIELD_PADDING)
		selector = ttk.Combobox(form, state=COMBOBOX_READONLY_STATE, textvariable=self.recipe, values=tuple(self.recipeIds))
		selector.grid(row=recipeRow, column=GRID_INPUT_COLUMN, sticky=tk.EW)
		selector.bind(COMBOBOX_SELECTED_EVENT, self.showParameters)
		self.parameterRows = tuple(next(rows) for slot in range(max(len(recipe.spec.parameters) for recipe in RECIPES.values())))
		self.showParameters()
		self.addSection(next(rows), DesktopText.GENERATION)
		ttk.Checkbutton(form, text=lookupDesktopText(DesktopText.SHOW_PREVIEWS), variable=self.showPreviews).grid(row=next(rows),
			column=GRID_INPUT_COLUMN, sticky=tk.W, pady=FIELD_PADDING)
		self.generateButton = ttk.Button(form, text=lookupDesktopText(DesktopText.GENERATE), command=self.start)
		self.generateButton.grid(row=next(rows), column=GRID_LABEL_COLUMN, columnspan=GRID_COLUMN_COUNT,
			sticky=tk.EW, pady=FIELD_PADDING, ipady=GENERATE_PADDING)
		self.progress = ttk.Progressbar(form, mode=INDETERMINATE_PROGRESS_MODE)
		self.progress.grid(row=next(rows), column=GRID_LABEL_COLUMN, columnspan=GRID_COLUMN_COUNT, sticky=tk.EW, pady=FIELD_PADDING)
		ttk.Label(form, textvariable=self.status).grid(row=next(rows), column=GRID_LABEL_COLUMN, columnspan=GRID_COLUMN_COUNT, sticky=tk.W)
		self.outputTabs = ttk.Notebook(form)
		outputRow = next(rows)
		self.outputTabs.grid(row=outputRow, column=GRID_LABEL_COLUMN, columnspan=GRID_COLUMN_COUNT, sticky=tk.NSEW, pady=FIELD_PADDING)
		form.rowconfigure(outputRow, weight=GRID_EXPAND_WEIGHT)
		self.logPanel = ttk.Frame(self.outputTabs, padding=FIELD_PADDING)
		self.outputTabs.add(self.logPanel, text=lookupDesktopText(DesktopText.LOG))
		self.logView = ScrolledText(self.logPanel, height=LOG_HEIGHT, width=ENTRY_WIDTH, wrap=tk.WORD, state=tk.DISABLED)
		self.logView.pack(fill=tk.BOTH, expand=True)
		for level, color in ((LogLevel.ERROR, LOG_ERROR_COLOR), (LogLevel.WARNING, LOG_WARNING_COLOR), (LogLevel.SUCCESS, LOG_SUCCESS_COLOR)):
			self.logView.tag_configure(level, foreground=color)
		self.addPreviewPanel()
		if self.settingsWarning:
			self.appendLog(self.settingsWarning, LogLevel.WARNING)

	@staticmethod
	def readSetting(settings: dict[str, object], key: str, default: str = DEFAULT_ENTRY_VALUE) -> str:
		value = settings.get(key)
		return value if isinstance(value, str) else default

	def addSection(self, row: int, title: DesktopText) -> None:
		ttk.Label(self.form, text=lookupDesktopText(title)).grid(row=row, column=GRID_LABEL_COLUMN, sticky=tk.W, pady=FIELD_PADDING)
		ttk.Separator(self.form).grid(row=row, column=GRID_INPUT_COLUMN, columnspan=GRID_COLUMN_COUNT - GRID_INPUT_COLUMN, sticky=tk.EW)

	def addEntry(self, frame: ttk.Frame, row: int, label: str, initial: str = DEFAULT_ENTRY_VALUE,
			action: Callable[[], None] | None = None, actionText: DesktopText = DesktopText.BROWSE) -> tk.StringVar:
		value = tk.StringVar(self.root, initial)
		ttk.Label(frame, text=label).grid(row=row, column=GRID_LABEL_COLUMN, sticky=tk.W, padx=(0, FIELD_PADDING), pady=FIELD_PADDING)
		ttk.Entry(frame, textvariable=value, width=ENTRY_WIDTH).grid(row=row, column=GRID_INPUT_COLUMN, sticky=tk.EW)
		if action is not None:
			ttk.Button(frame, text=lookupDesktopText(actionText), command=action).grid(row=row, column=GRID_BROWSE_COLUMN, sticky=tk.EW, padx=(FIELD_PADDING, 0))
		return value

	def addPreviewPanel(self) -> None:
		self.previewPanel = ttk.Frame(self.outputTabs, padding=FIELD_PADDING)
		self.outputTabs.add(self.previewPanel, text=lookupDesktopText(DesktopText.PREVIEW), state=tk.DISABLED)
		navigation = ttk.Frame(self.previewPanel)
		navigation.pack(side=tk.BOTTOM, fill=tk.X)
		self.previewPrevious = ttk.Button(navigation, text=lookupDesktopText(DesktopText.PREVIOUS), command=lambda: self.showPreview(self.previewIndex - 1))
		self.previewPrevious.pack(side=tk.LEFT)
		self.previewNext = ttk.Button(navigation, text=lookupDesktopText(DesktopText.NEXT), command=lambda: self.showPreview(self.previewIndex + 1))
		self.previewNext.pack(side=tk.RIGHT)
		self.previewPosition = tk.StringVar(self.root)
		ttk.Label(self.previewPanel, textvariable=self.previewPosition, anchor=tk.CENTER).pack(side=tk.BOTTOM, fill=tk.X, pady=FIELD_PADDING)
		imageFrame = ttk.Frame(self.previewPanel, width=PREVIEW_SIZE, height=PREVIEW_SIZE)
		imageFrame.pack(fill=tk.BOTH, expand=True)
		imageFrame.pack_propagate(False)
		self.previewView = ttk.Label(imageFrame, anchor=tk.CENTER)
		self.previewView.pack(fill=tk.BOTH, expand=True)

	def setPreviewBatch(self, result: GenerationResult) -> None:
		self.previewBatch = result if any(result.previews) else None
		if self.previewBatch is None:
			self.previewView.configure(image=DEFAULT_ENTRY_VALUE, text=DEFAULT_ENTRY_VALUE)
			self.previewImage = None
			self.outputTabs.select(self.logPanel)
			self.outputTabs.tab(self.previewPanel, state=tk.DISABLED)
		else:
			self.showPreview(0)
			self.outputTabs.tab(self.previewPanel, state=tk.NORMAL)
			self.outputTabs.select(self.previewPanel)

	def showPreview(self, index: int) -> None:
		batch = self.previewBatch
		if batch is None or not 0 <= index < len(batch.previews):
			return
		self.previewIndex = index
		self.previewImage = None
		if picture := batch.previews[index]:
			try:
				self.previewImage = tk.PhotoImage(master=self.root, data=picture)
			except tk.TclError as error:
				self.appendLog(lookupDesktopText(DesktopText.PREVIEW_LOAD_ERROR, str(error)), LogLevel.WARNING)
		self.previewView.configure(image=self.previewImage or DEFAULT_ENTRY_VALUE,
			text=DEFAULT_ENTRY_VALUE if self.previewImage is not None else lookupDesktopText(DesktopText.PREVIEW_UNAVAILABLE))
		self.previewPosition.set(lookupDesktopText(DesktopText.PREVIEW_POSITION, batch.assets[index].name, len(batch.previews), index + 1))
		self.previewPrevious.state([BUTTON_ENABLED_STATE if index > 0 else tk.DISABLED])
		self.previewNext.state([BUTTON_ENABLED_STATE if index + 1 < len(batch.previews) else tk.DISABLED])

	def showParameters(self, event: tk.Event | None = None) -> None:
		self.rememberParameters()
		for row in self.parameterRows:
			for widget in self.form.grid_slaves(row=row):
				widget.destroy()
		self.activeRecipe = self.recipeIds[self.recipe.get()]
		recipe = RECIPES[self.activeRecipe]
		self.parameterFields = {name: self.addParameterField(row, name, parameter)
			for row, (name, parameter) in zip(self.parameterRows, recipe.spec.parameters.items())}

	def addParameterField(self, row: int, name: str, parameter: Parameter | ChoiceParameter) -> tk.StringVar:
		settings = self.savedParameters.get(self.activeRecipe, {})
		if isinstance(parameter, Parameter) and not parameter.whole:
			return self.addEntry(self.form, row, parameter.label, self.readSetting(settings, name, format(parameter.default, PARAMETER_DISPLAY_FORMAT)))
		ttk.Label(self.form, text=parameter.label).grid(row=row, column=GRID_LABEL_COLUMN, sticky=tk.W, padx=(0, FIELD_PADDING), pady=FIELD_PADDING)
		if isinstance(parameter, ChoiceParameter):
			stored = self.readSetting(settings, name, parameter.default)
			value = tk.StringVar(self.root, parameter.options.get(stored, parameter.options[parameter.default]))
			widget = ttk.Combobox(self.form, state=COMBOBOX_READONLY_STATE, textvariable=value, width=ENTRY_WIDTH,
				values=tuple(parameter.options.values()))
		else:
			value = tk.StringVar(self.root, self.readSetting(settings, name, format(parameter.default, PARAMETER_DISPLAY_FORMAT)))
			widget = ttk.Spinbox(self.form, textvariable=value, width=ENTRY_WIDTH, from_=parameter.minimum, to=parameter.maximum)
		widget.grid(row=row, column=GRID_INPUT_COLUMN, sticky=tk.EW)
		return value

	@staticmethod
	def readParameterChoice(parameter: Parameter | ChoiceParameter, value: str) -> str:
		if isinstance(parameter, ChoiceParameter):
			return next((key for key, label in parameter.options.items() if label == value), value)
		return value

	def rememberParameters(self) -> None:
		if self.parameterFields:
			parameters = RECIPES[self.activeRecipe].spec.parameters
			self.savedParameters[self.activeRecipe] = {name: self.readParameterChoice(parameters[name], value.get())
				for name, value in self.parameterFields.items()}

	def trySaveSettings(self) -> bool:
		self.rememberParameters()
		try:
			saveSettings(self.settingsPath, {RECIPE_FIELD: self.activeRecipe, RECIPE_SETTINGS: self.savedParameters,
				VARIANT_COUNT_FIELD: self.variantCount.get(), SEED_FIELD: self.seed.get(), POLYGON_TARGET_FIELD: self.polygonTarget.get(),
				OVERWRITE_FIELD: self.overwrite.get(), PREVIEW_SETTING: self.showPreviews.get(), UNITY_SETTING: self.useUnity.get(), UNITY_PROJECT_FIELD: self.project.get(),
				OUTPUT_FOLDER_FIELD: self.outputFolder.get(), TARGET_SETTING: self.targetFolder.get(), BLENDER_SETTING: self.blender.get()})
		except OSError as error:
			self.appendLog(lookupDesktopText(DesktopText.SETTINGS_SAVE_ERROR, str(error)), LogLevel.WARNING)
			return False
		return True

	def randomizeSeed(self) -> None:
		self.seed.set(str(randbelow(RANDOM_SEED_RANGE)))

	def updateDestinationFields(self) -> None:
		shown, hidden = (self.unityFields, self.targetFields) if self.useUnity.get() else (self.targetFields, self.unityFields)
		for widget in hidden:
			widget.grid_remove()
		for widget in shown:
			widget.grid()

	def chooseFolder(self, value: tk.StringVar) -> None:
		path = filedialog.askdirectory(parent=self.root, initialdir=value.get() or str(TOOL_DIRECTORY), mustexist=True)
		if path:
			value.set(path)

	def chooseBlender(self) -> None:
		current = Path(self.blender.get())
		path = filedialog.askopenfilename(parent=self.root, initialdir=str(current.parent), initialfile=current.name)
		if path:
			self.blender.set(path)

	def readParameters(self, recipeId: str) -> dict[str, recipeValue]:
		parameters: dict[str, recipeValue] = {}
		for name, entry in self.parameterFields.items():
			parameter = RECIPES[recipeId].spec.parameters[name]
			if isinstance(parameter, ChoiceParameter):
				parameters[name] = self.readParameterChoice(parameter, entry.get())
				continue
			try:
				parameters[name] = float(entry.get())
			except ValueError as error:
				raise ValueError(lookupDesktopText(DesktopText.NUMBER_FIELD, parameter.label)) from error
		return parameters

	def start(self) -> None:
		self.outputTabs.select(self.logPanel)
		self.trySaveSettings()
		self.appendLog(lookupDesktopText(DesktopText.RUNNING))
		try:
			try:
				count, seed = int(self.variantCount.get()), int(self.seed.get())
			except ValueError as error:
				raise ValueError(lookupDesktopText(DesktopText.INTEGER_FIELDS)) from error
			recipeId = self.recipeIds[self.recipe.get()]
			fields = {RECIPE_FIELD: recipeId, PARAMETERS_FIELD: self.readParameters(recipeId), VARIANT_COUNT_FIELD: count, SEED_FIELD: seed,
				POLYGON_TARGET_FIELD: self.polygonTarget.get(), OVERWRITE_FIELD: self.overwrite.get(),
				OUTPUT_FOLDER_FIELD: self.outputFolder.get() if self.useUnity.get() else self.targetFolder.get()}
			if self.useUnity.get():
				fields[UNITY_PROJECT_FIELD] = self.project.get()
			job = createJob(fields, TOOL_DIRECTORY)
			self.pending = self.executor.submit(generateBatch, job, TOOL_DIRECTORY / self.blender.get(), self.logMessages.put, renderPreviews=self.showPreviews.get())
		except Exception as error:
			self.showError(error)
			return
		self.generateButton.state([tk.DISABLED])
		self.status.set(lookupDesktopText(DesktopText.RUNNING))
		self.progress.start()
		self.root.after(POLL_INTERVAL_MS, self.poll)

	def poll(self) -> None:
		pending = self.pending
		if pending is None:
			return
		finished = pending.done()
		while not self.logMessages.empty():
			for line in self.logMessages.get_nowait().splitlines():
				match = BLENDER_SEVERITY.match(line.lstrip().lower())
				level = LogLevel.INFO
				if match is not None:
					level = LogLevel.WARNING if match.group(1) in (LogLevel.WARNING, BLENDER_WARNING_ABBREVIATION) else LogLevel.ERROR
				self.appendLog(line, level)
		if not finished:
			self.root.after(POLL_INTERVAL_MS, self.poll)
			return
		self.progress.stop()
		self.pending = None
		self.generateButton.state([BUTTON_ENABLED_STATE])
		try:
			result = pending.result()
		except Exception as error:
			self.showError(error)
		else:
			self.setPreviewBatch(result)
			self.status.set(lookupDesktopText(DesktopText.COMPLETE, count=len(result.assets)))
			for path in result.assets:
				self.appendLog(lookupDesktopText(DesktopText.CREATED_FILE, str(path)), LogLevel.SUCCESS)
			self.appendLog(self.status.get(), LogLevel.SUCCESS)

	def appendLog(self, message: str, level: LogLevel = LogLevel.INFO) -> None:
		self.logView.configure(state=tk.NORMAL)
		self.logView.insert(tk.END, message, level)
		self.logView.insert(tk.END, LOG_LINE_ENDING)
		self.logView.configure(state=tk.DISABLED)
		self.logView.see(tk.END)

	def showError(self, error: Exception) -> None:
		self.outputTabs.select(self.logPanel)
		self.status.set(lookupDesktopText(DesktopText.FAILED))
		self.appendLog(lookupDesktopText(DesktopText.ERROR_DETAIL, str(error)), LogLevel.ERROR)
		if not isinstance(error, (ValueError, OSError, RuntimeError, SubprocessError)):
			for fragment in format_exception(error):
				self.appendLog(fragment.rstrip(), LogLevel.ERROR)

	def close(self) -> None:
		if self.pending is None and (self.trySaveSettings() or messagebox.askokcancel(lookupDesktopText(DesktopText.TITLE),
				lookupDesktopText(DesktopText.CLOSE_WITHOUT_SAVING), parent=self.root)):
			self.root.destroy()

def main() -> None:
	root = tk.Tk()
	with ThreadPoolExecutor(max_workers=1) as executor:
		GeneratorWindow(root, executor)
		root.mainloop()