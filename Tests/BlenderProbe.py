import json
import sys
from pathlib import Path
from typing import Any

COORDINATE_PRECISION = 4
MESH_TYPE = 'MESH'

def describeModel(model: Any) -> dict[str, object]:
	mesh = model.data
	mesh.calc_loop_triangles()
	return {
		'vertices': sorted({tuple(round(value, COORDINATE_PRECISION) for value in model.matrix_world @ vertex.co)
			for vertex in mesh.vertices}),
		'origin': [round(value, COORDINATE_PRECISION) for value in model.matrix_world.translation],
		'triangles': len(mesh.loop_triangles),
		'materials': sorted(material.name for material in mesh.materials),
	}

def inspectModels(planPath: Path, resultPath: Path) -> None:
	from Blender.BlenderMesh import loadBlender
	from Core.RecipeCatalog import RECIPES
	from Core.RecipeContract import DEFAULT_POLYGON_TARGET, validateParameters
	blender = loadBlender()
	plan = json.loads(planPath.read_text(encoding='utf-8'))
	results: list[dict[str, object]] = []
	for sample in plan:
		blender.ops.wm.read_factory_settings(use_empty=True)
		recipe = RECIPES[sample['recipe']]
		model = recipe.build(validateParameters(recipe.spec, sample['parameters']), sample['seed'], sample.get('polygonTarget', DEFAULT_POLYGON_TARGET))
		repaired = model.data.validate()
		built = describeModel(model)
		blender.ops.wm.read_factory_settings(use_empty=True)
		blender.ops.import_scene.fbx(filepath=sample['asset'])
		imported, = [model for model in blender.context.scene.objects if model.type == MESH_TYPE]
		results.append({'built': built, 'repaired': repaired, 'imported': describeModel(imported)})
	resultPath.write_text(json.dumps(results), encoding='utf-8')

def main() -> None:
	sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
	from Blender.BlenderWorker import SCRIPT_ARGUMENT_SEPARATOR
	plannedPath, outputPath = (Path(path) for path in sys.argv[sys.argv.index(SCRIPT_ARGUMENT_SEPARATOR) + 1:])
	inspectModels(plannedPath, outputPath)

if __name__ == '__main__':
	main()