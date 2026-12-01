from collections.abc import Mapping
from types import MappingProxyType
from Core.RecipeContract import Recipe
from ModelRecipes import Rock, Tree

RECIPES: Mapping[str, Recipe] = MappingProxyType({
	Rock.RECIPE_ID: Recipe(Rock.getSpec(), Rock.build),
	Tree.RECIPE_ID: Recipe(Tree.getSpec(), Tree.build),
})