# BlenderModelGenerator

Python tool project for generating procedural low-poly 3D models in Blender and exporting FBX variants for Unity. Planned model types include trees, rocks, and houses.

## Status

Repository setup and design only. There is no runnable UI, command-line interface, model generator, or Unity integration yet. No runtime dependencies need to be installed to review this setup.

## Planned Use

- **Desktop:** Choose a model type, adjust its settings, enter a seed and variant count, select a Unity project and an output subfolder under `Assets`, then start generation.
- **From a Unity workspace:** Have Copilot invoke the tool's headless Python entry point with a job file and the Unity project path. The CLI will use the same job settings and generation pipeline as the desktop UI.
- **New model types:** Have Copilot add a Python recipe under [ModelRecipes](ModelRecipes/README.md). The common pipeline will handle variants, Blender execution, FBX export, and Unity handoff for every recipe.

## Project Notes

- [Architecture](.github/architecture.md): proposed module boundaries, job flow, and output rules.
- [Copilot instructions](.github/copilot-instructions.md): conventions for future implementation and recipe changes.