from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum, StrEnum, auto
from math import cos, sin, tau
from random import Random
from typing import Any
from Blender.BlenderMesh import MeshPart, createMesh, createRadialPart, createRing, rgbaColor, vertexCoordinates
from Core.RecipeContract import ChoiceParameter, Parameter, RecipeSpec, recipeValue

RECIPE_ID = 'tree'
MODEL_NAME = 'Tree'
HEIGHT = 'height'
CROWN_WIDTH = 'crownWidth'
SPECIES = 'species'
BARK_MATERIAL = 'Bark'
BIRCH_BARK_MATERIAL = 'BirchBark'
LOWER_NEEDLE_MATERIAL = 'LowerNeedles'
UPPER_NEEDLE_MATERIAL = 'UpperNeedles'
FOLIAGE_SUFFIX = 'Foliage'
APPLE_MATERIAL = 'AppleFruit'
MIN_RADIAL_SIDES = 3
TRIANGLES_PER_RING_SIDE = 2
POINTED_CAP_OFFSET = 2
FLAT_CAP_OFFSET = 4
FRUIT_SIDES = 4
FRUIT_TRIANGLES = TRIANGLES_PER_RING_SIDE * FRUIT_SIDES

# Configurables:
TRUNK_SHOULDER_LEVEL = 0.4
SPRUCE_TRUNK_HEIGHT_FRACTION = 0.64
LEAF_TREE_TRUNK_HEIGHT_FRACTION = 0.73
SPRUCE_TIER_COUNT_VARIANTS = 2
SPRUCE_TIER_JITTER_RANGE = (-0.15, 0.15)
SPRUCE_INTERMEDIATE_TIP_LIMIT = 0.98
SPRUCE_TIER_TAPER = 0.76
SPRUCE_SHOULDER_LEVEL = 0.42
SPRUCE_SHOULDER_RADIUS_SCALE = 0.53
LEAF_MASS_BASE_RADIUS_SCALE = 0.42
LEAF_MASS_TOP_RING = (0.82, 0.72)
LOBE_COUNT_JITTER_RANGE = (0, 2)
BRANCH_COUNT_BONUS = 1
FRUIT_COUNT_BONUS = 2
CROWN_BASE_SCALE_RANGE = (0.91, 1.09)
LOBED_CROWN_RADIUS_SCALE = 0.70
LOBE_ANGLE_JITTER_RANGE = (-0.19, 0.19)
LOBE_REACH_SCALE_RANGE = (0.76, 0.96)
LOBE_BASE_HEIGHT_JITTER_RANGE = (-0.03, 0.18)
LOBE_PEAK_HEIGHT_SCALE_RANGE = (0.90, 1.11)
LOBE_WIDTH_SCALE_RANGE = (0.88, 1.18)
BRANCH_BASE_DROP = 0.18
BRANCH_BASE_RADIUS_SCALE = 0.2
BRANCH_TIP_RISE = 0.09
BRANCH_TIP_RADIUS_SCALE = 0.08
FRUIT_REACH_SCALE = 0.46
FRUIT_RISE = 0.02
FRUIT_RADIUS_FRACTION = 0.047
BIRCH_BRANCH_STEP = 25
BIRCH_MIN_BRANCHES = 2
BIRCH_BRANCH_DETAIL_BUDGET = 92
BIRCH_FORK_BUDGET = 160
BIRCH_BRANCHES_PER_FORK = 2
BIRCH_FOLIAGE_BUDGET = 68
BIRCH_FOLIAGE_INTERVAL = 3
BIRCH_BRANCH_LEVELS = (0.25, 0.78)
BIRCH_BRANCH_RISE = (0.11, 0.25)
BIRCH_BRANCH_REACH = (0.58, 0.94)
BIRCH_BRANCH_TURN = 0.382
BIRCH_BRANCH_HEIGHT_LIMIT = 0.96
BIRCH_BRANCH_BASE_RADIUS = 0.039
BIRCH_BRANCH_KNEE = 0.56
BIRCH_KNEE_RADIUS_SCALE = 0.58
BIRCH_FORK_TWIST = 0.72
BIRCH_FORK_REACH_SCALE = 0.32
BIRCH_FORK_RISE = 0.11
BIRCH_MAIN_CROWN_RADIUS = 0.42
BIRCH_LEAF_DEPTH = 0.045
BIRCH_LEAF_HEIGHT_LIMIT = 0.985
DEFAULT_HEIGHT = 4.0
DEFAULT_CROWN_WIDTH = 2.2
HEIGHT_RANGE = (0.5, 24.0)
CROWN_WIDTH_RANGE = (0.3, 10.0)
TRUNK_RADIUS_FRACTION = 0.105
TRUNK_TAPER = 0.17
TRUNK_DETAIL_STEP = 112
LEAN_RANGE = (-0.12, 0.12)
SPRUCE_TIER_STEP = 78
SPRUCE_SHOULDER_BUDGET = 96
SPRUCE_BASE_RANGE = (0.18, 0.29)
SPRUCE_UPPER_BASE = 0.83
SPRUCE_HEIGHT_VARIATION = (1.42, 1.94)
SPRUCE_RADIUS_VARIATION = (0.86, 1.15)
LOBES_BUDGET = 78
CROWN_EXTRA_RING_BUDGET = 224
BRANCH_BUDGET = 144
FRUIT_BUDGET = 180
BARK_RGBA = (0.29, 0.17, 0.09, 1.0)
BIRCH_BARK_RGBA = (0.76, 0.72, 0.61, 1.0)
LOWER_NEEDLE_RGBA = (0.09, 0.23, 0.13, 1.0)
UPPER_NEEDLE_RGBA = (0.18, 0.37, 0.17, 1.0)
APPLE_RGBA = (0.64, 0.055, 0.041, 1.0)


