from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum, StrEnum, auto
from math import hypot, sqrt
from random import Random
from typing import Any, TypeAlias
from Blender.BlenderMesh import MeshPart, createMesh, createRadialPart, createSurfacePart, rgbaColor, vertexCoordinates
from Core.RecipeContract import ChoiceParameter, Parameter, RecipeSpec, recipeValue

RECIPE_ID = 'house'
MODEL_NAME = 'House'
VARIANT = 'variant'
FLOORS = 'floors'
HEIGHT = 'height'
FORM = 'form'
GLASS_MATERIAL = ('HouseGlass', (0.062, 0.099, 0.107, 1.0))
DOOR_MATERIAL = ('HouseDoor', (0.19, 0.10, 0.046, 1.0))
CHIMNEY_MATERIAL = ('ChimneyStone', (0.24, 0.20, 0.17, 1.0))
materialStyle: TypeAlias = tuple[str, rgbaColor]
planPoint: TypeAlias = tuple[float, float]

# Configurables:
FOOTPRINT_DEPTH_RATIO_RANGE = (0.75, 0.97)
DOOR_FLOOR_WIDTH_FRACTION = 0.25
DOOR_FACADE_WIDTH_FRACTION = 0.13
DOOR_TRIM_HEIGHT_FRACTION = 0.76
DOOR_INSET_WIDTH_SCALE = 0.78
DOOR_INSET_HEIGHT_FRACTION = 0.68
FRONT_WINDOW_POSITIONS = (0.28, 0.72)
WINDOW_FACADE_WIDTH_FRACTION = 0.105
WINDOW_FLOOR_WIDTH_FRACTION = 0.22
WINDOW_SILL_LEVEL = 0.36
WINDOW_HEAD_LEVEL = 0.81
WINDOW_INSET_FRACTION = 0.22
BEAM_FACADE_WIDTH_FRACTION = 0.075
BEAM_STOREY_WIDTH_FRACTION = 0.095
BRACE_REACH_FRACTION = 0.32
DECORATION_STRIP_WIDTH_SCALE = 0.35
DECORATION_STRIP_LEVELS = (0.12, 0.28, 0.86)
ROOF_COURSE_WIDTH = 0.036
PATRICIAN_ROOF_SEAMS = 8
STANDARD_ROOF_SEAMS = 6
ROOF_JOINT_WIDTH = 0.012
ROOF_JOINT_LOWER_GAP = 0.037
ROOF_JOINT_UPPER_GAP = 0.003
ROOF_JOINT_STAGGER = 0.4
STOREY_PROJECTION_FRACTION = 0.065
STOREY_DETAIL_RESERVE = 12
STOREY_BAND_HEIGHT = 0.065
TRIANGLES_PER_WALL_STEP = 4
ROOF_VOLUME_BUDGET = 144
ROOF_OVERHANG_FRACTION = 0.065
ROOF_THICKNESS_FRACTION = 0.085
RIDGE_RISE_FRACTION = 0.065
RIDGE_WIDTH_FRACTION = 0.74
ROOF_COURSE_LIFT = 0.026
ROOF_COURSE_END_INSET = 0.025
PRIMARY_ROOF_COURSES = 2
CHIMNEY_SPAN_FRACTION = 0.48
CHIMNEY_DEPTH_FRACTION = 0.64
CHIMNEY_RADIUS_FRACTION = 0.091
CHIMNEY_BASE_DROP_FRACTION = 0.09
CHIMNEY_TOP_DROP_FRACTION = 0.12
DEFAULT_HEIGHT = 6.0
HEIGHT_RANGE = (2.0, 25.0)
DEFAULT_FLOORS = 2
FLOOR_RANGE = (1, 5)
FOOTPRINT_WIDTH_RANGE = (4.5, 6.5)
ROOF_FRACTION_RANGE = (0.31, 0.43)
DETAILED_ROOF_BUDGET = 38
CHIMNEY_BUDGET = 110
MULLION_BUDGET = 160
DECORATION_BUDGET = 96
ROOF_JOINT_BUDGET = 208
ROOF_COURSE_LEVELS = (0.18, 0.37, 0.56, 0.75, 0.89)
PANEL_OFFSET = 0.012


