import json
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from Blender.BlenderWorker import (PLAN_POLYGON_TARGET_FIELD, PLAN_PREVIEWS_FIELD, PREVIEW_SUFFIX, SCRIPT_ARGUMENT_SEPARATOR,
	VARIANT_FILENAME_FIELD, WORKER_PLAN_ENCODING, VariantPlan, WorkerPlan)
from Core.RecipeCatalog import RECIPES
from Core.RecipeContract import DEFAULT_POLYGON_TARGET, MAX_POLYGON_TARGET, MIN_POLYGON_TARGET, recipeValue, validateParameters
from Unity.MaterialIntegration import installMaterialIntegration

WORKER_SCRIPT = Path(__file__).resolve().parent.parent / 'Blender' / 'BlenderWorker.py'
ASSETS_DIRECTORY = 'Assets'
UNITY_VERSION_FILE = Path('ProjectSettings', 'ProjectVersion.txt')
WORKER_PLAN_FILENAME = 'Plan.json'
FBX_EXTENSION = '.fbx'
PYTHON_ERROR_EXIT_CODE = 1
BLENDER_STARTUP_FLAGS = ('--background', '--factory-startup', '--disable-autoexec')
BLENDER_PYTHON_EXIT_CODE_OPTION = '--python-exit-code'
BLENDER_PYTHON_SCRIPT_OPTION = '--python'
BLENDER_OUTPUT_ENCODING = 'utf-8'
BLENDER_OUTPUT_ERROR_POLICY = 'replace'
WINDOWS_NO_WINDOW_FLAG_ATTRIBUTE = 'CREATE_NO_WINDOW'
PARENT_PATH_COMPONENT = '..'
READ_BINARY_MODE = 'rb'
CREATE_BINARY_EXCLUSIVE_MODE = 'xb'
RECIPE_FIELD = 'recipe'
PARAMETERS_FIELD = 'parameters'
VARIANT_COUNT_FIELD = 'variantCount'
SEED_FIELD = 'seed'
UNITY_PROJECT_FIELD = 'unityProject'
OUTPUT_FOLDER_FIELD = 'outputFolder'
OVERWRITE_FIELD = 'overwrite'
POLYGON_TARGET_FIELD = PLAN_POLYGON_TARGET_FIELD
REPLACEMENT_STAGE_PREFIX = '.bmg-'
BACKUP_DIRECTORY = 'backup'

# Configurables:
DEFAULT_BLENDER_EXECUTABLE = Path(r'E:\Program Files\Blender Foundation\Blender 5.3\blender.exe')
MAX_VARIANT_COUNT = 100
BLENDER_TIMEOUT_SECONDS = 600
DEFAULT_VARIANT_COUNT = 3
DEFAULT_SEED = 1
DEFAULT_OUTPUT_FOLDER = 'GeneratedModels'


# Data code:
class JobText(Enum):
	FIELD = auto()
	RECIPE = auto()
	COUNT = auto()
	POLYGONS = auto()
	OVERWRITE = auto()
	SEED = auto()
	PARAMETERS = auto()
	PROJECT = auto()
	DESTINATION = auto()
	TARGET_FOLDER = auto()
	TARGET_CHANGED = auto()
	COLLISION = auto()
	EXECUTABLE = auto()
	BLENDER_START = auto()
	BLENDER_LAUNCH_FAILED = auto()
	BLENDER = auto()
	BLENDER_TIMEOUT = auto()
	BLENDER_OUTPUT = auto()
	DESTINATION_SELECTED = auto()
	DELIVERY = auto()
	INCOMPLETE_COPY = auto()
	ROLLBACK = auto()
	MISSING_EXPORT = auto()
	PREVIEW_UNAVAILABLE = auto()