# Data code:
class TreeSpecies(StrEnum):
	SPRUCE = auto()
	BIRCH = auto()
	BEECH = auto()
	MAPLE = auto()
	OAK = auto()
	CHESTNUT = auto()
	APPLE = auto()


class TreeText(Enum):
	TITLE = auto()
	HEIGHT = auto()
	CROWN_WIDTH = auto()
	SPECIES = auto()

def lookupTreeText(key: TreeText) -> str:
	match key:
		case TreeText.TITLE:
			return 'Tree'
		case TreeText.HEIGHT:
			return 'Height (m)'
		case TreeText.CROWN_WIDTH:
			return 'Crown width (m)'
		case TreeText.SPECIES:
			return 'Tree species'

def lookupSpeciesText(species: TreeSpecies) -> str:
	match species:
		case TreeSpecies.SPRUCE:
			return 'Spruce'
		case TreeSpecies.BIRCH:
			return 'Birch'
		case TreeSpecies.BEECH:
			return 'Beech'
		case TreeSpecies.MAPLE:
			return 'Maple'
		case TreeSpecies.OAK:
			return 'Oak'
		case TreeSpecies.CHESTNUT:
			return 'Chestnut'
		case TreeSpecies.APPLE:
			return 'Apple'


@dataclass(frozen=True)
class CrownProfile:
	base: float
	shoulder: float
	spread: float
	lobeHeight: float
	lobeWidth: float
	variation: float
	trunkScale: float
	color: rgbaColor
	widthScale: float = 1.0
	lobeStep: int = LOBES_BUDGET
	trunkTop: float = LEAF_TREE_TRUNK_HEIGHT_FRACTION