# Data code:
class HouseVariant(StrEnum):
	PEASANT = auto()
	ARTISAN = auto()
	PATRICIAN = auto()


class HouseForm(StrEnum):
	U_SHAPED = 'u'
	T_SHAPED = 't'
	SQUARE = auto()
	L_SHAPED = 'l'


class HouseText(Enum):
	TITLE = auto()
	VARIANT = auto()
	FLOORS = auto()
	HEIGHT = auto()
	FORM = auto()

def lookupHouseText(key: HouseText) -> str:
	match key:
		case HouseText.TITLE:
			return 'House'
		case HouseText.VARIANT:
			return 'Variant'
		case HouseText.FLOORS:
			return 'Floors'
		case HouseText.HEIGHT:
			return 'Height (m)'
		case HouseText.FORM:
			return 'Form'

def lookupHouseVariantText(variant: HouseVariant) -> str:
	match variant:
		case HouseVariant.PEASANT:
			return 'Peasant'
		case HouseVariant.ARTISAN:
			return 'Artisan'
		case HouseVariant.PATRICIAN:
			return 'Patrician'

def lookupHouseFormText(form: HouseForm) -> str:
	match form:
		case HouseForm.U_SHAPED:
			return 'U'
		case HouseForm.T_SHAPED:
			return 'T'
		case HouseForm.SQUARE:
			return 'Square'
		case HouseForm.L_SHAPED:
			return 'L'


@dataclass(frozen=True)
class HousePalette:
	wall: materialStyle
	roof: materialStyle
	trim: materialStyle
	roofTrim: materialStyle

def getPalette(variant: HouseVariant) -> HousePalette:
	match variant:
		case HouseVariant.PEASANT:
			return HousePalette(('WoodenWalls', (0.36, 0.21, 0.102, 1.0)), ('StrawRoof', (0.58, 0.43, 0.18, 1.0)),
				('WoodenTrim', (0.20, 0.122, 0.061, 1.0)), ('StrawCourses', (0.48, 0.33, 0.13, 1.0)))
		case HouseVariant.ARTISAN:
			return HousePalette(('PlasterWalls', (0.76, 0.67, 0.48, 1.0)), ('SlateRoof', (0.17, 0.22, 0.245, 1.0)),
				('TimberFraming', (0.22, 0.11, 0.057, 1.0)), ('SlateCourses', (0.114, 0.16, 0.188, 1.0)))
		case HouseVariant.PATRICIAN:
			return HousePalette(('StoneWalls', (0.51, 0.49, 0.44, 1.0)), ('BrickRoof', (0.55, 0.19, 0.115, 1.0)),
				('DressedStone', (0.68, 0.63, 0.54, 1.0)), ('BrickCourses', (0.42, 0.127, 0.073, 1.0)))


@dataclass(frozen=True)
class HousePlan:
	outline: tuple[planPoint, ...]
	ridge: tuple[planPoint, ...]
	edgeRidges: tuple[tuple[int, ...], ...]

def getPlan(form: HouseForm) -> HousePlan:
	match form:
		case HouseForm.SQUARE:
			return HousePlan(((-1, -1), (1, -1), (1, 1), (-1, 1)), ((1, 0), (-1, 0)), ((0, 1), (0,), (1, 0), (1,)))
		case HouseForm.L_SHAPED:
			return HousePlan(((-1, -1), (1, -1), (1, 0), (0, 0), (0, 1), (-1, 1)),
				((1, -0.5), (-0.5, -0.5), (-0.5, 1)), ((0, 1), (0,), (1, 0), (2, 1), (2,), (1, 2)))
		case HouseForm.T_SHAPED:
			return HousePlan(((-1, -1), (1, -1), (1, 0), (0.36, 0), (0.36, 1), (-0.36, 1), (-0.36, 0), (-1, 0)),
				((1, -0.5), (0, -0.5), (-1, -0.5), (0, 1)), ((0, 1, 2), (0,), (1, 0), (3, 1), (3,), (1, 3), (2, 1), (2,)))
		case HouseForm.U_SHAPED:
			return HousePlan(((-1, -1), (1, -1), (1, 1), (0.38, 1), (0.38, 0), (-0.38, 0), (-0.38, 1), (-1, 1)),
				((0.69, -0.5), (0.69, 1), (-0.69, 1), (-0.69, -0.5)), ((0, 3), (1, 0), (1,), (0, 1), (3, 0), (2, 3), (2,), (3, 2)))


