from collections.abc import Mapping
from enum import Enum, auto
from math import sin, sqrt, tau
from random import Random
from typing import Any
from Blender.BlenderMesh import MeshPart, createMesh, createRadialPart, createRing, createSurfacePart, rgbaColor
from Core.RecipeContract import Parameter, RecipeSpec, recipeValue

RECIPE_ID = 'flag'
MODEL_NAME = 'Flag'
HEIGHT = 'height'
WIDTH = 'width'
WOOD = ('StandardWood', (0.19, 0.115, 0.065, 1.0))
BRASS = ('StandardBrass', (0.64, 0.42, 0.16, 1.0))
IVORY = ('BannerIvory', (0.82, 0.73, 0.49, 1.0))
TRIANGLES_PER_CLOTH_CELL = 4
MIN_RADIAL_SIDES = 3

# Configurables:
MAST_RADIUS_FRACTION = 0.047
MAST_WOOD_TOP_FRACTION = 0.95
MAST_TAPER = 0.73
CROSSBAR_RADIUS_FRACTION = 0.64
CROSSBAR_SPAN_FRACTION = 0.59
FINIAL_PROFILE = ((0.937, 0.97), (0.968, 1.36))
COLLAR_RADIUS_SCALE = 1.27
COLLAR_LEVELS = (0.03, 0.098)
CLOTH_GRID_WIDTH_FACTOR = 0.76
HEM_CURVATURE_OPTIONS = (-0.15, 0.2)
CLOTH_FOLD_TWIST = 0.48
CENTER_TRIM_HALF_WIDTH = 0.9
DEFAULT_HEIGHT = 3.0
DEFAULT_WIDTH = 1.05
HEIGHT_RANGE = (0.5, 10.0)
WIDTH_RANGE = (0.15, 4.0)
FINIAL_BUDGET = 80
COLLAR_BUDGET = 148
PATTERN_COLUMNS = 5
MAST_SIDE_STEP = 96
CROSSBAR_HEIGHT = 0.89
CLOTH_LENGTH = 0.50
CLOTH_SWAY_RANGE = (0.055, 0.12)
CLOTH_SWAY_LENGTHS = 1.35
CLOTH_THICKNESS = 0.008
CLOTH_COLORS: tuple[tuple[str, rgbaColor], ...] = (('BannerCrimson', (0.57, 0.072, 0.093, 1.0)),
	('BannerBlue', (0.073, 0.26, 0.45, 1.0)), ('BannerGreen', (0.12, 0.37, 0.22, 1.0)))


# Data code:
class FlagText(Enum):
	TITLE = auto()
	HEIGHT = auto()
	WIDTH = auto()

def lookupFlagText(key: FlagText) -> str:
	match key:
		case FlagText.TITLE:
			return 'Flag'
		case FlagText.HEIGHT:
			return 'Height (m)'
		case FlagText.WIDTH:
			return 'Banner width (m)'


# Functional code:
def getSpec() -> RecipeSpec:
	return RecipeSpec(RECIPE_ID, lookupFlagText(FlagText.TITLE), {
		HEIGHT: Parameter(lookupFlagText(FlagText.HEIGHT), DEFAULT_HEIGHT, *HEIGHT_RANGE),
		WIDTH: Parameter(lookupFlagText(FlagText.WIDTH), DEFAULT_WIDTH, *WIDTH_RANGE),
	})

