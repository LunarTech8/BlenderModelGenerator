from collections.abc import Mapping
from enum import Enum, auto
from math import tau
from random import Random
from typing import Any
from Blender.BlenderMesh import createMesh, createRadialPart, createRing
from Core.RecipeContract import Parameter, RecipeSpec

RECIPE_ID = 'tree'
MODEL_NAME = 'Tree'
HEIGHT = 'height'
CROWN_WIDTH = 'crownWidth'
BARK_MATERIAL = 'Bark'
LOWER_NEEDLE_MATERIAL = 'LowerNeedles'
UPPER_NEEDLE_MATERIAL = 'UpperNeedles'
TRUNK_TRIANGLES_PER_SIDE = 4
CONE_TRIANGLES_PER_SIDE = 2
MIN_RADIAL_SIDES = 3

# Configurables:
DEFAULT_HEIGHT = 4.0
DEFAULT_CROWN_WIDTH = 2.2
HEIGHT_RANGE = (0.5, 24.0)
CROWN_WIDTH_RANGE = (0.3, 10.0)
TRUNK_RADIUS_FRACTION = 0.12
TRUNK_HEIGHT_FRACTION = 0.63
TRUNK_TAPER = 0.45
CROWN_RADIUS_VARIATION = (0.88, 1.12)
LEAN_RANGE = (-0.14, 0.14)
BARK_RGBA = (0.29, 0.17, 0.09, 1.0)
LOWER_NEEDLE_RGBA = (0.12, 0.29, 0.15, 1.0)
UPPER_NEEDLE_RGBA = (0.22, 0.43, 0.19, 1.0)
CROWN_TIERS = (
	(0.27, 0.68, 1.0, LOWER_NEEDLE_MATERIAL, LOWER_NEEDLE_RGBA),
	(0.48, 0.85, 0.78, UPPER_NEEDLE_MATERIAL, UPPER_NEEDLE_RGBA),
	(0.68, 1.0, 0.52, UPPER_NEEDLE_MATERIAL, UPPER_NEEDLE_RGBA),
)


# Data code:
class TreeText(Enum):
	TITLE = auto()
	HEIGHT = auto()
	CROWN_WIDTH = auto()

def lookupTreeText(key: TreeText) -> str:
	match key:
		case TreeText.TITLE:
			return 'Tree'
		case TreeText.HEIGHT:
			return 'Height (m)'
		case TreeText.CROWN_WIDTH:
			return 'Crown width (m)'

# Functional code:
def getSpec() -> RecipeSpec:
	return RecipeSpec(RECIPE_ID, lookupTreeText(TreeText.TITLE), {
		HEIGHT: Parameter(lookupTreeText(TreeText.HEIGHT), DEFAULT_HEIGHT, *HEIGHT_RANGE),
		CROWN_WIDTH: Parameter(lookupTreeText(TreeText.CROWN_WIDTH), DEFAULT_CROWN_WIDTH, *CROWN_WIDTH_RANGE),
	})

def build(parameters: Mapping[str, float], seed: int, polygonTarget: int) -> Any:
	random = Random(seed)
	height = parameters[HEIGHT]
	crownRadius = parameters[CROWN_WIDTH] / 2
	trunkRadius = crownRadius * TRUNK_RADIUS_FRACTION
	leanX = crownRadius * random.uniform(*LEAN_RANGE)
	leanY = crownRadius * random.uniform(*LEAN_RANGE)
	phase = random.uniform(0, tau)
	trianglesPerSide = TRUNK_TRIANGLES_PER_SIDE + len(CROWN_TIERS) * CONE_TRIANGLES_PER_SIDE
	sides = max(MIN_RADIAL_SIDES, round(polygonTarget / trianglesPerSide) + 1)
	trunkRings = [createRing((0, 0, 0), [trunkRadius] * sides, phase),
		createRing((leanX * TRUNK_HEIGHT_FRACTION, leanY * TRUNK_HEIGHT_FRACTION, height * TRUNK_HEIGHT_FRACTION),
			[trunkRadius * TRUNK_TAPER] * sides, phase)]
	parts = [createRadialPart(trunkRings, BARK_MATERIAL, BARK_RGBA)]
	for base, peak, width, material, color in CROWN_TIERS:
		ring = createRing((leanX * base, leanY * base, height * base),
			[crownRadius * width * random.uniform(*CROWN_RADIUS_VARIATION) for corner in range(sides)], random.uniform(0, tau))
		parts.append(createRadialPart([ring], material, color, tip=(leanX * peak, leanY * peak, height * peak)))
	return createMesh(MODEL_NAME, parts)