# Functional code:
def getSpec() -> RecipeSpec:
	return RecipeSpec(RECIPE_ID, lookupHouseText(HouseText.TITLE), {
		VARIANT: ChoiceParameter(lookupHouseText(HouseText.VARIANT), HouseVariant.PEASANT.value,
			{variant.value: lookupHouseVariantText(variant) for variant in HouseVariant}),
		FLOORS: Parameter(lookupHouseText(HouseText.FLOORS), DEFAULT_FLOORS, *FLOOR_RANGE, whole=True),
		HEIGHT: Parameter(lookupHouseText(HouseText.HEIGHT), DEFAULT_HEIGHT, *HEIGHT_RANGE),
		FORM: ChoiceParameter(lookupHouseText(HouseText.FORM), HouseForm.SQUARE.value, {form.value: lookupHouseFormText(form) for form in HouseForm}),
	})

def getOutward(start: planPoint, end: planPoint) -> planPoint:
	deltaX, deltaY = end[0] - start[0], end[1] - start[1]
	length = hypot(deltaX, deltaY)
	return deltaY / length, -deltaX / length

def offsetOutline(outline: Sequence[planPoint], distance: float) -> list[planPoint]:
	result: list[planPoint] = []
	for index, point in enumerate(outline):
		beforeX, beforeY = getOutward(outline[index - 1], point)
		afterX, afterY = getOutward(point, outline[(index + 1) % len(outline)])
		result.append((point[0] + distance * (beforeX + afterX), point[1] + distance * (beforeY + afterY)))
	return result

def makeSteppedWalls(vertices: list[vertexCoordinates], storeys: Sequence[Sequence[planPoint]], eaves: float) -> list[tuple[int, ...]]:
	sides = len(storeys[0])
	walls = [tuple(reversed(range(sides)))]
	lower = 0
	for index, outline in enumerate(storeys):
		last = index == len(storeys) - 1
		level = eaves * (index + 1) / len(storeys)
		upper = sides if last else len(vertices)
		if not last:
			vertices.extend((*point, level) for point in outline)
		walls.extend((lower + side, lower + (side + 1) % sides, upper + (side + 1) % sides, upper + side) for side in range(sides))
		if not last:
			lower = len(vertices)
			vertices.extend((*point, level) for point in storeys[index + 1])
			walls.extend((upper + side, upper + (side + 1) % sides, lower + (side + 1) % sides, lower + side) for side in range(sides))
	return walls

def makeRidgeCap(start: vertexCoordinates, end: vertexCoordinates, rise: float, style: materialStyle) -> MeshPart:
	normalX, normalY = getOutward(start[:2], end[:2])
	width = rise * RIDGE_WIDTH_FRACTION
	return createRadialPart([[(coordX - normalX * width, coordY - normalY * width, coordZ - rise), (coordX, coordY, coordZ + rise),
		(coordX + normalX * width, coordY + normalY * width, coordZ - rise)] for coordX, coordY, coordZ in (start, end)], *style)

