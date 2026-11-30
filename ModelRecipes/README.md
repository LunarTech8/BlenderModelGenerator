# Model Recipes

Each new model type gets one Copilot-authored and reviewed Python module in this directory, such as `Rock.py`, `Tree.py`, or `House.py`. These are planned modules; no recipes are implemented yet.

## Planned Contract

- Define a stable recipe ID and describe the model parameters with types, defaults, and constraints so both entry points can use them.
- Accept validated parameters and an explicit variant seed. Use seeded randomness instead of shared random state.
- Build the mesh objects and any recipe-specific materials in the scene supplied by the Blender worker. Keep geometry suitable for low-poly use and return the objects the worker should export.
- Keep batch generation, scene resets, filenames, FBX settings, and Unity paths out of the recipe. A recipe must not write files into the Unity project.

When adding a recipe, verify it through the common pipeline with multiple seeds and confirm that a fixed seed reproduces the same geometry for the same inputs and toolchain.