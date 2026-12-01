# Architecture

BlenderModelGenerator is a standalone Python tool that exports FBX files into a target folder or a separate Unity project.

## Module Responsibilities

| Location | Responsibility |
| --- | --- |
| `BlenderModelGenerator.pyw`, `Desktop/` | Desktop entry point, Tkinter UI, and per-user JSON settings. |
| `Cli/GenerateModels.py` | Headless CLI for Copilot and other callers. Submit JSON jobs to the same pipeline as the UI. |
| `ModelRecipes/` | One Python module per model type. Each recipe owns its parameter definitions and procedural geometry; see the [recipe contract](../ModelRecipes/README.md). |
| `Core/` | Recipe registration, job validation, variant planning, Blender invocation, and FBX delivery. No Tkinter or `bpy` dependency. |
| `Blender/` | Background worker, radial geometry helpers, and mesh assembly. Load `bpy` only when building or exporting meshes. |
| `Unity/` | Installs an editor importer and marks generated models for shared flat-color materials. Standalone jobs skip this step. |

## Job and Execution Flow

1. The UI or CLI submits the same job data: recipe ID and parameters, variant count, base seed, target triangle count, overwrite permission, output folder, and an optional Unity project root. Blender's executable path is a tool setting, not a recipe parameter.
2. The pipeline validates the job, resolves the destination (beneath `Assets` for Unity jobs), and assigns deterministic variant seeds and filenames. Variant seeds start with the supplied seed and increment by one; filenames end in `_001.fbx`, `_002.fbx`, and so on. The same job and toolchain yield the same variant geometry and names.
3. The pipeline starts Blender 5.3 in background mode. Only Blender-side code loads `bpy`; the UI, CLI, and job validation run in ordinary Python.
4. The worker resets the scene between variants, builds the requested mesh objects, and exports triangulated FBX files into a working directory outside the Unity project. Blender uses meters and Z-up; FBX export uses Y-up and -Z forward. Recipes place the origin at ground level.
5. After generation succeeds, the pipeline verifies every planned FBX exists and copies the batch into the resolved destination. Collisions fail unless overwrite is enabled. Replacements are staged with backups, and Blender failures leave existing exports untouched.
6. If requested by the desktop, the worker renders each model to a temporary PNG before resetting the scene. The pipeline returns those images in variant order for the desktop preview pane. PNGs are not delivered as assets; the CLI does not request rendering.

## Unity and Copilot Integration

Copilot can launch the CLI from a Unity workspace without a Unity plug-in or access to the desktop UI. The integration contract is a job file, a nonzero exit status on failure, and machine-readable output identifying the generated assets on success. Make paths independent of the caller's current working directory. Reject destinations that escape the resolved `Assets` directory, including via junctions or symlinks.

Unity imports FBX files under `Assets` on refresh. An editor postprocessor remaps embedded flat-color materials on marked models. It prefers a compatible existing `.mat` (same shader, similar color, no textures, matching render queue and shader keywords), or creates a shared material. It preserves existing remaps and lets Unity manage its `.meta` files. The generator does not edit Unity project settings.

## Verification

The [test suite](../Tests) covers the recipe contract, desktop settings, host pipeline and CLI. It builds and re-imports example models in Blender to check valid low-poly meshes, seed reproducibility, distinct variants, dimensions and pivots. An optional Unity batch-mode test verifies imported heights, up axis and grounded pivots in a disposable project.