def getCrownProfile(species: TreeSpecies) -> CrownProfile:
	match species:
		case TreeSpecies.BIRCH:
			return CrownProfile(0.78, 0.50, 0.67, 0.86, 0.25, 0.15, 0.58, (0.42, 0.55, 0.21, 1.0),
				widthScale=0.66, trunkTop=0.96)
		case TreeSpecies.BEECH:
			return CrownProfile(0.40, 0.51, 0.52, 0.86, 0.47, 0.10, 0.93, (0.27, 0.43, 0.16, 1.0),
				widthScale=0.81, lobeStep=108, trunkTop=0.82)
		case TreeSpecies.MAPLE:
			return CrownProfile(0.41, 0.72, 0.81, 0.88, 0.34, 0.30, 1.04, (0.60, 0.26, 0.085, 1.0),
				widthScale=1.13, lobeStep=66)
		case TreeSpecies.OAK:
			return CrownProfile(0.33, 0.39, 0.83, 0.73, 0.49, 0.23, 1.48, (0.19, 0.35, 0.12, 1.0),
				widthScale=1.18, lobeStep=87, trunkTop=0.66)
		case TreeSpecies.CHESTNUT:
			return CrownProfile(0.44, 0.59, 0.65, 0.88, 0.54, 0.13, 1.19, (0.30, 0.48, 0.14, 1.0),
				widthScale=1.06, lobeStep=71, trunkTop=0.79)
		case TreeSpecies.APPLE:
			return CrownProfile(0.28, 0.42, 0.77, 0.70, 0.36, 0.19, 1.10, (0.36, 0.52, 0.18, 1.0),
				widthScale=0.92, lobeStep=91, trunkTop=0.60)
		case TreeSpecies.SPRUCE:
			return CrownProfile(0.21, 0.42, 0.72, 0.84, 0.35, 0.13, 0.91, LOWER_NEEDLE_RGBA)

def getFoliageMaterial(species: TreeSpecies) -> str:
	return f'{species}{FOLIAGE_SUFFIX}'

# Functional code:
def getSpec() -> RecipeSpec:
	return RecipeSpec(RECIPE_ID, lookupTreeText(TreeText.TITLE), {
		SPECIES: ChoiceParameter(lookupTreeText(TreeText.SPECIES), TreeSpecies.SPRUCE.value,
			{species.value: lookupSpeciesText(species) for species in TreeSpecies}),
		HEIGHT: Parameter(lookupTreeText(TreeText.HEIGHT), DEFAULT_HEIGHT, *HEIGHT_RANGE),
		CROWN_WIDTH: Parameter(lookupTreeText(TreeText.CROWN_WIDTH), DEFAULT_CROWN_WIDTH, *CROWN_WIDTH_RANGE),
	})

def makeTrunk(height: float, top: float, radius: float, lean: vertexCoordinates, phase: float, target: int, species: TreeSpecies) -> MeshPart:
	sides = MIN_RADIAL_SIDES + target // TRUNK_DETAIL_STEP
	levels = (0.0, TRUNK_SHOULDER_LEVEL, 1.0) if target >= TRUNK_DETAIL_STEP else (0.0, 1.0)
	return createRadialPart([createRing((lean[0] * top * level, lean[1] * top * level, height * top * level),
		[radius * (1 - (1 - TRUNK_TAPER) * level)] * sides, phase) for level in levels],
		BIRCH_BARK_MATERIAL if species == TreeSpecies.BIRCH else BARK_MATERIAL, BIRCH_BARK_RGBA if species == TreeSpecies.BIRCH else BARK_RGBA)

