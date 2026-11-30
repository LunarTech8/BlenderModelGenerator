# Architecture

This is the proposed first implementation, not a description of existing code. Keep the tool as a standalone Python project that can write assets into a separate Unity project.

## Module Responsibilities

| Planned location | Responsibility |
| --- | --- |
| `BlenderModelGenerator.pyw` | Tkinter settings UI. Choose a recipe and enter model parameters, variant count, seed, Blender location, and Unity destination. Submit the job and show progress and errors. |
| `GenerateModels.py` | Headless CLI for Copilot and other callers. Read a JSON job file, submit it to the same pipeline as the UI, and report outputs and failures. |
| `ModelRecipes/` | One Python module per model type. Each recipe owns its parameter definitions and procedural geometry; see the [recipe contract](../ModelRecipes/README.md). |
| `GenerationPipeline.py` | Common host-side validation, variant planning, Blender invocation, and Unity asset delivery. No Tkinter or `bpy` dependency. |
| `BlenderWorker.py` | Blender-side part of the common pipeline. Run with Blender in background mode, load the selected recipe, build each variant in a clean scene, and export FBX with shared settings. |

## Job and Execution Flow

1. The UI or CLI submits the same job data: recipe ID, recipe parameters, variant count, base seed, Unity project root, and a relative subfolder under `Assets`. Blender's executable path is a tool setting, not a recipe parameter.
2. The pipeline validates the job, resolves the destination beneath the selected project's `Assets` directory, and assigns deterministic variant seeds and filenames. The same job and toolchain should yield the same variant geometry and names.
3. The pipeline starts Blender in background mode. Only Blender-side code imports `bpy`; the UI, CLI, and job validation run in ordinary Python. Pick and verify supported Blender and Unity versions during implementation.
4. The worker resets the scene between variants, builds the requested mesh objects, and exports FBX files into a working directory outside the Unity project. Keep shared scale, axis, pivot, and export conventions out of individual recipes.
5. After generation succeeds, the pipeline performs any needed common postprocessing and copies the FBX files into the requested `Assets` subfolder. By default, fail on filename collisions. Any explicit replacement must keep existing Unity `.meta` files intact. Do not copy partial Blender runs into the Unity project.

## Unity and Copilot Integration

Copilot can launch the CLI from a Unity workspace without a Unity plug-in or access to the desktop UI. The integration contract is a job file, a nonzero exit status on failure, and machine-readable output identifying the generated assets on success. Make paths independent of the caller's current working directory. Reject destinations that escape the resolved `Assets` directory, including via junctions or symlinks.

Unity imports FBX files under `Assets` on refresh. The generator should not write Unity `.meta` files or edit Unity project settings. Add Unity-side import tooling only when a concrete asset requirement calls for it.

## First Implementation Check

Start with one simple recipe, such as a rock. Generate at least two variants from one job, rerun with the same seed to check reproducibility, and confirm the FBX files import into a test Unity project with the expected scale, orientation, and pivot. Check that the CLI reports a failed job without delivering partial Blender output.