# Copilot Instructions

BlenderModelGenerator is a Python tool for procedural low-poly Blender models destined for Unity.

## Architecture

- Read the [architecture](architecture.md) before changing module responsibilities or the job format.
- Keep the Tkinter launcher and `Cli/` entry point separate. Both submit the same job data to `Core/`.
- Keep `bpy` calls in Blender-side code. Do not require Blender or Tkinter to import the host-side job validation code.
- Follow the [recipe contract](../ModelRecipes/README.md) when adding a model type. Add a dedicated module and keep variant generation, FBX export, and Unity integration in the shared pipeline.
- In Unity mode, keep exports and material integration beneath the selected project's `Assets` directory. Let Unity manage its `.meta` files and do not change Unity project settings. Standalone exports must not install Unity tooling.

## Python Style and Checks

- Global output rules and python coding style come from the user-level `global.instructions.md` and `coding-style-py.instructions.md`.
- `.editorconfig` holds IDE-level style rules; `FormatPy.py` (in the user prompts `tools/` folder) formats and lints edited python files via the edit hook, run it with `--check` on each changed python file before finalizing.