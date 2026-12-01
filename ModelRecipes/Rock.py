from collections.abc import Mapping
from enum import Enum, auto
from math import tau
from random import Random
from typing import Any
from Blender.BlenderMesh import createMesh, createRadialPart, createRing
from Core.RecipeContract import Parameter, RecipeSpec

RECIPE_ID = 'rock'
MODEL_NAME = 'Rock'
HEIGHT = 'height'
DIAMETER = 'diameter'
STONE_MATERIAL = 'Stone'
TRIANGLES_PER_SIDE = 6
CAP_TRIANGLE_OFFSET = 4

# Configurables:
DEFAULT_HEIGHT = 0.8
DEFAULT_DIAMETER = 1.4
MIN_SIZE = 0.1
MAX_HEIGHT = 8.0
MAX_DIAMETER = 12.0
RADIAL_VARIATION = (0.79, 1.12)
SIDE_STRETCH_RANGE = (0.68, 0.97)
MID_SHIFT = (-0.19, 0.19)
TOP_SHIFT = (-0.25, 0.25)
MID_HEIGHT_RANGE = (0.37, 0.58)
BASE_RADIUS_SCALE = 0.75
TOP_RADIUS_RANGE = (0.37, 0.59)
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

def build(parameters: Mapping[str, float], seed: int, polygonTarget: int) -> Any:
	random = Random(seed)
	height = parameters[HEIGHT]
	radius = parameters[DIAMETER] / 2
	phase = random.uniform(0, tau)
	stretch = random.uniform(*SIDE_STRETCH_RANGE)
	sides = round((polygonTarget + CAP_TRIANGLE_OFFSET) / TRIANGLES_PER_SIDE)
	radii = [radius * random.uniform(*RADIAL_VARIATION) for corner in range(sides)]
	rings = [
		createRing((0, 0, 0), [size * BASE_RADIUS_SCALE for size in radii], phase, stretch),
		createRing((radius * random.uniform(*MID_SHIFT), radius * random.uniform(*MID_SHIFT), height * random.uniform(*MID_HEIGHT_RANGE)),
			radii, phase, stretch),
		createRing((radius * random.uniform(*TOP_SHIFT), radius * random.uniform(*TOP_SHIFT), height),
			[size * random.uniform(*TOP_RADIUS_RANGE) for size in radii], phase, stretch),
	]
	return createMesh(MODEL_NAME, [createRadialPart(rings, STONE_MATERIAL, STONE_RGBA, triangulate=True)])