def lookupJobText(key: JobText, detail: str = '', *, number: int = 0, output: str = '', rollback: str = '') -> str:
	match key:
		case JobText.FIELD:
			return f'{detail} is required and must be a non-empty string.'
		case JobText.RECIPE:
			return f'Unknown recipe: {detail}. Choose {", ".join(RECIPES)}.'
		case JobText.COUNT:
			return f'Variant count must be an integer from 1 to {MAX_VARIANT_COUNT}.'
		case JobText.POLYGONS:
			return f'Polygon target must be an integer from {MIN_POLYGON_TARGET} to {MAX_POLYGON_TARGET}.'
		case JobText.OVERWRITE:
			return 'Overwrite must be true or false.'
		case JobText.SEED:
			return 'Seed must be a non-negative integer.'
		case JobText.PARAMETERS:
			return 'Recipe parameters must be a JSON object.'
		case JobText.PROJECT:
			return f'Not a Unity project with its own Assets directory: {detail}.'
		case JobText.DESTINATION:
			return f'Output folder must be a relative directory under Assets: {detail}.'
		case JobText.TARGET_FOLDER:
			return f'Target folder is not a directory: {detail}.'
		case JobText.TARGET_CHANGED:
			return f'Export destination changed during generation: {detail}.'
		case JobText.COLLISION:
			return f'Cannot write to {detail}. Choose another folder or enable overwriting for existing files.'
		case JobText.EXECUTABLE:
			return f'Blender executable not found: {detail}.'
		case JobText.BLENDER_START:
			return f'Running Blender: {detail}'
		case JobText.BLENDER_LAUNCH_FAILED:
			return f'Could not start Blender at {detail}: {output}'
		case JobText.BLENDER:
			return f'Blender at {detail} exited with code {number}.\n{output}'
		case JobText.BLENDER_TIMEOUT:
			return f'Blender at {detail} timed out after {number} seconds.\n{output}'
		case JobText.BLENDER_OUTPUT:
			return f'Blender output:\n{detail}' if detail else 'Blender produced no diagnostic output.'
		case JobText.DESTINATION_SELECTED:
			return f'Export destination: {detail}'
		case JobText.DELIVERY:
			return f'Copying {number} FBX file(s) to {detail}'
		case JobText.INCOMPLETE_COPY:
			return f'Exported file size does not match the Blender output: {detail}.'
		case JobText.ROLLBACK:
			return f'Could not restore a previous export. Backups are in {detail}.\n{output}\n{rollback}'
		case JobText.MISSING_EXPORT:
			return f'Blender did not produce the expected FBX: {detail}.'
		case JobText.PREVIEW_UNAVAILABLE:
			return f'WARNING: Preview unavailable for {detail}.'

def makeVariantFilename(recipe: str, index: int) -> str:
	return f'{recipe}_{index + 1:03d}{FBX_EXTENSION}'


# Functional code:
@dataclass(frozen=True)
class GenerationJob:
	recipe: str
	parameters: dict[str, recipeValue]
	variantCount: int
	seed: int
	unityProject: Path | None
	outputFolder: Path
	polygonTarget: int = DEFAULT_POLYGON_TARGET
	overwrite: bool = False


@dataclass(frozen=True)
class GenerationResult:
	assets: list[Path]
	previews: list[bytes | None]

def requireText(fields: Mapping[str, object], name: str) -> str:
	value = fields.get(name)
	if not isinstance(value, str) or not value.strip():
		raise ValueError(lookupJobText(JobText.FIELD, name))
	return value

def resolveDestination(project: Path | None, folder: Path) -> Path:
	if project is None:
		destination = folder.resolve()
		if destination.exists() and not destination.is_dir():
			raise ValueError(lookupJobText(JobText.TARGET_FOLDER, str(destination)))
		return destination
	assets = project / ASSETS_DIRECTORY
	if not assets.is_dir() or assets.resolve() != assets or not (project / UNITY_VERSION_FILE).is_file():
		raise ValueError(lookupJobText(JobText.PROJECT, str(project)))
	if folder.anchor or PARENT_PATH_COMPONENT in folder.parts:
		raise ValueError(lookupJobText(JobText.DESTINATION, str(folder)))
	destination = (assets / folder).resolve()
	if not destination.is_relative_to(assets) or destination.exists() and not destination.is_dir():
		raise ValueError(lookupJobText(JobText.DESTINATION, str(folder)))
	return destination

