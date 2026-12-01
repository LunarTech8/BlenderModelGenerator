# BlenderModelGenerator

Generate seeded low-poly rocks, trees, houses, shrubs, and banners in Blender and export FBX variants to a folder or directly into a Unity project.

## Requirements

Use Python 3.11 or newer (with Tkinter for the desktop launcher) and Blender 5.3. The default executable is `E:\Program Files\Blender Foundation\Blender 5.3\blender.exe`. No Python packages are required. FBX import was verified with Unity 6000.6.6f1.

## Desktop

Run `python BlenderModelGenerator.pyw`. Select a **Model type**, choose its options, adjust dimensions in meters, and set the seed and variant count. Leave **Unity integration** checked to select a Unity project root and an output subfolder under `Assets`. Uncheck it to browse for a **Target folder** instead. Click **Generate FBX**. Use **Browse** next to the Blender setting to choose another installation.

Use **Randomize** to choose a new seed, and **Target triangles** to set the detail budget per exported model (32 to 512). Lower budgets simplify the geometry; higher budgets add features such as rock strata, foliage clusters, house trim, and banner folds. A model may use fewer triangles than requested. **Allow overwriting** is off by default. Preferences, paths, and individual recipe values are saved on generation and close in `%APPDATA%\BlenderModelGenerator\Settings.json` (under the home directory when `APPDATA` is unset).

The scrollable **Generation log** shows the resolved export folder, Blender diagnostics, and full paths of the finished FBX files. Errors, warnings, and successes are colored separately.

The **Generation log** tab opens when generation starts. With **Render variant previews** enabled, a successful batch with previews switches to the **Variant preview** tab automatically. Use **Previous** and **Next** to browse the batch one model at a time. Uncheck the option to skip rendering. Preview images are not saved to the export folder or imported into Unity.

## CLI And Copilot

Pass the absolute path to the CLI when running from a Unity workspace:

```powershell
python 'E:\EigeneDateien\Tools\BlenderModelGenerator\Cli\GenerateModels.py' .\ModelJob.json --unity-project 'E:\MyUnityProject'
```

Example job:

```json
{
	"recipe": "tree",
	"parameters": { "height": 4.5, "crownWidth": 2.2, "species": "oak" },
	"variantCount": 3,
	"seed": 42,
	"polygonTarget": 64,
	"overwrite": false,
	"outputFolder": "GeneratedModels/Trees"
}
```

| Recipe ID | Parameters |
| --- | --- |
| `rock` | `height`, `diameter` |
| `tree` | `height`, `crownWidth`, `species`: `spruce`, `birch`, `beech`, `maple`, `oak`, `chestnut`, or `apple` |
| `house` | `height` (total height), `floors` (whole number, 1 to 5), `form`: `u`, `t`, `square`, or `l`; `variant`: `peasant` (wood/straw), `artisan` (half-timber/slate), or `patrician` (stone/brick) |
| `shrub` | `height`, `width` |
| `flag` | `height` (pole height), `width` (banner width) |

Omitted parameters use recipe defaults. Set `unityProject` in the job or pass `--unity-project` to export into the project's `Assets` directory, where `outputFolder` is a relative subfolder. For a standalone export, omit `unityProject` and `--unity-project`, and set `outputFolder` to the target directory. Relative standalone, Unity project, and `--blender` paths are resolved beside the job file.

The CLI returns JSON containing `recipe` and `assets` on success. Unity jobs include `unityProject` and return project-relative asset paths; standalone jobs return absolute file paths. Errors go to stderr with a nonzero exit code. Existing FBXs are replaced only when `overwrite` is `true`. Unity retains the asset GUIDs and importer settings for replacements.

## Materials

FBXs contain recipe-specific flat-color materials. In Unity mode, the tool installs an editor importer under `Assets/BlenderModelGenerator/Editor`. On import it reuses compatible untextured `.mat` assets, or creates shared materials under `Assets/BlenderModelGenerator/Materials`. Only generated FBXs with a `.bmg.json` marker are processed. Existing Unity material remaps are preserved. Standalone exports do not install the importer.

## Tests

From the tool root:

```powershell
python -m unittest discover -s Tests -p 'Test*.py' -v
```

Set `BLENDER_EXECUTABLE` if Blender is not installed at the default path. Set `UNITY_EXECUTABLE` to a licensed Unity editor executable to include the optional real Unity import test. Tests use disposable projects and do not write to your Unity project.

## Project Notes

- [Architecture](.github/architecture.md): module boundaries, job flow, and output rules.
- [Model recipes](ModelRecipes/README.md): how to add a model type.
- [Copilot instructions](.github/copilot-instructions.md): conventions for future implementation and recipe changes.