def crownSides(budget: int, count: int, rings: int) -> list[int]:
	sides, extra = divmod((budget + count * POINTED_CAP_OFFSET) // (TRIANGLES_PER_RING_SIDE * rings), count)
	return [sides + (index < extra) for index in range(count)]

def makeSpruce(random: Random, height: float, radius: float, lean: vertexCoordinates, budget: int) -> list[MeshPart]:
	tierCount = (2 + max(0, budget - SPRUCE_SHOULDER_BUDGET) // SPRUCE_TIER_STEP + (budget >= SPRUCE_SHOULDER_BUDGET)
		+ random.randrange(SPRUCE_TIER_COUNT_VARIANTS))
	ringCount = 2 if budget >= SPRUCE_SHOULDER_BUDGET else 1
	start = random.uniform(*SPRUCE_BASE_RANGE)
	spacing = (SPRUCE_UPPER_BASE - start) / (tierCount - 1)
	parts: list[MeshPart] = []
	for index, sides in enumerate(crownSides(budget, tierCount, ringCount)):
		level = start + (index + random.uniform(*SPRUCE_TIER_JITTER_RANGE)) * spacing
		top = 1.0 if index == tierCount - 1 else min(SPRUCE_INTERMEDIATE_TIP_LIMIT, level + spacing * random.uniform(*SPRUCE_HEIGHT_VARIATION))
		width = radius * (1 - SPRUCE_TIER_TAPER * index / (tierCount - 1))
		phase = random.uniform(0, tau)
		radii = [width * random.uniform(*SPRUCE_RADIUS_VARIATION) for side in range(sides)]
		rings = [createRing((lean[0] * level, lean[1] * level, height * level), radii, phase)]
		if ringCount > 1:
			shoulder = level + (top - level) * SPRUCE_SHOULDER_LEVEL
			rings.append(createRing((lean[0] * shoulder, lean[1] * shoulder, height * shoulder),
				[size * SPRUCE_SHOULDER_RADIUS_SCALE for size in radii], phase))
		material, color = (UPPER_NEEDLE_MATERIAL, UPPER_NEEDLE_RGBA) if index % 2 else (LOWER_NEEDLE_MATERIAL, LOWER_NEEDLE_RGBA)
		parts.append(createRadialPart(rings, material, color, tip=(lean[0] * top, lean[1] * top, height * top)))
	return parts

def makeLeafMass(random: Random, center: vertexCoordinates, top: float, width: float, sides: int, rings: int,
		profile: CrownProfile, material: str) -> MeshPart:
	centerX, centerY, base = center
	phase = random.uniform(0, tau)
	radii = [width * random.uniform(1 - profile.variation, 1 + profile.variation) for side in range(sides)]
	levels = [(0.0, LEAF_MASS_BASE_RADIUS_SCALE), (profile.shoulder, 1.0)]
	if rings > 2:
		levels.append(LEAF_MASS_TOP_RING)
	return createRadialPart([createRing((centerX, centerY, base + (top - base) * level), [size * scale for size in radii], phase)
		for level, scale in levels], material, profile.color, tip=(centerX, centerY, top))

def makeApple(position: vertexCoordinates, radius: float) -> MeshPart:
	centerX, centerY, centerZ = position
	ring = createRing(position, [radius] * FRUIT_SIDES, 0.0)
	faces = [(index, (index + 1) % FRUIT_SIDES, FRUIT_SIDES) for index in range(FRUIT_SIDES)]
	return MeshPart([*ring, (centerX, centerY, centerZ + radius), (centerX, centerY, centerZ - radius)],
		[*faces, *((following, current, top + 1) for current, following, top in faces)], APPLE_MATERIAL, APPLE_RGBA)

def makeBirch(random: Random, height: float, radius: float, lean: vertexCoordinates, budget: int, profile: CrownProfile) -> list[MeshPart]:
	crownRings = 2
	branchRings = 2 if budget >= BIRCH_BRANCH_DETAIL_BUDGET else 1
	branchCost = TRIANGLES_PER_RING_SIDE * branchRings * MIN_RADIAL_SIDES - POINTED_CAP_OFFSET
	forkCost = TRIANGLES_PER_RING_SIDE * MIN_RADIAL_SIDES - POINTED_CAP_OFFSET
	minimumCrownCost = TRIANGLES_PER_RING_SIDE * crownRings * MIN_RADIAL_SIDES - POINTED_CAP_OFFSET
	branchCount = min(BIRCH_MIN_BRANCHES + budget // BIRCH_BRANCH_STEP, (budget - minimumCrownCost) // branchCost)
	forkCount = branchCount // BIRCH_BRANCHES_PER_FORK if budget >= BIRCH_FORK_BUDGET else 0
	leafCount = (branchCount + BIRCH_FOLIAGE_INTERVAL - 1) // BIRCH_FOLIAGE_INTERVAL if budget >= BIRCH_FOLIAGE_BUDGET else 0
	leafSides = crownSides(budget - branchCount * branchCost - forkCount * forkCost, 1 + leafCount, crownRings)
	material = getFoliageMaterial(TreeSpecies.BIRCH)
	parts = [makeLeafMass(random, (lean[0] * profile.base, lean[1] * profile.base, height * profile.base), height,
		radius * BIRCH_MAIN_CROWN_RADIUS, leafSides[0], crownRings, profile, material)]
	phase = random.uniform(0, tau)
	for index in range(branchCount):
		angle = phase + tau * (index * BIRCH_BRANCH_TURN + random.uniform(*LOBE_ANGLE_JITTER_RANGE))
		level = BIRCH_BRANCH_LEVELS[0] + (BIRCH_BRANCH_LEVELS[1] - BIRCH_BRANCH_LEVELS[0]) * index / max(1, branchCount - 1)
		peak = min(BIRCH_BRANCH_HEIGHT_LIMIT, level + random.uniform(*BIRCH_BRANCH_RISE))
		reach = radius * random.uniform(*BIRCH_BRANCH_REACH) * (1 - level)
		knee = (lean[0] * level + reach * BIRCH_BRANCH_KNEE * cos(angle), lean[1] * level + reach * BIRCH_BRANCH_KNEE * sin(angle),
			height * (level + (peak - level) * BIRCH_BRANCH_KNEE))
		tip = (lean[0] * peak + reach * cos(angle), lean[1] * peak + reach * sin(angle), height * peak)
		width = min(radius, height) * BIRCH_BRANCH_BASE_RADIUS * (1 - level)
		rings = [createRing((lean[0] * level, lean[1] * level, height * level), [width] * MIN_RADIAL_SIDES, angle)]
		if branchRings > 1:
			rings.append(createRing(knee, [width * BIRCH_KNEE_RADIUS_SCALE] * MIN_RADIAL_SIDES, angle))
		parts.append(createRadialPart(rings, BIRCH_BARK_MATERIAL, BIRCH_BARK_RGBA, tip=tip))
		if index < forkCount:
			forkAngle = angle + BIRCH_FORK_TWIST
			parts.append(createRadialPart([createRing(knee, [width * BIRCH_KNEE_RADIUS_SCALE] * MIN_RADIAL_SIDES, forkAngle)],
				BIRCH_BARK_MATERIAL, BIRCH_BARK_RGBA, tip=(knee[0] + reach * BIRCH_FORK_REACH_SCALE * cos(forkAngle),
					knee[1] + reach * BIRCH_FORK_REACH_SCALE * sin(forkAngle), height * min(BIRCH_BRANCH_HEIGHT_LIMIT, peak + BIRCH_FORK_RISE))))
		if leafCount and index % BIRCH_FOLIAGE_INTERVAL == 0:
			parts.append(makeLeafMass(random, (tip[0], tip[1], height * (peak - BIRCH_LEAF_DEPTH)),
				height * min(BIRCH_LEAF_HEIGHT_LIMIT, peak + BIRCH_LEAF_DEPTH), radius * profile.lobeWidth,
				leafSides[1 + index // BIRCH_FOLIAGE_INTERVAL], crownRings, profile, material))
	return parts

def makeBroadleaf(random: Random, height: float, radius: float, lean: vertexCoordinates, budget: int, species: TreeSpecies,
		profile: CrownProfile, trunk: MeshPart) -> list[MeshPart]:
	lobes = 0 if budget < LOBES_BUDGET else budget // profile.lobeStep + random.randint(*LOBE_COUNT_JITTER_RANGE)
	rings = 3 if budget >= CROWN_EXTRA_RING_BUDGET else 2
	branchCount = 0 if budget < BRANCH_BUDGET else min(lobes, budget // BRANCH_BUDGET + BRANCH_COUNT_BONUS)
	fruitCount = 0 if species != TreeSpecies.APPLE or budget < FRUIT_BUDGET else min(lobes, budget // FRUIT_BUDGET + FRUIT_COUNT_BONUS)
	branchCost = TRIANGLES_PER_RING_SIDE * 2 * MIN_RADIAL_SIDES - FLAT_CAP_OFFSET
	sideCounts = crownSides(budget - branchCount * branchCost - fruitCount * FRUIT_TRIANGLES, lobes + 1, rings)
	material = getFoliageMaterial(species)
	base = profile.base * random.uniform(*CROWN_BASE_SCALE_RANGE)
	parts = [makeLeafMass(random, (lean[0] * base, lean[1] * base, height * base), height,
		radius * (LOBED_CROWN_RADIUS_SCALE if lobes else 1.0), sideCounts[0], rings, profile, material)]
	phase = random.uniform(0, tau)
	for index, sides in enumerate(sideCounts[1:]):
		angle = phase + tau * (index + random.uniform(*LOBE_ANGLE_JITTER_RANGE)) / lobes
		reach = radius * profile.spread * random.uniform(*LOBE_REACH_SCALE_RANGE)
		level = base + random.uniform(*LOBE_BASE_HEIGHT_JITTER_RANGE)
		peak = profile.lobeHeight * random.uniform(*LOBE_PEAK_HEIGHT_SCALE_RANGE)
		centerX = lean[0] * level + reach * cos(angle)
		centerY = lean[1] * level + reach * sin(angle)
		width = radius * profile.lobeWidth * random.uniform(*LOBE_WIDTH_SCALE_RANGE)
		parts.append(makeLeafMass(random, (centerX, centerY, height * level), height * peak, width, sides, rings, profile, material))
		if index < branchCount:
			branchBase = level - BRANCH_BASE_DROP
			parts.append(createRadialPart([createRing((lean[0] * branchBase, lean[1] * branchBase, height * branchBase),
				[width * BRANCH_BASE_RADIUS_SCALE] * MIN_RADIAL_SIDES, angle), createRing((centerX, centerY, height * (level + BRANCH_TIP_RISE)),
				[width * BRANCH_TIP_RADIUS_SCALE] * MIN_RADIAL_SIDES, angle)], trunk.material, trunk.color))
		if index < fruitCount:
			parts.append(makeApple((centerX + width * FRUIT_REACH_SCALE * cos(angle), centerY + width * FRUIT_REACH_SCALE * sin(angle),
				height * (level + FRUIT_RISE)), min(height, radius) * FRUIT_RADIUS_FRACTION))
	return parts

def build(parameters: Mapping[str, recipeValue], seed: int, polygonTarget: int) -> Any:
	random = Random(seed)
	species = TreeSpecies(parameters[SPECIES])
	profile = getCrownProfile(species)
	height = float(parameters[HEIGHT])
	radius = float(parameters[CROWN_WIDTH]) * profile.widthScale / 2
	lean = (radius * random.uniform(*LEAN_RANGE), radius * random.uniform(*LEAN_RANGE), 0.0)
	trunk = makeTrunk(height, SPRUCE_TRUNK_HEIGHT_FRACTION if species == TreeSpecies.SPRUCE else profile.trunkTop,
		radius * TRUNK_RADIUS_FRACTION * profile.trunkScale, lean, random.uniform(0, tau), polygonTarget, species)
	budget = polygonTarget - sum(len(face) - 2 for face in trunk.faces)
	if species == TreeSpecies.SPRUCE:
		parts = makeSpruce(random, height, radius, lean, budget)
	elif species == TreeSpecies.BIRCH:
		parts = makeBirch(random, height, radius, lean, budget, profile)
	else:
		parts = makeBroadleaf(random, height, radius, lean, budget, species, profile, trunk)
	return createMesh(MODEL_NAME, [trunk, *parts])