def makeRoofVolume(vertices: Sequence[vertexCoordinates], roof: Sequence[tuple[int, ...]], plan: HousePlan, outline: Sequence[planPoint],
		ridgeStart: int, rise: float, palette: HousePalette) -> tuple[list[MeshPart], list[list[vertexCoordinates]], list[vertexCoordinates]]:
	sides = len(outline)
	overhang = min(max(abs(coordX) for coordX, coordY in outline), max(abs(coordY) for coordX, coordY in outline)) * ROOF_OVERHANG_FRACTION
	thickness = rise * ROOF_THICKNESS_FRACTION
	capRise = rise * RIDGE_RISE_FRACTION
	outer = offsetOutline(outline, overhang)
	ridgePoints = [point[:2] for point in vertices[ridgeStart:]]
	for index, ridge in enumerate(plan.edgeRidges):
		if len(ridge) == 1:
			normalX, normalY = getOutward(outline[index], outline[(index + 1) % sides])
			coordX, coordY = ridgePoints[ridge[0]]
			ridgePoints[ridge[0]] = (coordX + normalX * overhang, coordY + normalY * overhang)
	wallVertices = [*vertices[:ridgeStart], *((coordX, coordY, coordZ - thickness - capRise) for coordX, coordY, coordZ in vertices[ridgeStart:])]
	upper = list(wallVertices)
	for index, point in enumerate(outer, start=sides):
		upper[index] = (*point, wallVertices[index][2] + thickness)
	for index, point in enumerate(ridgePoints, start=ridgeStart):
		upper[index] = (*point, wallVertices[index][2] + thickness)
	edges = {(start, end) for face in roof for start, end in zip(face, (*face[1:], face[0]), strict=True)}
	boundary = sorted((start, end) for start, end in edges if (end, start) not in edges)
	trimVertices = [*upper, *((coordX, coordY, coordZ - thickness) for coordX, coordY, coordZ in upper), *wallVertices]
	offset = len(upper)
	trim = [(end, start, start + offset, end + offset) for start, end in boundary]
	trim.extend((start + 2 * offset, end + 2 * offset, end + offset, start + offset) for start, end in boundary)
	parts = [createSurfacePart(upper, roof, *palette.roof), createSurfacePart(trimVertices, trim, *palette.roofTrim)]
	parts.extend(makeRidgeCap(upper[start], upper[end], capRise, palette.roofTrim)
		for start, end in sorted(edges) if ridgeStart <= start < end and (end, start) in edges)
	return parts, [[upper[index] for index in face] for face in roof], wallVertices

def makeShell(form: HouseForm, plan: HousePlan, storeys: Sequence[Sequence[planPoint]], span: float, eaves: float, height: float, target: int,
		palette: HousePalette) -> tuple[list[MeshPart], list[list[vertexCoordinates]]]:
	outline = storeys[-1]
	sides = len(outline)
	vertices = [(*point, 0.0) for point in storeys[0]] + [(*point, eaves) for point in outline]
	walls = makeSteppedWalls(vertices, storeys, eaves)
	roof: list[tuple[int, ...]] = []
	if target < DETAILED_ROOF_BUDGET and form == HouseForm.U_SHAPED:
		right, left = len(vertices), len(vertices) + 1
		vertices.extend(((span, 0, height), (-span, 0, height)))
		for index in (4, 5):
			vertices[sides + index] = (*outline[index], height)
		walls[2] = (1, 2, sides + 2, right, sides + 1)
		walls[-1] = (7, 0, sides, left, sides + 7)
		roof = [(sides, sides + 1, right, sides + 4, sides + 5, left), (right, sides + 2, sides + 3, sides + 4),
			(sides + 5, sides + 6, sides + 7, left)]
	elif target < DETAILED_ROOF_BUDGET and form == HouseForm.T_SHAPED:
		for index in (2, 3, 6, 7):
			vertices[sides + index] = (*outline[index], height)
		roof = [tuple(sides + index for index in (0, 1, 2, 3, 6, 7)), tuple(sides + index for index in (3, 4, 5, 6))]
	else:
		ridgeStart = len(vertices)
		depth = -storeys[0][0][1]
		vertices.extend((coordX * span, coordY * depth, height) for coordX, coordY in plan.ridge)
		for index, ridge in enumerate(plan.edgeRidges):
			if len(ridge) == 1:
				pointIndex = ridgeStart + ridge[0]
				coordX, coordY, coordZ = vertices[pointIndex]
				if outline[index][0] == outline[(index + 1) % sides][0]:
					vertices[pointIndex] = (outline[index][0], coordY, coordZ)
				else:
					vertices[pointIndex] = (coordX, outline[index][1], coordZ)
			face = (sides + index, sides + (index + 1) % sides, *(ridgeStart + point for point in ridge))
			(walls if len(ridge) == 1 else roof).append(face)
		if target >= ROOF_VOLUME_BUDGET:
			roofParts, panels, wallVertices = makeRoofVolume(vertices, roof, plan, outline, ridgeStart, height - eaves, palette)
			cost = sum(len(face) - 2 for part in roofParts for face in part.faces) + sum(len(face) - 2 for face in walls)
			if cost + STOREY_DETAIL_RESERVE <= target:
				return [createSurfacePart(wallVertices, walls, *palette.wall), *roofParts], panels
	return [createSurfacePart(vertices, walls, *palette.wall), createSurfacePart(vertices, roof, *palette.roof)], [
		[vertices[index] for index in face] for face in roof]


