from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum, auto
from math import isfinite
from typing import Any

MIN_POLYGON_TARGET = 32
MAX_POLYGON_TARGET = 256
DEFAULT_POLYGON_TARGET = 64

# Data code:
class ParameterText(Enum):
	UNKNOWN = auto()
	NUMBER = auto()
	RANGE = auto()

def lookupParameterText(key: ParameterText, name: str, minimum: float = 0, maximum: float = 0) -> str:
	match key:
		case ParameterText.UNKNOWN:
			return f'Unknown recipe parameter: {name}.'
		case ParameterText.NUMBER:
			return f'{name} must be a finite number.'
		case ParameterText.RANGE:
			return f'{name} must be between {minimum:g} and {maximum:g}.'


# Functional code:
@dataclass(frozen=True)
class Parameter:
	label: str
	default: float
	minimum: float
	maximum: float


@dataclass(frozen=True)
class RecipeSpec:
	recipeId: str
	label: str
	parameters: Mapping[str, Parameter]


@dataclass(frozen=True)
class Recipe:
	spec: RecipeSpec
	build: Callable[[Mapping[str, float], int, int], Any]

def validateParameters(spec: RecipeSpec, values: Mapping[str, object]) -> dict[str, float]:
	for name in sorted(values.keys() - spec.parameters.keys()):
		raise ValueError(lookupParameterText(ParameterText.UNKNOWN, name))
	parameters: dict[str, float] = {}
	for name, definition in spec.parameters.items():
		value = values.get(name, definition.default)
		if isinstance(value, bool) or not isinstance(value, (int, float)) or isinstance(value, float) and not isfinite(value):
			raise ValueError(lookupParameterText(ParameterText.NUMBER, definition.label))
		if not definition.minimum <= value <= definition.maximum:
			raise ValueError(lookupParameterText(ParameterText.RANGE, definition.label, definition.minimum, definition.maximum))
		parameters[name] = float(value)
	return parameters