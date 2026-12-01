using System;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;


public static class UnityImportProbe
{
    // --------------------
    // Data code
    // --------------------

    #region Config Constants
    private const float HEIGHT_TOLERANCE_METERS = 0.001F;
    #endregion

    #region Internal Constants
    private const string PLAN_VARIABLE = "BLENDER_MODEL_PROBE_PLAN";
    private const char PLAN_SEPARATOR = '|';
    private const string PALETTE_SOURCE = "Assets/PaletteSource.fbx";
    private const string EXISTING_STONE = "Assets/ExistingStone.mat";
    private const string MATERIAL_SUFFIX = ".mat";
    private const string ROCK_PREFIX = "rock_";
    #endregion

    #region Enums
    private enum ProbeMessage { Success, MissingAsset, IncorrectBounds, MaterialsNotShared }
    #endregion

    #region Lookup Methods
    private static string LookupMessage(ProbeMessage message, string path = "", float bottom = 0F, float top = 0F, float expected = 0F) => message switch
    {
        ProbeMessage.Success => "Verified generated Unity meshes.",
        ProbeMessage.MissingAsset => $"Unity could not load model {path}.",
        ProbeMessage.IncorrectBounds => $"{path} has bottom {bottom} m and top {top} m, expected ground level and {expected} m with the pivot at the origin.",
        ProbeMessage.MaterialsNotShared => $"Model variants do not share external materials: {path}.",
        _ => throw new ArgumentOutOfRangeException(nameof(message))
    };
    #endregion


    // --------------------
    // Functional code
    // --------------------

    #region Public Methods
    public static void CreateExistingMaterial()
    {
        var source = AssetDatabase.LoadAssetAtPath<GameObject>(PALETTE_SOURCE).GetComponentInChildren<Renderer>().sharedMaterial;
        AssetDatabase.CreateAsset(new Material(source), EXISTING_STONE);
    }

    public static void Verify()
    {
        BlenderModelMaterialPostprocessor.ApplyPending();
        var assets = File.ReadAllLines(Environment.GetEnvironmentVariable(PLAN_VARIABLE));
        foreach (var entry in assets)
        {
            var fields = entry.Split(PLAN_SEPARATOR);
            VerifyModel(fields.First(), float.Parse(fields.Last(), CultureInfo.InvariantCulture));
        }
        foreach (var pair in assets.GroupBy(entry => entry.Split(PLAN_SEPARATOR).Last()))
        {
            var paths = pair.Select(entry => entry.Split(PLAN_SEPARATOR).First()).ToArray();
            var first = GetMaterials(paths.First());
            if (first.Length == 0 || first.Any(path => !path.EndsWith(MATERIAL_SUFFIX, StringComparison.OrdinalIgnoreCase))
                || paths.Skip(1).Any(path => !GetMaterials(path).SequenceEqual(first)))
                throw new InvalidDataException(LookupMessage(ProbeMessage.MaterialsNotShared, string.Join(", ", paths)));
            if (Path.GetFileName(paths.First()).StartsWith(ROCK_PREFIX, StringComparison.Ordinal) && !first.Contains(EXISTING_STONE))
                throw new InvalidDataException(LookupMessage(ProbeMessage.MaterialsNotShared, EXISTING_STONE));
        }
        Debug.Log(LookupMessage(ProbeMessage.Success));
    }
    #endregion

    #region Private Methods
    private static string[] GetMaterials(string path) => AssetDatabase.LoadAssetAtPath<GameObject>(path).GetComponentsInChildren<Renderer>()
        .SelectMany(renderer => renderer.sharedMaterials).Select(AssetDatabase.GetAssetPath).Distinct().OrderBy(asset => asset).ToArray();

    private static void VerifyModel(string path, float expectedHeight)
    {
        var model = AssetDatabase.LoadAssetAtPath<GameObject>(path);
        if (model == null) throw new InvalidDataException(LookupMessage(ProbeMessage.MissingAsset, path));
        var heights = model.GetComponentsInChildren<MeshFilter>().SelectMany(filter => filter.sharedMesh.vertices.Select(vertex => filter.transform.TransformPoint(vertex).y)).ToArray();
        var bottom = heights.Min();
        var top = heights.Max();
        if (model.transform.position != Vector3.zero || Mathf.Abs(bottom) > HEIGHT_TOLERANCE_METERS || Mathf.Abs(top - expectedHeight) > HEIGHT_TOLERANCE_METERS)
            throw new InvalidDataException(LookupMessage(ProbeMessage.IncorrectBounds, path, bottom, top, expectedHeight));
    }
    #endregion
}