using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;


public sealed class BlenderModelMaterialPostprocessor : AssetPostprocessor
{
	// --------------------
	// Data code
	// --------------------

	#region Config Constants
	private const float COLOR_TOLERANCE = 0.025F;
	#endregion

	#region Internal Constants
	private const string ASSETS_ROOT = "Assets";
	private const string ASSET_PATH_SEPARATOR = "/";
	private const string TOOL_FOLDER = "BlenderModelGenerator";
	private const string MATERIALS_FOLDER = "Materials";
	private const string MARKER_SUFFIX = ".bmg.json";
	private const string MARKER_QUERY = "t:TextAsset bmg";
	private const string MODEL_SUFFIX = ".fbx";
	private const string MATERIAL_QUERY = "t:Material";
	private const string MATERIAL_SUFFIX = ".mat";
	private const string BASE_COLOR_PROPERTY = "_BaseColor";
	private const string COLOR_PROPERTY = "_Color";
	#endregion

	#region Enums
	private enum MessageKey { RemapFailed }
	#endregion

	#region Lookup Methods
	private static string LookupMessage(MessageKey key, string path, Exception error) => key switch
	{
		MessageKey.RemapFailed => $"BlenderModelGenerator could not share materials for {path}: {error}",
		_ => throw new ArgumentOutOfRangeException(nameof(key))
	};
	#endregion


	// --------------------
	// Functional code
	// --------------------

	#region Fields
	private static readonly HashSet<string> pendingModels = new(StringComparer.OrdinalIgnoreCase);
	#endregion

	#region Callbacked Methods
	private static void OnPostprocessAllAssets(string[] importedAssets, string[] deletedAssets, string[] movedAssets, string[] movedFromAssetPaths, bool didDomainReload)
	{
		var paths = importedAssets.Concat(movedAssets);
		if (didDomainReload) paths = paths.Concat(AssetDatabase.FindAssets(MARKER_QUERY, new[] { ASSETS_ROOT }).Select(AssetDatabase.GUIDToAssetPath));
		foreach (var path in paths)
		{
			var model = path.EndsWith(MARKER_SUFFIX, StringComparison.OrdinalIgnoreCase) ? path[..^MARKER_SUFFIX.Length] : path;
			if (model.EndsWith(MODEL_SUFFIX, StringComparison.OrdinalIgnoreCase) && File.Exists(string.Concat(model, MARKER_SUFFIX))) pendingModels.Add(model);
		}
		if (pendingModels.Count == 0) return;
		EditorApplication.delayCall -= ApplyPending;
		EditorApplication.delayCall += ApplyPending;
	}
	#endregion

	#region Public Methods
	public static void ApplyPending()
	{
		var models = pendingModels.ToArray();
		pendingModels.Clear();
		if (models.Length == 0) return;
		var materials = AssetDatabase.FindAssets(MATERIAL_QUERY, new[] { ASSETS_ROOT }).Select(AssetDatabase.GUIDToAssetPath)
			.Where(path => path.EndsWith(MATERIAL_SUFFIX, StringComparison.OrdinalIgnoreCase)).OrderBy(path => path, StringComparer.Ordinal)
			.Select(AssetDatabase.LoadAssetAtPath<Material>).Where(material => material != null).ToList();
		foreach (var path in models)
		{
			try { ApplyModel(path, materials); }
			catch (Exception error) { Debug.LogWarning(LookupMessage(MessageKey.RemapFailed, path, error)); }
		}
	}
	#endregion

	#region Private Methods
	private static bool IsCompatible(Material candidate, Material source)
	{
		if (candidate.shader != source.shader || candidate.renderQueue != source.renderQueue
			|| !(source.HasProperty(BASE_COLOR_PROPERTY) || source.HasProperty(COLOR_PROPERTY)))
			return false;
		return !candidate.GetTexturePropertyNames().Any(name => candidate.GetTexture(name) != null)
			&& candidate.shaderKeywords.OrderBy(keyword => keyword).SequenceEqual(source.shaderKeywords.OrderBy(keyword => keyword))
			&& ((Vector4)(candidate.color - source.color)).sqrMagnitude <= COLOR_TOLERANCE * COLOR_TOLERANCE;
	}

	private static void ApplyModel(string path, List<Material> materials)
	{
		if (AssetImporter.GetAtPath(path) is not ModelImporter importer) return;
		var model = AssetDatabase.LoadAssetAtPath<GameObject>(path);
		if (model == null) return;
		var remaps = importer.GetExternalObjectMap();
		var sources = model.GetComponentsInChildren<Renderer>(true).SelectMany(renderer => renderer.sharedMaterials)
			.Where(material => material != null && AssetDatabase.GetAssetPath(material) == path).Distinct();
		var changed = false;
		foreach (var source in sources)
		{
			var identifier = new AssetImporter.SourceAssetIdentifier(typeof(Material), source.name);
			if (remaps.TryGetValue(identifier, out var existing) && existing != null) continue;
			var shared = materials.Where(candidate => IsCompatible(candidate, source)).OrderByDescending(candidate => candidate.name == source.name).FirstOrDefault();
			if (shared == null)
			{
				shared = CreateMaterial(source);
				materials.Add(shared);
			}
			importer.AddRemap(identifier, shared);
			changed = true;
		}
		if (changed) importer.SaveAndReimport();
	}

	private static Material CreateMaterial(Material source)
	{
		var toolPath = string.Join(ASSET_PATH_SEPARATOR, ASSETS_ROOT, TOOL_FOLDER);
		var materialsPath = string.Join(ASSET_PATH_SEPARATOR, toolPath, MATERIALS_FOLDER);
		if (!AssetDatabase.IsValidFolder(materialsPath)) AssetDatabase.CreateFolder(toolPath, MATERIALS_FOLDER);
		var material = new Material(source) { name = source.name };
		AssetDatabase.CreateAsset(material, AssetDatabase.GenerateUniqueAssetPath(string.Join(ASSET_PATH_SEPARATOR, materialsPath, string.Concat(source.name, MATERIAL_SUFFIX))));
		return material;
	}
	#endregion
}