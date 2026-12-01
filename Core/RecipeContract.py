from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum, auto
from math import isfinite
from typing import Any, TypeAlias

MIN_POLYGON_TARGET = 32
MAX_POLYGON_TARGET = 512
DEFAULT_POLYGON_TARGET = 64
recipeValue: TypeAlias = float | str

# Data code:
class ParameterText(Enum):
	UNKNOWN = auto()
	NUMBER = auto()
	RANGE = auto()
	WHOLE = auto()
	CHOICE = auto()

def lookupParameterText(key: ParameterText, name: str, minimum: float = 0, maximum: float = 0, choices: Iterable[str] = ()) -> str:
	match key:
		case ParameterText.UNKNOWN:
			return f'Unknown recipe parameter: {name}.'
		case ParameterText.NUMBER:
			return f'{name} must be a finite number.'
		case ParameterText.RANGE:
			return f'{name} must be between {minimum:g} and {maximum:g}.'
		case ParameterText.WHOLE:
			return f'{name} must be a whole number.'
		case ParameterText.CHOICE:
			return f'{name} must be one of: {", ".join(choices)}.'


# Functional code:
@dataclass(frozen=True)
class Parameter:
	label: str
	default: float
	minimum: float
	maximum: float
	whole: bool = False


@dataclass(frozen=True)
class ChoiceParameter:
	label: str
	default: str
	options: Mapping[str, str]


@dataclass(frozen=True)
class RecipeSpec:
	recipeId: str
	label: str
	parameters: Mapping[str, Parameter | ChoiceParameter]


@dataclass(frozen=True)
class Recipe:
	spec: RecipeSpec
	build: Callable[[Mapping[str, recipeValue], int, int], Any]

def validateParameters(spec: RecipeSpec, values: Mapping[str, object]) -> dict[str, recipeValue]:
	for name in sorted(values.keys() - spec.parameters.keys()):
		raise ValueError(lookupParameterText(ParameterText.UNKNOWN, name))
	parameters: dict[str, recipeValue] = {}
	for name, definition in spec.parameters.items():
		value = values.get(name, definition.default)
		if isinstance(definition, ChoiceParameter):
			if not isinstance(value, str) or value not in definition.options:
				raise ValueError(lookupParameterText(ParameterText.CHOICE, definition.label, choices=definition.options))
			parameters[name] = value
			continue
		if isinstance(value, bool) or not isinstance(value, (int, float)) or isinstance(value, float) and not isfinite(value):
			raise ValueError(lookupParameterText(ParameterText.NUMBER, definition.label))
		if not definition.minimum <= value <= definition.maximum:
			raise ValueError(lookupParameterText(ParameterText.RANGE, definition.label, definition.minimum, definition.maximum))
		if definition.whole and value != int(value):
			raise ValueError(lookupParameterText(ParameterText.WHOLE, definition.label))
		parameters[name] = float(value)
	return parameters