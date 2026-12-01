import json
import sys
from enum import Enum, auto
from importlib import import_module
from pathlib import Path
from typing import Any, Final, NotRequired, TypedDict

PYTHON_MAIN_MODULE_NAME = '__main__'
SCRIPT_ARGUMENT_SEPARATOR = '--'
WORKER_PLAN_ENCODING = 'utf-8'
PLAN_RECIPE_FIELD: Final = 'recipe'
PLAN_PARAMETERS_FIELD: Final = 'parameters'
PLAN_POLYGON_TARGET_FIELD: Final = 'polygonTarget'
PLAN_VARIANTS_FIELD: Final = 'variants'
PLAN_PREVIEWS_FIELD: Final = 'renderPreviews'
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
PREVIEW_SUFFIX = '.png'
PREVIEW_FORMAT = 'PNG'
PREVIEW_ENGINE = 'BLENDER_WORKBENCH'
PREVIEW_BACKGROUND_TYPE = 'WORLD'
PREVIEW_LIGHT_TYPE = 'STUDIO'
PREVIEW_COLOR_TYPE = 'MATERIAL'
PREVIEW_CAVITY_TYPE = 'BOTH'
PREVIEW_CAMERA_TYPE = 'ORTHO'
PREVIEW_CAMERA_FORWARD = '-Z'
PREVIEW_CAMERA_UP = 'Y'
PREVIEW_WORLD_NAME = 'ModelPreviewWorld'
MATHUTILS_MODULE_NAME = 'mathutils'

# Configurables:
PREVIEW_SIZE = 360
PREVIEW_VIEW_DIRECTION = (0.62, -1.0, 0.53)
PREVIEW_FRAME_MARGIN = 1.22
PREVIEW_CAMERA_DISTANCE = 3.0
PREVIEW_BACKGROUND_COLOR = (0.17, 0.19, 0.21)


# Data code:
class WorkerText(Enum):
	INVALID_ARGUMENTS = auto()
	EXPORT_FAILED = auto()
	PREVIEW_FAILED = auto()

def lookupWorkerText(key: WorkerText, filename: str = '', detail: str = '') -> str:
	match key:
		case WorkerText.INVALID_ARGUMENTS:
			return 'Blender requires one generation plan file after --.'
		case WorkerText.EXPORT_FAILED:
			return f'Blender could not export {filename}.'
		case WorkerText.PREVIEW_FAILED:
			return f'WARNING: Preview could not be rendered for {filename}. {detail}'


# Functional code:
class VariantPlan(TypedDict):
	filename: str
	seed: int


class WorkerPlan(TypedDict):
	recipe: str
	parameters: dict[str, float | str]
	polygonTarget: int
	variants: list[VariantPlan]
	renderPreviews: NotRequired[bool]

def renderPreview(blender: Any, model: Any, path: Path) -> None:
	vector = import_module(MATHUTILS_MODULE_NAME).Vector
	blender.context.view_layer.update()
	bounds = [model.matrix_world @ vector(corner) for corner in model.bound_box]
	center = sum(bounds, vector()) / len(bounds)
	direction = vector(PREVIEW_VIEW_DIRECTION).normalized()
	rotation = (-direction).to_track_quat(PREVIEW_CAMERA_FORWARD, PREVIEW_CAMERA_UP)
	inverse = rotation.inverted()
	projected = [inverse @ (corner - center) for corner in bounds]
	span = max(max(point.x for point in projected) - min(point.x for point in projected),
		max(point.y for point in projected) - min(point.y for point in projected))
	blender.ops.object.camera_add(location=center + direction * span * PREVIEW_CAMERA_DISTANCE, rotation=rotation.to_euler())
	scene = blender.context.scene
	scene.camera = blender.context.object
	scene.camera.data.type = PREVIEW_CAMERA_TYPE
	scene.camera.data.ortho_scale = span * PREVIEW_FRAME_MARGIN
	scene.render.engine = PREVIEW_ENGINE
	scene.render.resolution_x = scene.render.resolution_y = PREVIEW_SIZE
	scene.render.image_settings.file_format = PREVIEW_FORMAT
	scene.render.filepath = str(path)
	shading = scene.display.shading
	shading.light = PREVIEW_LIGHT_TYPE
	shading.color_type = PREVIEW_COLOR_TYPE
	shading.background_type = PREVIEW_BACKGROUND_TYPE
	shading.show_shadows = shading.show_cavity = True
	shading.cavity_type = PREVIEW_CAVITY_TYPE
	scene.world = blender.data.worlds.new(PREVIEW_WORLD_NAME)
	scene.world.color = PREVIEW_BACKGROUND_COLOR
	blender.ops.render.render(write_still=True)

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
		if plan.get(PLAN_PREVIEWS_FIELD):
			preview = (planPath.parent / variant[VARIANT_FILENAME_FIELD]).with_suffix(PREVIEW_SUFFIX)
			try:
				renderPreview(blender, model, preview)
			except (RuntimeError, OSError) as error:
				print(lookupWorkerText(WorkerText.PREVIEW_FAILED, preview.name, str(error)), flush=True)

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