def createJob(fields: Mapping[str, object], baseDirectory: Path) -> GenerationJob:
	recipeId = requireText(fields, RECIPE_FIELD)
	if recipeId not in RECIPES:
		raise ValueError(lookupJobText(JobText.RECIPE, recipeId))
	parameters = fields.get(PARAMETERS_FIELD, {})
	if not isinstance(parameters, dict):
		raise ValueError(lookupJobText(JobText.PARAMETERS))
	variantCount = fields.get(VARIANT_COUNT_FIELD)
	if not isinstance(variantCount, int) or isinstance(variantCount, bool) or not 1 <= variantCount <= MAX_VARIANT_COUNT:
		raise ValueError(lookupJobText(JobText.COUNT))
	seed = fields.get(SEED_FIELD)
	if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
		raise ValueError(lookupJobText(JobText.SEED))
	polygonTarget = fields.get(POLYGON_TARGET_FIELD, DEFAULT_POLYGON_TARGET)
	if type(polygonTarget) is not int or not MIN_POLYGON_TARGET <= polygonTarget <= MAX_POLYGON_TARGET:
		raise ValueError(lookupJobText(JobText.POLYGONS))
	overwrite = fields.get(OVERWRITE_FIELD, False)
	if not isinstance(overwrite, bool):
		raise ValueError(lookupJobText(JobText.OVERWRITE))
	project = (baseDirectory / requireText(fields, UNITY_PROJECT_FIELD)).resolve() if UNITY_PROJECT_FIELD in fields else None
	folder = Path(requireText(fields, OUTPUT_FOLDER_FIELD))
	if project is None:
		folder = baseDirectory.resolve() / folder
	resolveDestination(project, folder)
	return GenerationJob(recipeId, validateParameters(RECIPES[recipeId].spec, parameters), variantCount, seed, project, folder, polygonTarget, overwrite)

def planVariants(job: GenerationJob) -> list[VariantPlan]:
	return [VariantPlan(filename=makeVariantFilename(job.recipe, index), seed=job.seed + index)
		for index in range(job.variantCount)]

def runBlender(executable: Path, script: Path, arguments: Sequence[Path]) -> str:
	if not executable.is_file():
		raise ValueError(lookupJobText(JobText.EXECUTABLE, str(executable)))
	command = [str(executable.resolve()), *BLENDER_STARTUP_FLAGS, BLENDER_PYTHON_EXIT_CODE_OPTION, str(PYTHON_ERROR_EXIT_CODE),
		BLENDER_PYTHON_SCRIPT_OPTION, str(script.resolve()), SCRIPT_ARGUMENT_SEPARATOR, *(str(path.resolve()) for path in arguments)]
	try:
		result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding=BLENDER_OUTPUT_ENCODING,
			errors=BLENDER_OUTPUT_ERROR_POLICY, timeout=BLENDER_TIMEOUT_SECONDS,
			creationflags=getattr(subprocess, WINDOWS_NO_WINDOW_FLAG_ATTRIBUTE, 0), check=False)
	except subprocess.TimeoutExpired as error:
		output = error.stdout.decode(BLENDER_OUTPUT_ENCODING, errors=BLENDER_OUTPUT_ERROR_POLICY) if isinstance(error.stdout, bytes) else error.stdout
		raise RuntimeError(lookupJobText(JobText.BLENDER_TIMEOUT, command[0], number=BLENDER_TIMEOUT_SECONDS,
			output=lookupJobText(JobText.BLENDER_OUTPUT, output.strip()) if output else lookupJobText(JobText.BLENDER_OUTPUT))) from error
	except OSError as error:
		raise RuntimeError(lookupJobText(JobText.BLENDER_LAUNCH_FAILED, command[0], output=str(error))) from error
	if result.returncode:
		raise RuntimeError(lookupJobText(JobText.BLENDER, command[0], number=result.returncode,
			output=lookupJobText(JobText.BLENDER_OUTPUT, result.stdout.strip())))
	return result.stdout

def checkCollisions(paths: Sequence[Path], overwrite: bool = False) -> None:
	for path in paths:
		if path.is_symlink() or path.exists() and (not overwrite or not path.is_file()):
			raise FileExistsError(lookupJobText(JobText.COLLISION, str(path)))

def deliverAssets(sources: Sequence[Path], targets: Sequence[Path]) -> None:
	created: list[Path] = []
	try:
		for source, target in zip(sources, targets, strict=True):
			with source.open(READ_BINARY_MODE) as inputFile, target.open(CREATE_BINARY_EXCLUSIVE_MODE) as outputFile:
				created.append(target)
				shutil.copyfileobj(inputFile, outputFile)
			if target.stat().st_size != source.stat().st_size:
				raise OSError(lookupJobText(JobText.INCOMPLETE_COPY, str(target)))
	except OSError:
		for target in created:
			target.unlink(missing_ok=True)
		raise