@dataclass(frozen=True)
class Facade:
	start: planPoint
	end: planPoint

	@property
	def width(self) -> float:
		return hypot(self.end[0] - self.start[0], self.end[1] - self.start[1])

	def panel(self, corners: Sequence[planPoint], style: materialStyle, layer: int = 1) -> MeshPart:
		startX, startY = self.start
		alongX, alongY = (self.end[0] - startX) / self.width, (self.end[1] - startY) / self.width
		offset = PANEL_OFFSET * layer
		return MeshPart([(startX + distance * alongX + offset * alongY, startY + distance * alongY - offset * alongX, level)
			for distance, level in corners], [tuple(range(len(corners)))], *style)

	def rectangle(self, left: float, right: float, low: float, high: float, style: materialStyle, layer: int = 1) -> MeshPart:
		return self.panel(((left, low), (right, low), (right, high), (left, high)), style, layer)

def makeOpenings(storeys: Sequence[Sequence[Facade]], eaves: float, palette: HousePalette, target: int) -> list[list[MeshPart]]:
	floorHeight = eaves / len(storeys)
	front = storeys[0][0]
	center = front.width / 2
	doorHalf = min(floorHeight * DOOR_FLOOR_WIDTH_FRACTION, front.width * DOOR_FACADE_WIDTH_FRACTION)
	details = [[front.rectangle(center - doorHalf, center + doorHalf, 0, floorHeight * DOOR_TRIM_HEIGHT_FRACTION, palette.trim),
		front.rectangle(center - doorHalf * DOOR_INSET_WIDTH_SCALE, center + doorHalf * DOOR_INSET_WIDTH_SCALE, 0,
			floorHeight * DOOR_INSET_HEIGHT_FRACTION, DOOR_MATERIAL, layer=2)]]
	for index in range(len(storeys[0])):
		for floor, facades in enumerate(storeys):
			wall = facades[index]
			margins = FRONT_WINDOW_POSITIONS if index == 0 else (0.5,)
			half = min(wall.width * WINDOW_FACADE_WIDTH_FRACTION, floorHeight * WINDOW_FLOOR_WIDTH_FRACTION)
			bottom, top = (floor + WINDOW_SILL_LEVEL) * floorHeight, (floor + WINDOW_HEAD_LEVEL) * floorHeight
			inset = min(half, top - bottom) * WINDOW_INSET_FRACTION
			for margin in margins:
				mid = wall.width * margin
				window = [wall.rectangle(mid - half, mid + half, bottom, top, palette.trim),
					wall.rectangle(mid - half + inset, mid + half - inset, bottom + inset, top - inset, GLASS_MATERIAL, layer=2)]
				if target >= MULLION_BUDGET:
					window.append(wall.rectangle(mid - inset / 2, mid + inset / 2, bottom + inset, top - inset, palette.trim, layer=3))
				details.append(window)
	return details

def makeStoreyBands(storeys: Sequence[Sequence[Facade]], eaves: float, style: materialStyle) -> list[list[MeshPart]]:
	storey = eaves / len(storeys)
	return [[facades[0].rectangle(0, facades[0].width, floor * storey, (floor + STOREY_BAND_HEIGHT) * storey, style)]
		for floor, facades in enumerate(storeys) if floor > 0]

