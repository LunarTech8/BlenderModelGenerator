from collections.abc import Mapping, Sequence
from enum import Enum, auto
from math import cos, sin, tau
from random import Random
from typing import Any
from Blender.BlenderMesh import MeshPart, createMesh, createRadialPart, createRing, rgbaColor, vertexCoordinates
from Core.RecipeContract import Parameter, RecipeSpec, recipeValue

RECIPE_ID = 'shrub'
MODEL_NAME = 'Shrub'
HEIGHT = 'height'
WIDTH = 'width'
TRIANGLES_PER_RING_SIDE = 2
POINTED_CAP_OFFSET = 2

# Configurables:
CLUSTER_COUNT_VARIANTS = 2
CLUSTER_STRETCH_RANGE = (0.73, 1.0)
CLUSTER_RADIUS_RANGE = (0.81, 1.19)
TIP_LEAN_RANGE = (-0.2, 0.2)
CENTRAL_CLUSTER_RADIUS_SCALE = 0.69
CLUSTER_ANGLE_JITTER_RANGE = (-0.23, 0.23)
CLUSTER_REACH_RANGE = (0.38, 0.64)
CLUSTER_START_HEIGHT_RANGE = (0.0, 0.16)
CLUSTER_PEAK_HEIGHT_RANGE = (0.41, 0.86)
OUTER_CLUSTER_RADIUS_RANGE = (0.35, 0.56)
DEFAULT_HEIGHT = 0.85
DEFAULT_WIDTH = 1.65
HEIGHT_RANGE = (0.15, 4.0)
WIDTH_RANGE = (0.2, 6.0)
CLUSTER_BUDGET_STEP = 55
SHOULDER_BUDGET = 92
FULL_PROFILE_BUDGET = 252
PROFILE = ((0.0, 0.56), (0.32, 1.0), (0.59, 0.89), (0.82, 0.59))
FOLIAGE: tuple[tuple[str, rgbaColor], ...] = (('ShrubShade', (0.13, 0.28, 0.075, 1.0)),
	('ShrubLeaves', (0.24, 0.41, 0.115, 1.0)), ('ShrubTips', (0.37, 0.49, 0.155, 1.0)))
CENTRAL_FOLIAGE = FOLIAGE[1]


# Data code:
class ShrubText(Enum):
	TITLE = auto()
	HEIGHT = auto()
	WIDTH = auto()

def lookupShrubText(key: ShrubText) -> str:
	match key:
		case ShrubText.TITLE:
			return 'Shrub'
		case ShrubText.HEIGHT:
			return 'Height (m)'
		case ShrubText.WIDTH:
			return 'Width (m)'


# Functional code:
def getSpec() -> RecipeSpec:
	return RecipeSpec(RECIPE_ID, lookupShrubText(ShrubText.TITLE), {
		HEIGHT: Parameter(lookupShrubText(ShrubText.HEIGHT), DEFAULT_HEIGHT, *HEIGHT_RANGE),
		WIDTH: Parameter(lookupShrubText(ShrubText.WIDTH), DEFAULT_WIDTH, *WIDTH_RANGE),
	})

def makeCluster(random: Random, center: vertexCoordinates, peak: float, width: float, sides: int,
		profile: Sequence[tuple[float, float]], style: tuple[str, rgbaColor]) -> MeshPart:
	centerX, centerY, base = center
	phase = random.uniform(0, tau)
	stretch = random.uniform(*CLUSTER_STRETCH_RANGE)
	radii = [width * random.uniform(*CLUSTER_RADIUS_RANGE) for side in range(sides)]
	return createRadialPart([createRing((centerX, centerY, base + (peak - base) * level), [radius * scale for radius in radii], phase, stretch)
		for level, scale in profile], *style, tip=(centerX + width * random.uniform(*TIP_LEAN_RANGE), centerY, peak))

def build(parameters: Mapping[str, recipeValue], seed: int, polygonTarget: int) -> Any:
	random = Random(seed)
	height = float(parameters[HEIGHT])
	radius = float(parameters[WIDTH]) / 2
	clusters = 1 + polygonTarget // CLUSTER_BUDGET_STEP + random.randrange(CLUSTER_COUNT_VARIANTS)
	profile = PROFILE if polygonTarget >= FULL_PROFILE_BUDGET else PROFILE[:3:2] if polygonTarget < SHOULDER_BUDGET else PROFILE[:3]
	sides, extra = divmod((polygonTarget + clusters * POINTED_CAP_OFFSET) // (TRIANGLES_PER_RING_SIDE * len(profile)), clusters)
	parts = [makeCluster(random, (0.0, 0.0, 0.0), height, radius * (CENTRAL_CLUSTER_RADIUS_SCALE if clusters > 1 else 1.0),
		sides + (extra > 0), profile, CENTRAL_FOLIAGE)]
	phase = random.uniform(0, tau)
	for index in range(1, clusters):
		angle = phase + tau * (index + random.uniform(*CLUSTER_ANGLE_JITTER_RANGE)) / (clusters - 1)
		reach = radius * random.uniform(*CLUSTER_REACH_RANGE)
		parts.append(makeCluster(random, (reach * cos(angle), reach * sin(angle), height * random.uniform(*CLUSTER_START_HEIGHT_RANGE)),
			height * random.uniform(*CLUSTER_PEAK_HEIGHT_RANGE), radius * random.uniform(*OUTER_CLUSTER_RADIUS_RANGE), sides + (index < extra),
			profile, random.choice(FOLIAGE)))
	return createMesh(MODEL_NAME, parts)