from collections.abc import Sequence
from dataclasses import dataclass
from importlib import import_module
from math import cos, sin, tau
from typing import Any, TypeAlias

BLENDER_MODULE_NAME = 'bpy'
vertexCoordinates: TypeAlias = tuple[float, float, float]
rgbaColor: TypeAlias = tuple[float, float, float, float]


@dataclass(frozen=True)
class MeshPart:
	vertices: list[vertexCoordinates]
	faces: list[tuple[int, ...]]
	material: str
	color: rgbaColor

def loadBlender() -> Any:
	return import_module(BLENDER_MODULE_NAME)

def createRing(center: vertexCoordinates, radii: Sequence[float], phase: float, stretch: float = 1.0) -> list[vertexCoordinates]:
	centerX, centerY, centerZ = center
	angles = [phase + tau * index / len(radii) for index in range(len(radii))]
	return [(centerX + radius * cos(angle), centerY + radius * sin(angle) * stretch, centerZ)
		for radius, angle in zip(radii, angles, strict=True)]

def createRadialPart(rings: Sequence[Sequence[vertexCoordinates]], material: str, color: rgbaColor, *, tip: vertexCoordinates | None = None,
		triangulate: bool = False) -> MeshPart:
	sides = len(rings[0])
	vertices = [vertex for ring in rings for vertex in ring]
	faces: list[tuple[int, ...]] = [tuple(reversed(range(sides)))]
	for start in range(0, len(vertices) - sides, sides):
		for index in range(sides):
			current = start + index
			following = start + (index + 1) % sides
			if triangulate:
				faces.extend(((current, following, following + sides), (current, following + sides, current + sides)))
			else:
				faces.append((current, following, following + sides, current + sides))
	top = len(vertices) - sides
	if tip is None:
		faces.append(tuple(range(top, len(vertices))))
	else:
		faces.extend((top + index, top + (index + 1) % sides, len(vertices)) for index in range(sides))
		vertices.append(tip)
	return MeshPart(vertices, faces, material, color)

def createSurfacePart(vertices: Sequence[vertexCoordinates], faces: Sequence[tuple[int, ...]], material: str, color: rgbaColor) -> MeshPart:
	lookup = {index: local for local, index in enumerate(dict.fromkeys(index for face in faces for index in face))}
	return MeshPart([vertices[index] for index in lookup], [tuple(lookup[index] for index in face) for face in faces], material, color)

def createMesh(name: str, parts: Sequence[MeshPart]) -> Any:
	blender = loadBlender()
	mesh = blender.data.meshes.new(name)
	vertices: list[vertexCoordinates] = []
	faces: list[tuple[int, ...]] = []
	materialIndices: list[int] = []
	for part in parts:
		material = blender.data.materials.get(part.material)
		if material is None:
			material = blender.data.materials.new(part.material)
			material.diffuse_color = part.color
		materialIndex = mesh.materials.find(part.material)
		if materialIndex < 0:
			materialIndex = len(mesh.materials)
			mesh.materials.append(material)
		faces.extend(tuple(vertex + len(vertices) for vertex in face) for face in part.faces)
		vertices.extend(part.vertices)
		materialIndices.extend([materialIndex] * len(part.faces))
	mesh.from_pydata(vertices, [], faces)
	for polygon, materialIndex in zip(mesh.polygons, materialIndices, strict=True):
		polygon.material_index = materialIndex
	mesh.update()
	model = blender.data.objects.new(name, mesh)
	blender.context.scene.collection.objects.link(model)
	return model