def makeTrim(storeys: Sequence[Sequence[Facade]], eaves: float, variant: HouseVariant, style: materialStyle) -> list[list[MeshPart]]:
	details: list[list[MeshPart]] = []
	storey = eaves / len(storeys)
	for index in range(len(storeys[0])):
		for floor, facades in enumerate(storeys):
			wall = facades[index]
			beam = min(wall.width * BEAM_FACADE_WIDTH_FRACTION, storey * BEAM_STOREY_WIDTH_FRACTION)
			low = floor * storey
			high = low + storey
			if variant == HouseVariant.ARTISAN:
				details.append([wall.rectangle(0.0, beam, low, high, style), wall.rectangle(wall.width - beam, wall.width, low, high, style),
					wall.panel(((beam, low + beam), (2 * beam, low + beam), (wall.width * BRACE_REACH_FRACTION, high - beam),
						(wall.width * BRACE_REACH_FRACTION - beam, high - beam)), style)])
			elif variant == HouseVariant.PATRICIAN:
				details.append([wall.rectangle(0, wall.width, low + beam, low + 2 * beam, style)])
			else:
				details.extend([wall.rectangle(0, wall.width, low + storey * level, low + storey * level + beam * DECORATION_STRIP_WIDTH_SCALE, style)]
					for level in DECORATION_STRIP_LEVELS)
			if variant == HouseVariant.ARTISAN:
				details.append([wall.rectangle(beam, wall.width - beam, high - beam, high, style)])
	return details

def makeRoofPatch(panel: Sequence[vertexCoordinates], left: float, right: float, low: float, high: float, style: materialStyle,
		raised: bool = False) -> MeshPart:
	near, far, ridgeFar, *ridge = panel
	ridgeNear = ridge[-1]
	corners: list[vertexCoordinates] = []
	for across, up in ((left, low), (right, low), (right, high), (left, high)):
		lowerX, lowerY, lowerZ = (start + (end - start) * across for start, end in zip(near, far, strict=True))
		upperX, upperY, upperZ = (start + (end - start) * across for start, end in zip(ridgeNear, ridgeFar, strict=True))
		corners.append((lowerX + (upperX - lowerX) * up, lowerY + (upperY - lowerY) * up, lowerZ + (upperZ - lowerZ) * up))
	if not raised:
		return MeshPart([(coordX, coordY, coordZ + PANEL_OFFSET) for coordX, coordY, coordZ in corners], [(0, 1, 2, 3)], *style)
	lift = (ridgeFar[2] - near[2]) * ROOF_COURSE_LIFT
	lowerLeft, lowerRight, upperRight, upperLeft = corners
	lip = [(coordX, coordY, coordZ + lift) for coordX, coordY, coordZ in (lowerLeft, lowerRight)]
	return MeshPart([lowerLeft, lowerRight, *lip, upperRight, upperLeft], [(2, 3, 4, 5), (0, 1, 3, 2), (1, 4, 3), (0, 2, 5)], *style)

def makeRoofCourses(panels: Sequence[Sequence[vertexCoordinates]], style: materialStyle) -> list[list[MeshPart]]:
	return [[makeRoofPatch(panel, ROOF_COURSE_END_INSET, 1 - ROOF_COURSE_END_INSET, level, level + ROOF_COURSE_WIDTH, style, raised=True)]
		for level in ROOF_COURSE_LEVELS for panel in panels]

def makeRoofJoints(panels: Sequence[Sequence[vertexCoordinates]], style: materialStyle, variant: HouseVariant) -> list[list[MeshPart]]:
	seams = PATRICIAN_ROOF_SEAMS if variant == HouseVariant.PATRICIAN else STANDARD_ROOF_SEAMS
	return [[makeRoofPatch(panel, across, across + ROOF_JOINT_WIDTH, low + ROOF_JOINT_LOWER_GAP, high - ROOF_JOINT_UPPER_GAP, style)]
		for row, (low, high) in enumerate(zip((0, *ROOF_COURSE_LEVELS), ROOF_COURSE_LEVELS))
		for across in ((index - ROOF_JOINT_STAGGER * (row % 2)) / seams for index in range(1, seams)) for panel in panels]