def replaceAssets(sources: Sequence[Path], targets: Sequence[Path], destination: Path) -> None:
	stage = Path(mkdtemp(dir=destination, prefix=REPLACEMENT_STAGE_PREFIX))
	keepBackups = False
	try:
		staged = [stage / target.name for target in targets]
		deliverAssets(sources, staged)
		backup = stage / BACKUP_DIRECTORY
		backup.mkdir()
		replaced: list[Path] = []
		originals: dict[Path, Path] = {}
		try:
			for source, target in zip(staged, targets, strict=True):
				checkCollisions([target], overwrite=True)
				if target.is_file():
					originals[target] = Path(shutil.copy2(target, backup / target.name))
				source.replace(target)
				replaced.append(target)
		except OSError as error:
			try:
				for target in reversed(replaced):
					if target in originals:
						originals[target].replace(target)
					else:
						target.unlink(missing_ok=True)
			except OSError as rollbackError:
				keepBackups = True
				raise OSError(lookupJobText(JobText.ROLLBACK, str(backup), output=str(error), rollback=str(rollbackError))) from rollbackError
			raise
	finally:
		if not keepBackups:
			shutil.rmtree(stage, ignore_errors=True)

def generate(job: GenerationJob, blenderExecutable: Path = DEFAULT_BLENDER_EXECUTABLE, onLog: Callable[[str], None] | None = None) -> list[Path]:
	return generateBatch(job, blenderExecutable, onLog).assets

def readPreview(path: Path, onLog: Callable[[str], None] | None) -> bytes | None:
	try:
		if image := path.read_bytes():
			return image
	except OSError:
		pass
	if onLog is not None:
		onLog(lookupJobText(JobText.PREVIEW_UNAVAILABLE, path.name))
	return None

def generateBatch(job: GenerationJob, blenderExecutable: Path = DEFAULT_BLENDER_EXECUTABLE, onLog: Callable[[str], None] | None = None, *,
		renderPreviews: bool = False) -> GenerationResult:
	variants = planVariants(job)
	destination = resolveDestination(job.unityProject, job.outputFolder)
	if onLog is not None:
		onLog(lookupJobText(JobText.DESTINATION_SELECTED, str(destination)))
	targets = [destination / variant[VARIANT_FILENAME_FIELD] for variant in variants]
	checkCollisions(targets, job.overwrite)
	with TemporaryDirectory() as workingDirectory:
		workingPath = Path(workingDirectory)
		planPath = workingPath / WORKER_PLAN_FILENAME
		plan = WorkerPlan(recipe=job.recipe, parameters=job.parameters, polygonTarget=job.polygonTarget, variants=variants)
		if renderPreviews:
			plan[PLAN_PREVIEWS_FIELD] = True
		planPath.write_text(json.dumps(plan), encoding=WORKER_PLAN_ENCODING)
		if onLog is not None:
			onLog(lookupJobText(JobText.BLENDER_START, str(blenderExecutable.resolve())))
		output = runBlender(blenderExecutable, WORKER_SCRIPT, [planPath])
		if onLog is not None and output.strip():
			onLog(lookupJobText(JobText.BLENDER_OUTPUT, output.strip()))
		sources = [workingPath / variant[VARIANT_FILENAME_FIELD] for variant in variants]
		for source in sources:
			if not source.is_file() or source.stat().st_size == 0:
				raise RuntimeError(lookupJobText(JobText.MISSING_EXPORT, source.name))
		previews = [readPreview(source.with_suffix(PREVIEW_SUFFIX), onLog) for source in sources] if renderPreviews else []
		if resolveDestination(job.unityProject, job.outputFolder) != destination:
			raise ValueError(lookupJobText(JobText.TARGET_CHANGED, str(job.outputFolder)))
		checkCollisions(targets, job.overwrite)
		if onLog is not None:
			onLog(lookupJobText(JobText.DELIVERY, str(destination), number=len(targets)))
		destination.mkdir(parents=True, exist_ok=True)
		with installMaterialIntegration(job.unityProject, targets):
			if job.overwrite:
				replaceAssets(sources, targets, destination)
			else:
				deliverAssets(sources, targets)
	return GenerationResult(targets, previews)