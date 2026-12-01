import argparse
import json
import sys
from collections.abc import Sequence
from enum import Enum, auto
from pathlib import Path
from subprocess import SubprocessError

PYTHON_MAIN_MODULE_NAME = '__main__'
JOB_ARGUMENT = 'job'
JOB_JSON_ENCODING = 'utf-8-sig'
BLENDER_OPTION = '--blender'
PROJECT_OPTION = '--unity-project'
ASSETS_RESULT = 'assets'
FAILED_EXIT_CODE = 1


# Data code:
class CliText(Enum):
	DESCRIPTION = auto()
	JOB = auto()
	BLENDER = auto()
	PROJECT = auto()
	JOB_OBJECT = auto()

def lookupCliText(key: CliText) -> str:
	match key:
		case CliText.DESCRIPTION:
			return 'Generate procedural FBX variants for a folder or a Unity project.'
		case CliText.JOB:
			return 'Path to the JSON generation job.'
		case CliText.BLENDER:
			return 'Override the Blender executable. Relative paths are resolved beside the job file.'
		case CliText.PROJECT:
			return 'Select or override the Unity project. Relative paths are resolved beside the job file.'
		case CliText.JOB_OBJECT:
			return 'The job file must contain a JSON object.'

# Functional code:
def main(arguments: Sequence[str] | None = None) -> int:
	from Core.GenerationPipeline import DEFAULT_BLENDER_EXECUTABLE, RECIPE_FIELD, UNITY_PROJECT_FIELD, createJob, generate
	parser = argparse.ArgumentParser(description=lookupCliText(CliText.DESCRIPTION))
	parser.add_argument(JOB_ARGUMENT, type=Path, help=lookupCliText(CliText.JOB))
	parser.add_argument(BLENDER_OPTION, type=Path, help=lookupCliText(CliText.BLENDER))
	parser.add_argument(PROJECT_OPTION, help=lookupCliText(CliText.PROJECT))
	options = parser.parse_args(arguments)
	try:
		jobPath = options.job.resolve()
		fields = json.loads(jobPath.read_text(encoding=JOB_JSON_ENCODING))
		if not isinstance(fields, dict):
			raise ValueError(lookupCliText(CliText.JOB_OBJECT))
		if options.unity_project is not None:
			fields[UNITY_PROJECT_FIELD] = options.unity_project
		job = createJob(fields, jobPath.parent)
		executable = DEFAULT_BLENDER_EXECUTABLE if options.blender is None else jobPath.parent / options.blender
		assets = generate(job, executable)
	except (ValueError, OSError, RuntimeError, SubprocessError) as error:
		print(error, file=sys.stderr)
		return FAILED_EXIT_CODE
	project = job.unityProject
	if project is None:
		print(json.dumps({RECIPE_FIELD: job.recipe, ASSETS_RESULT: [path.as_posix() for path in assets]}))
	else:
		print(json.dumps({RECIPE_FIELD: job.recipe, UNITY_PROJECT_FIELD: str(project),
			ASSETS_RESULT: [path.relative_to(project).as_posix() for path in assets]}))
	return 0

if __name__ == PYTHON_MAIN_MODULE_NAME:
	sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
	raise SystemExit(main())