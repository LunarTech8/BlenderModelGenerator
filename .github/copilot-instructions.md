# Copilot Instructions

BlenderModelGenerator is a Python tool project for procedural low-poly Blender models destined for Unity. The initial repository is documentation-only; implement features only when requested.

## Architecture

- Read the [architecture](architecture.md) before changing module responsibilities or the job format.
- Keep the Tkinter UI and headless CLI as separate entry points that submit the same job data to the common pipeline.
- Keep `bpy` calls in Blender-side code. Do not require Blender or Tkinter to import the host-side job validation code.
- Follow the [recipe contract](../ModelRecipes/README.md) when adding a model type. Add a dedicated module and keep variant generation, FBX export, and Unity integration in the shared pipeline.
- Keep exports beneath the selected Unity project's `Assets` directory. Preserve existing Unity `.meta` files and never change Unity project settings as a side effect of generation.

## Python Style and Checks

- Global output rules and python coding style come from the user-level `global.instructions.md` and `coding-style-py.instructions.md`.
- `.editorconfig` holds IDE-level style rules; `FormatPy.py` (in the user prompts `tools/` folder) formats and lints edited python files via the edit hook, run it with `--check` on each changed python file before finalizing.