def makeMast(height: float, width: float, sideCount: int, target: int) -> list[MeshPart]:
	radius = min(height, width) * MAST_RADIUS_FRACTION
	woodTop = height * MAST_WOOD_TOP_FRACTION if target >= FINIAL_BUDGET else height
	crossbarRadius = radius * CROSSBAR_RADIUS_FRACTION
	crossbarSpan = width * CROSSBAR_SPAN_FRACTION
	crossbarSides = max(MIN_RADIAL_SIDES, sideCount - 1)
	parts = [createRadialPart([createRing((0, 0, level), [radius * taper] * sideCount, 0) for level, taper in ((0, 1.0), (woodTop, MAST_TAPER))], *WOOD),
		createRadialPart([[(coordZ, coordX, coordY) for coordX, coordY, coordZ in createRing((0, height * CROSSBAR_HEIGHT, endpoint),
			[crossbarRadius] * crossbarSides, 0)] for endpoint in (-crossbarSpan, crossbarSpan)], *WOOD)]
	if target >= FINIAL_BUDGET:
		parts.append(createRadialPart([createRing((0, 0, height * level), [radius * scale] * sideCount, 0)
			for level, scale in FINIAL_PROFILE], *BRASS, tip=(0, 0, height)))
	if target >= COLLAR_BUDGET:
		parts.append(createRadialPart([createRing((0, 0, height * level), [radius * COLLAR_RADIUS_SCALE] * sideCount, 0)
			for level in COLLAR_LEVELS], *BRASS))
	return parts

def clothResolution(budget: int) -> tuple[int, int]:
	units = budget // TRIANGLES_PER_CLOTH_CELL
	columns = min((units - 1) // 2, max(1, round(sqrt(units) * CLOTH_GRID_WIDTH_FACTOR)))
	rows = (units - columns) // (columns + 1)
	return columns, rows

def makeCloth(random: Random, height: float, width: float, budget: int) -> list[MeshPart]:
	columns, rows = clothResolution(budget)
	stride = columns + 1
	surfaceSize = stride * (rows + 1)
	phase = random.uniform(0, tau)
	sway = random.uniform(*CLOTH_SWAY_RANGE) * min(height, width)
	hem = random.choice(HEM_CURVATURE_OPTIONS)
	color = random.choice(CLOTH_COLORS)
	thickness = CLOTH_THICKNESS * min(height, width)
	vertices = []
	for side in (1, -1):
		for row in range(rows + 1):
			down = row / rows
			for column in range(stride):
				across = column / columns
				fold = sway * down * sin(phase + tau * (CLOTH_SWAY_LENGTHS * across - CLOTH_FOLD_TWIST * down))
				drop = height * down * (CLOTH_LENGTH + hem * down * (0.5 - abs(across - 0.5)))
				vertices.append((width * (across - 0.5), fold + side * thickness / 2, CROSSBAR_HEIGHT * height - drop))
	faces: list[tuple[int, ...]] = []
	pattern: list[tuple[int, ...]] = []
	for row in range(rows):
		for column in range(columns):
			start = row * stride + column
			face = (start, start + 1, start + 1 + stride, start + stride)
			isTrim = columns >= PATTERN_COLUMNS and (row == 0 or row == rows - 1 or abs(column + 0.5 - columns / 2) < CENTER_TRIM_HALF_WIDTH)
			group = pattern if isTrim else faces
			group.extend((face, tuple(index + surfaceSize for index in reversed(face))))
	perimeter = [*range(stride), *(row * stride + columns for row in range(1, rows + 1)),
		*(rows * stride + column for column in reversed(range(columns))), *(row * stride for row in reversed(range(1, rows)))]
	faces.extend((following, current, current + surfaceSize, following + surfaceSize)
		for current, following in zip(perimeter, (*perimeter[1:], perimeter[0]), strict=True))
	parts = [createSurfacePart(vertices, faces, *color)]
	if pattern:
		parts.append(createSurfacePart(vertices, pattern, *IVORY))
	return parts

def build(parameters: Mapping[str, recipeValue], seed: int, polygonTarget: int) -> Any:
	height = float(parameters[HEIGHT])
	width = float(parameters[WIDTH])
	parts = makeMast(height, width, MIN_RADIAL_SIDES + polygonTarget // MAST_SIDE_STEP, polygonTarget)
	budget = polygonTarget - sum(len(face) - 2 for part in parts for face in part.faces)
	return createMesh(MODEL_NAME, [*parts, *makeCloth(Random(seed), height, width, budget)])