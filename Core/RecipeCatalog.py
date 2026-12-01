from collections.abc import Mapping
from types import MappingProxyType
from Core.RecipeContract import Recipe
from ModelRecipes import Flag, House, Rock, Shrub, Tree

RECIPES: Mapping[str, Recipe] = MappingProxyType({
	Rock.RECIPE_ID: Recipe(Rock.getSpec(), Rock.build),
	Tree.RECIPE_ID: Recipe(Tree.getSpec(), Tree.build),
	House.RECIPE_ID: Recipe(House.getSpec(), House.build),
	Shrub.RECIPE_ID: Recipe(Shrub.getSpec(), Shrub.build),
	Flag.RECIPE_ID: Recipe(Flag.getSpec(), Flag.build),
})