def makeChimney(span: float, depth: float, eaves: float, height: float) -> MeshPart:
	centerX, centerY = span * CHIMNEY_SPAN_FRACTION, -depth * CHIMNEY_DEPTH_FRACTION
	radius = min(span, depth) * CHIMNEY_RADIUS_FRACTION
	base = eaves - (height - eaves) * CHIMNEY_BASE_DROP_FRACTION
	top = height - (height - eaves) * CHIMNEY_TOP_DROP_FRACTION
	return createRadialPart([[(centerX - radius, centerY - radius, level), (centerX + radius, centerY - radius, level),
		(centerX + radius, centerY + radius, level), (centerX - radius, centerY + radius, level)] for level in (base, top)], *CHIMNEY_MATERIAL)

def build(parameters: Mapping[str, recipeValue], seed: int, polygonTarget: int) -> Any:
	random = Random(seed)
	variant = HouseVariant(parameters[VARIANT])
	form = HouseForm(parameters[FORM])
	floors = int(parameters[FLOORS])
	height = float(parameters[HEIGHT])
	palette = getPalette(variant)
	plan = getPlan(form)
	span = random.uniform(*FOOTPRINT_WIDTH_RANGE) / 2 * sqrt(floors)
	depth = span if form == HouseForm.SQUARE else span * random.uniform(*FOOTPRINT_DEPTH_RATIO_RANGE)
	eaves = height * (1 - random.uniform(*ROOF_FRACTION_RANGE) / sqrt(floors))
	outlines = [(coordX * span, coordY * depth) for coordX, coordY in plan.outline]
	storeyCost = DETAILED_ROOF_BUDGET + TRIANGLES_PER_WALL_STEP * len(outlines) * (floors - 1) + STOREY_DETAIL_RESERVE
	step = min(span, depth, eaves / floors) * STOREY_PROJECTION_FRACTION
	steps = [offsetOutline(outlines, floor * step) for floor in range(floors)] if polygonTarget >= storeyCost else [outlines]
	parts, roofPanels = makeShell(form, plan, steps, span, eaves, height, polygonTarget, palette)
	facades = [[Facade(start, end) for start, end in zip(outline, (*outline[1:], outline[0]), strict=True)] for outline in steps]
	if len(facades) == 1:
		facades *= floors
	openings = makeOpenings(facades, eaves, palette, polygonTarget)
	groups = [*openings[:1], *makeStoreyBands(facades, eaves, palette.trim)]
	trim = makeTrim(facades, eaves, variant, palette.trim) if variant == HouseVariant.ARTISAN or polygonTarget >= DECORATION_BUDGET else []
	primaryTrim = len(facades[0]) * 2 if variant == HouseVariant.ARTISAN else len(facades[0])
	if polygonTarget >= CHIMNEY_BUDGET:
		groups.append([makeChimney(span, depth, eaves, height)])
	frontOpenings = 1 + floors * len(FRONT_WINDOW_POSITIONS)
	groups.extend(openings[1:frontOpenings])
	primaryCourses = len(roofPanels) * PRIMARY_ROOF_COURSES
	if polygonTarget >= DECORATION_BUDGET:
		courses = makeRoofCourses(roofPanels, palette.roofTrim)
		groups.extend(courses[:primaryCourses])
	else:
		courses = []
	groups.extend(trim[:primaryTrim])
	groups.extend(openings[frontOpenings:])
	groups.extend(courses[primaryCourses:])
	groups.extend(trim[primaryTrim:])
	if polygonTarget >= ROOF_JOINT_BUDGET:
		groups.extend(makeRoofJoints(roofPanels, palette.roofTrim, variant))
	remaining = polygonTarget - sum(len(face) - 2 for part in parts for face in part.faces)
	for group in groups:
		cost = sum(len(face) - 2 for part in group for face in part.faces)
		if cost <= remaining:
			parts.extend(group)
			remaining -= cost
	return createMesh(MODEL_NAME, parts)