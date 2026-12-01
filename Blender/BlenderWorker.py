import json
import sys
from enum import Enum, auto
from pathlib import Path
from typing import Final, TypedDict

PYTHON_MAIN_MODULE_NAME = '__main__'
SCRIPT_ARGUMENT_SEPARATOR = '--'
WORKER_PLAN_ENCODING = 'utf-8'
PLAN_RECIPE_FIELD: Final = 'recipe'
PLAN_PARAMETERS_FIELD: Final = 'parameters'
PLAN_POLYGON_TARGET_FIELD: Final = 'polygonTarget'
PLAN_VARIANTS_FIELD: Final = 'variants'
VARIANT_FILENAME_FIELD: Final = 'filename'
VARIANT_SEED_FIELD: Final = 'seed'
FBX_FORWARD_AXIS = '-Z'
FBX_UP_AXIS = 'Y'
FBX_MESH_TYPE = 'MESH'
FBX_SCALE_POLICY = 'FBX_SCALE_UNITS'
FBX_NORMAL_POLICY = 'FACE'
FBX_FINISHED_STATUS = 'FINISHED'
METRIC_UNITS = 'METRIC'
METERS_PER_UNIT = 1.0


# Data code:
class WorkerText(Enum):
	INVALID_ARGUMENTS = auto()
	EXPORT_FAILED = auto()

def lookupWorkerText(key: WorkerText, filename: str = '') -> str:
	match key:
		case WorkerText.INVALID_ARGUMENTS:
			return 'Blender requires one generation plan file after --.'
		case WorkerText.EXPORT_FAILED:
			return f'Blender could not export {filename}.'


# Functional code:
class VariantPlan(TypedDict):
	filename: str
	seed: int


class WorkerPlan(TypedDict):
	recipe: str
	parameters: dict[str, float]
	polygonTarget: int
	variants: list[VariantPlan]

def runWorker(planPath: Path) -> None:
	from Blender.BlenderMesh import loadBlender
	from Core.RecipeCatalog import RECIPES
	blender = loadBlender()
	plan: WorkerPlan = json.loads(planPath.read_text(encoding=WORKER_PLAN_ENCODING))
	recipe = RECIPES[plan[PLAN_RECIPE_FIELD]]
	for variant in plan[PLAN_VARIANTS_FIELD]:
		blender.ops.wm.read_factory_settings(use_empty=True)
		blender.context.scene.unit_settings.system = METRIC_UNITS
		blender.context.scene.unit_settings.scale_length = METERS_PER_UNIT
		model = recipe.build(plan[PLAN_PARAMETERS_FIELD], variant[VARIANT_SEED_FIELD], plan[PLAN_POLYGON_TARGET_FIELD])
		model.select_set(True)
		blender.context.view_layer.objects.active = model
		result = blender.ops.export_scene.fbx(filepath=str(planPath.parent / variant[VARIANT_FILENAME_FIELD]), use_selection=True,
			object_types={FBX_MESH_TYPE}, axis_forward=FBX_FORWARD_AXIS, axis_up=FBX_UP_AXIS, apply_unit_scale=True,
			apply_scale_options=FBX_SCALE_POLICY, mesh_smooth_type=FBX_NORMAL_POLICY, use_triangles=True, bake_anim=False)
		if result != {FBX_FINISHED_STATUS}:
			raise RuntimeError(lookupWorkerText(WorkerText.EXPORT_FAILED, variant[VARIANT_FILENAME_FIELD]))

def main() -> None:
	if SCRIPT_ARGUMENT_SEPARATOR not in sys.argv:
		raise ValueError(lookupWorkerText(WorkerText.INVALID_ARGUMENTS))
	arguments = sys.argv[sys.argv.index(SCRIPT_ARGUMENT_SEPARATOR) + 1:]
	if len(arguments) != 1:
		raise ValueError(lookupWorkerText(WorkerText.INVALID_ARGUMENTS))
	sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
	runWorker(Path(arguments[0]))

if __name__ == PYTHON_MAIN_MODULE_NAME:
	main()