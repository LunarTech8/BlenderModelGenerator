# Model Recipes

Each new model type gets one Copilot-authored and reviewed Python module in this directory. Use [Rock.py](Rock.py) or [Tree.py](Tree.py) as a starting point.

## Recipe Contract

- Define a stable recipe ID and a `getSpec()` function with each numeric parameter's label, default and bounds. Register it in [Core/RecipeCatalog.py](../Core/RecipeCatalog.py) so both entry points use the same schema. The spec must be importable without Blender or Tkinter.
- Implement `build(parameters, seed, polygonTarget)` to accept validated parameters, an explicit variant seed, and an approximate exported triangle count. Use seeded randomness instead of shared random state.
- Build one low-poly mesh object with any recipe-specific materials in the scene supplied by the Blender worker. Use meters and a ground-level origin. Return the object for export.
- Keep batch generation, scene resets, filenames, FBX settings, and Unity paths out of the recipe. A recipe must not write files into the Unity project.

When adding a recipe, verify it through the common pipeline with multiple seeds and confirm that a fixed seed reproduces the same geometry for the same inputs and toolchain.