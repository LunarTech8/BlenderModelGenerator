from collections.abc import Mapping
from enum import Enum, auto
from math import cos, sqrt, tau
from random import Random
from typing import Any
from Blender.BlenderMesh import createMesh, createRadialPart, createRing
from Core.RecipeContract import MAX_POLYGON_TARGET, MIN_POLYGON_TARGET, Parameter, RecipeSpec, recipeValue

RECIPE_ID = 'rock'
MODEL_NAME = 'Rock'
HEIGHT = 'height'
DIAMETER = 'diameter'
STONE_MATERIAL = 'Stone'
TRIANGLES_PER_RING_SIDE = 2
BASE_CAP_TRIANGLE_OFFSET = 2
MIN_RING_COUNT = 2

# Configurables:
DEFAULT_HEIGHT = 0.8
DEFAULT_DIAMETER = 1.4
MIN_SIZE = 0.1
MAX_HEIGHT = 8.0
MAX_DIAMETER = 12.0
EXTRA_RING_RANGE = (5, 9)
RADIAL_WAVES = ((2, 0.13), (3, 0.09), (5, 0.05))
SIDE_STRETCH_RANGE = (0.58, 1.0)
SHOULDER_HEIGHT_RANGE = (0.26, 0.66)
BASE_RADIUS_RANGE = (0.58, 0.88)
TOP_RADIUS_RANGE = (0.22, 0.74)
LEAN_RANGE = (-0.26, 0.26)
STRATUM_SCALE_RANGE = (0.88, 1.08)
STRATUM_JITTER = 0.22
UPPER_RIM_HEIGHT_RANGE = (0.68, 0.84)
UPPER_RIM_JITTER = 0.08
SUMMIT_SHIFT_RANGE = (-0.09, 0.09)
STONE_RGBA = (0.42, 0.43, 0.41, 1.0)


# Data code:
class RockText(Enum):
	TITLE = auto()
	HEIGHT = auto()
	DIAMETER = auto()

def lookupRockText(key: RockText) -> str:
	match key:
		case RockText.TITLE:
			return 'Rock'
		case RockText.HEIGHT:
			return 'Height (m)'
		case RockText.DIAMETER:
			return 'Diameter (m)'

# Functional code:
def getSpec() -> RecipeSpec:
	return RecipeSpec(RECIPE_ID, lookupRockText(RockText.TITLE), {
		HEIGHT: Parameter(lookupRockText(RockText.HEIGHT), DEFAULT_HEIGHT, MIN_SIZE, MAX_HEIGHT),
		DIAMETER: Parameter(lookupRockText(RockText.DIAMETER), DEFAULT_DIAMETER, MIN_SIZE, MAX_DIAMETER),
	})

def build(parameters: Mapping[str, recipeValue], seed: int, polygonTarget: int) -> Any:
	random = Random(seed)
	height = float(parameters[HEIGHT])
	radius = float(parameters[DIAMETER]) / 2
	budget = sqrt((polygonTarget - MIN_POLYGON_TARGET) / (MAX_POLYGON_TARGET - MIN_POLYGON_TARGET))
	ringCount = MIN_RING_COUNT + round(budget * random.randint(*EXTRA_RING_RANGE))
	sides = (polygonTarget + BASE_CAP_TRIANGLE_OFFSET) // (TRIANGLES_PER_RING_SIDE * ringCount)
	phase = random.uniform(0, tau)
	stretch = random.uniform(*SIDE_STRETCH_RANGE)
	shoulder = random.uniform(*SHOULDER_HEIGHT_RANGE)
	baseScale = random.uniform(*BASE_RADIUS_RANGE)
	topScale = random.uniform(*TOP_RADIUS_RANGE)
	leanX, leanY = (radius * random.uniform(*LEAN_RANGE) for axis in range(2))
	upperRim = random.uniform(*UPPER_RIM_HEIGHT_RANGE)
	summitX, summitY = (radius * random.uniform(*SUMMIT_SHIFT_RANGE) for axis in range(2))
	waves = [(frequency, amplitude, random.uniform(0, tau)) for frequency, amplitude in RADIAL_WAVES]
	radii = [radius * (1 + sum(amplitude * cos(tau * corner * frequency / sides + offset) for frequency, amplitude, offset in waves))
		for corner in range(sides)]
	rings = [createRing((0, 0, 0), [size * baseScale for size in radii], phase, stretch)]
	intervals = ringCount - 1
	for index in range(1, ringCount):
		jitter = UPPER_RIM_JITTER if index == intervals else STRATUM_JITTER
		level = upperRim * (index + random.uniform(-jitter, jitter)) / intervals
		scale = baseScale + (1 - baseScale) * level / shoulder if level < shoulder else 1 + (topScale - 1) * (level - shoulder) / (1 - shoulder)
		ring = createRing((level * leanX, level * leanY, height * level),
			[size * scale * random.uniform(*STRATUM_SCALE_RANGE) for size in radii], phase, stretch)
		relief = upperRim * height * jitter / intervals
		rings.append([(coordX, coordY, coordZ + random.uniform(-relief, relief)) for coordX, coordY, coordZ in ring])
	return createMesh(MODEL_NAME, [createRadialPart(rings, STONE_MATERIAL, STONE_RGBA,
		tip=(upperRim * leanX + summitX, upperRim * leanY + summitY, height), triangulate=True)])