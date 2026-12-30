// Compile WITH the shipped editor script. This is a little scene and the subset of
// Unity's API it touches, not the reference assemblies used in the separate compiler check.
using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Web.Script.Serialization;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEditor.Compilation;
using UnityEditor.Build.Reporting;
using Obj = UnityEngine.Object;

class Fixture
{
    public static readonly JavaScriptSerializer Json = new JavaScriptSerializer();
    public static readonly Dictionary<string, Scene> Scenes = new Dictionary<string, Scene>();
    public static readonly Dictionary<string, GameObject> Prefabs = new Dictionary<string, GameObject>();
    public static readonly Dictionary<string, TextureImporter> Textures = new Dictionary<string, TextureImporter>();
    public static string saved, built, imported;
    public static readonly Dictionary<string, Material> Materials = new Dictionary<string, Material>();
    public static readonly InputManager Input = new InputManager();
    static void Extended()
    {
        foreach (string name in new[] {"Red", "Blue", "Copper", "Stone"})
            Materials["Assets/" + name + ".mat"] = new Material {name = name, color = name == "Red" ? new Color(1,0,0) : name == "Blue" ? new Color(0,0,1) : new Color(1,1,1)};
        foreach (int side in new[] {-1, 1})
        {
            var box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            box.name = side < 0 ? "Alder" : "Birch";
            box.transform.position = new Vector3(side * 20, 0, 0);
            if (side > 0) box.transform.localScale = new Vector3(3, 3, 3);
            box.GetComponents<Renderer>().Single().sharedMaterial = Materials["Assets/" + (side < 0 ? "Red" : "Blue") + ".mat"];
            var light = new GameObject(side < 0 ? "Lamp" : "Torch", typeof(Light));
            light.GetComponents<Light>().Single().intensity = side < 0 ? 4 : 10;
            light.transform.position = new Vector3(side * 10, 0, 0);
        }
        new GameObject("Lens", typeof(Camera));
        new GameObject("Sparks", typeof(ParticleSystem));
        new GameObject("Banner", typeof(TextMesh));
    }
    public static void Main()
    {
        SceneManager.active = Scenes["Assets/Main.unity"] = new Scene { path = "Assets/Main.unity" };
        Textures["Assets/Art/Grass.png"] = new TextureImporter();
        var player = new GameObject("Player", typeof(Rigidbody), typeof(BoxCollider));
        new GameObject("Sun", typeof(Light));
        new GameObject("Main Camera", typeof(Camera));
        new GameObject("Music", typeof(AudioSource));
        new GameObject("Door");
        new GameObject("Twin"); new GameObject("Twin");
        Prefabs["Assets/Chest.prefab"] = player;
        Selection.activeGameObject = player;
        if (Environment.GetEnvironmentVariable("EDITOR_ROUNDS") == "1") Extended();
        SceneManager.active.isDirty = false;
        System.Runtime.CompilerServices.RuntimeHelpers.RunClassConstructor(typeof(TerpPilot.Bridge).TypeHandle);
        CompilationPipeline.Error();
        Snapshot();
        Console.WriteLine("ready");
        for (int n = 0; n < 30000; n++)
        {
            EditorApplication.Frame();
            if (File.Exists("undo.request"))
            {
                Undo.PerformUndo();
                Snapshot();
                File.Delete("undo.request");
            }
            System.Threading.Thread.Sleep(4);
        }
    }

    // Expose state independently of the response, before it becomes visible to Python.
    public static void Snapshot()
    {
        var d = new Dictionary<string,object>();
        var scene = SceneManager.active;
        d["scene"] = scene.path; d["saved"] = saved; d["built"] = built; d["imported"] = imported;
        d["playing"] = EditorApplication.isPlaying; d["selected"] = Selection.activeGameObject?.name;
        d["dirty"] = scene.isDirty; d["undo"] = Undo.history.Count;
        d["key.Jump"] = Input.positive;
        foreach (var path in Prefabs.Keys) d[path] = true;
        foreach (var item in Textures)
        {
            var t = item.Value;
            d["mipmaps"] = t.mipmapEnabled; d["readable"] = t.isReadable; d["srgb"] = t.sRGBTexture;
        }
        foreach (var o in scene.objects)
        {
            d[o.name] = o.kind;
            d[o.name + ".position"] = o.transform.position.Values;
            d[o.name + ".scale"] = o.transform.localScale.Values;
            d[o.name + ".rotation"] = o.transform.eulerAngles.Values;
            foreach (var component in o.GetComponents<Component>())
            {
                d[o.name + "." + component.GetType().Name] = true;
                if (component is Renderer)
                    d[o.name + ".material"] = ((Renderer)component).sharedMaterial?.name;
                if (component is TextMesh) d[o.name + ".text"] = ((TextMesh)component).text;
                if (component is ParticleSystem)
                {
                    var main = ((ParticleSystem)component).main;
                    d[o.name + ".simulationSpeed"] = main.simulationSpeed;
                    d[o.name + ".maxParticles"] = main.maxParticles;
                    d[o.name + ".startLifetime"] = main.startLifetime.constant;
                }
                foreach (var field in component.GetType().GetFields())
                    if (field.FieldType.IsPrimitive) d[o.name + "." + field.Name] = field.GetValue(component);
            }
        }
        File.WriteAllText("snapshot.json", Json.Serialize(d));
    }
}

namespace UnityEngine
{
    public enum LogType { Error, Exception, Assert }
    public enum PrimitiveType { Cube, Sphere, Capsule, Cylinder, Plane, Quad }
    public static class Application
    {
        public static string dataPath = Path.GetFullPath("Assets");
        public static bool isBatchMode;
        public static Action<string,string,LogType> logMessageReceived;
    }
    public static class JsonUtility
    {
        public static string ToJson(object o) { Fixture.Snapshot(); return Fixture.Json.Serialize(o); }
        public static T FromJson<T>(string s) { return Fixture.Json.Deserialize<T>(s); }
    }
    public class Object { public string name; }
    public class Component : Object { public GameObject gameObject; }
    public class Rigidbody : Component { public bool useGravity = true, isKinematic; public float mass = 1; }
    public class Collider : Component { public bool isTrigger; }
    public class BoxCollider : Collider {}
    public class SphereCollider : Collider { public float radius = .5f; }
    public class CapsuleCollider : Collider {}
    public class Camera : Component { public float fieldOfView = 60; }
    public struct Color
    {
        public float r, g, b;
        public Color(float r, float g, float b) { this.r=r; this.g=g; this.b=b; }
    }
    public enum LightType { Point, Spot }
    public class Light : Component { public float intensity = 1, range = 10; public Color color; public LightType type = LightType.Point; }
    public class Mesh : Object {}
    public class MeshFilter : Component { public Mesh sharedMesh; }
    public class Material : Object { public Color color; public bool HasProperty(string p) => p == "_Color"; }
    public class Renderer : Component { public Material sharedMaterial; public Material[] sharedMaterials => new[] {sharedMaterial}; }
    public class SpriteRenderer : Renderer { public Color color; }
    public class TextMesh : Component { public string text = "Start"; }
    public enum ParticleSystemCurveMode { Constant, Curve }
    public struct MinMaxCurve
    {
        public float constant;
        public ParticleSystemCurveMode mode;
        public static implicit operator MinMaxCurve(float v) => new MinMaxCurve { constant = v };
    }
    public class ParticleSystem : Component
    {
        public class MainModule
        {
            public float simulationSpeed = 1;
            public int maxParticles = 1000;
            public MinMaxCurve startLifetime = 5;
            public MainModule Copy() => (MainModule)MemberwiseClone();
        }
        public MainModule main = new MainModule();
    }
    public class AudioSource : Component { public float volume = 1, pitch = 1; }
    public class Transform : Component
    {
        public Vector3 position, localScale = new Vector3(1, 1, 1), eulerAngles;
        public Quaternion rotation => Quaternion.Euler(eulerAngles);
    }
    public class GameObject : Object
    {
        public string kind = "Empty";
        public Transform transform;
        public Scene scene = SceneManager.active;
        public new string name { get => base.name; set { base.name = value; transform.name = value; } }
        readonly List<Component> parts = new List<Component>();
        public GameObject(string label, params Type[] types)
        {
            transform = (Transform)Add(typeof(Transform)); name = label;
            scene.objects.Add(this);
            foreach (var type in types) Add(type);
        }
        public Component Add(Type t)
        {
            var c = (Component)Activator.CreateInstance(t); c.gameObject = this;
            parts.Add(c); scene.isDirty = true; return c;
        }
        public void Remove(Component c) => parts.Remove(c);
        public static GameObject CreatePrimitive(PrimitiveType t)
        {
            var o = new GameObject(t.ToString()) {kind = t.ToString()};
            ((MeshFilter)o.Add(typeof(MeshFilter))).sharedMesh = new Mesh {name=t.ToString()};
            o.Add(typeof(Renderer));
            if (t == PrimitiveType.Cube) o.Add(typeof(BoxCollider));
            if (t == PrimitiveType.Sphere) o.Add(typeof(SphereCollider));
            return o;
        }
        public Component GetComponent(Type t) => parts.FirstOrDefault(t.IsInstanceOfType);
        public T[] GetComponents<T>() => parts.OfType<T>().ToArray();
        public T[] GetComponentsInChildren<T>(bool includeInactive) => GetComponents<T>(); // all roots
    }
    public struct Vector3
    {
        public float x,y,z;
        public static Vector3 operator *(Vector3 a, float n) => new Vector3(a.x*n,a.y*n,a.z*n);
        public Vector3(float x,float y,float z) { this.x=x; this.y=y; this.z=z; }
        public float[] Values => new[] { x,y,z };
        public float sqrMagnitude => x*x+y*y+z*z;
        public static Vector3 operator +(Vector3 a, Vector3 b) => new Vector3(a.x+b.x,a.y+b.y,a.z+b.z);
        public static bool operator ==(Vector3 a, Vector3 b) => a.Equals(b);
        public static bool operator !=(Vector3 a, Vector3 b) => !a.Equals(b);
        public override bool Equals(object b) => b is Vector3 && Values.SequenceEqual(((Vector3)b).Values);
        public override int GetHashCode() => x.GetHashCode();
        public string ToString(string fmt) => String.Join(", ", Values.Select(x => x.ToString(fmt)));
    }
    public struct Quaternion
    {
        Vector3 euler;
        public static Quaternion Euler(Vector3 v) => new Quaternion {euler = v};
        public static float Angle(Quaternion a, Quaternion b) => a.euler == b.euler ? 0 : 180;
    }
    public static class Mathf { public static bool Approximately(float a,float b) => Math.Abs(a-b) < .0001; }
}
namespace UnityEngine.SceneManagement
{
    public class Scene
    {
        public string path = ""; public bool isDirty;
        public List<GameObject> objects = new List<GameObject>();
        public GameObject[] GetRootGameObjects() => objects.ToArray();
    }
    public static class SceneManager
    {
        public static Scene active;
        public static int sceneCount = 1;
        public static Scene GetActiveScene() => active;
    }
}
namespace UnityEditor.SceneManagement
{
    public enum NewSceneSetup { EmptyScene }
    public enum NewSceneMode { Single }
    public enum OpenSceneMode { Single }
    public static class PrefabStageUtility { public static object GetCurrentPrefabStage() => null; }
    public static class EditorSceneManager
    {
        public static bool SaveScene(Scene s, string path = "")
        {
            if (path != "") s.path = path;
            Fixture.Scenes[s.path] = s; Fixture.saved = s.path;
            File.WriteAllText(s.path, String.Join(",", s.objects.Select(o => o.name)));
            s.isDirty = false; return true;
        }
        public static void MarkSceneDirty(Scene s) { s.isDirty = true; }
        public static Scene NewScene(NewSceneSetup setup, NewSceneMode mode) => SceneManager.active = new Scene();
        public static Scene OpenScene(string path, OpenSceneMode mode) => SceneManager.active = Fixture.Scenes[path];
    }
}
namespace UnityEditor.Compilation
{
    public enum CompilerMessageType { Error }
    public class CompilerMessage { public CompilerMessageType type; public string file, message; public int line; }
    public static class CompilationPipeline
    {
        public static Action<string,CompilerMessage[]> assemblyCompilationFinished;
        public static void Error() => assemblyCompilationFinished("Game", new[] {new CompilerMessage {file="Assets/Player.cs", line=37, message="CS1002: ; expected"}});
    }
}
namespace UnityEditor.Build.Reporting
{
    public enum BuildResult { Succeeded, Failed }
    public class BuildReport { public BuildReport summary => this; public BuildResult result; }
}
namespace UnityEditor
{
    public class InitializeOnLoadAttribute : Attribute {}
    public static class EditorApplication
    {
        public static Action update;
        public static double timeSinceStartup;
        public static bool isCompiling, isUpdating;
        static bool playing, wanted;
        public static bool isPlaying { get => playing; set => wanted = value; }
        public static bool isPlayingOrWillChangePlaymode => playing || wanted;
        public static void Frame() { timeSinceStartup += .05; playing = wanted; update(); }
    }
    public static class Selection
    {
        public static GameObject activeGameObject;
        public static GameObject[] gameObjects => new[] { activeGameObject };
        public static Obj[] objects { get => gameObjects; set { activeGameObject = (GameObject)value[0]; } }
    }
    public static class Undo
    {
        public static readonly List<Action> history = new List<Action>();
        static int start;
        public static void IncrementCurrentGroup() { start = history.Count; }
        public static int GetCurrentGroup() => start;
        public static string title;
        public static void SetCurrentGroupName(string name) { title = name; }
        public static void FlushUndoRecordObjects() { pending = false; }
        static bool pending;
        public static void RevertAllDownToGroup(int group)
        {
            if (pending) throw new InvalidOperationException("Unflushed");
            while (history.Count > group) PerformUndo();
        }
        public static void CollapseUndoOperations(int group)
        {
            if (pending) throw new InvalidOperationException("Unflushed");
            var actions = history.Skip(group).Reverse().ToArray();
            history.RemoveRange(group, actions.Length);
            if (actions.Length > 0) history.Add(() => { foreach (var back in actions) back(); });
        }
        public static void PerformUndo()
        {
            var back = history.Last();
            history.RemoveAt(history.Count - 1);
            back();
        }
        public static void RecordObject(Obj target, string what)
        {
            pending = true;
            var fields = target.GetType().GetFields();
            var values = fields.Select(f => f.GetValue(target)).ToArray();
            var main = (target as ParticleSystem)?.main.Copy();
            history.Add(() => {
                for (int i = 0; i < fields.Length; i++) fields[i].SetValue(target, values[i]);
                if (main != null) ((ParticleSystem)target).main = main;
                if (target is GameObject) ((GameObject)target).name = target.name;
            });
        }
        public static void RegisterCreatedObjectUndo(Obj target, string what)
        {
            var obj = (GameObject)target;
            history.Add(() => obj.scene.objects.Remove(obj));
        }
        public static Component AddComponent(GameObject obj, Type type)
        {
            var c = obj.Add(type);
            history.Add(() => obj.Remove(c));
            return c;
        }
    }
    public class InputManager : Obj { public string positive = "space"; }
    public class SerializedProperty
    {
        public SerializedObject serializedObject;
        public int arraySize, intValue;
        public string stringValue;
        public readonly Dictionary<string, SerializedProperty> fields = new Dictionary<string, SerializedProperty>();
        public SerializedProperty GetArrayElementAtIndex(int i) => fields[i.ToString()];
        public SerializedProperty FindPropertyRelative(string name) => fields[name];
    }
    public class SerializedObject
    {
        readonly Obj target;
        readonly SerializedProperty value = new SerializedProperty(), axes = new SerializedProperty {arraySize=1};
        public SerializedObject(Obj o)
        {
            target = o;
            value.serializedObject = this;
            var axis = axes.fields["0"] = new SerializedProperty();
            axis.fields["m_Name"] = new SerializedProperty {stringValue="Jump"};
            axis.fields["type"] = new SerializedProperty();
            axis.fields["positiveButton"] = value;
            Update();
        }
        public SerializedProperty FindProperty(string n) => n == "m_Axes" ? axes : n == "m_Text" ? value : null;
        public void Update() { value.stringValue = target is TextMesh ? ((TextMesh)target).text : ((InputManager)target).positive; }
        public void ApplyModifiedProperties()
        {
            Undo.RecordObject(target, "serialized");
            if (target is TextMesh) ((TextMesh)target).text = value.stringValue;
            else ((InputManager)target).positive = value.stringValue;
        }
    }
    public static class AssetDatabase
    {
        public static bool IsAssetImportWorkerProcess() => false;
        public static string GUIDToAssetPath(string path) => path;
        public static string[] FindAssets(string filter, string[] folders)
        {
            if (filter == "t:Scene") return Fixture.Scenes.Keys.ToArray();
            if (filter == "t:Texture2D") return Fixture.Textures.Keys.ToArray();
            if (filter == "t:Prefab") return Fixture.Prefabs.Keys.ToArray();
            if (filter == "t:Material") return Fixture.Materials.Keys.ToArray();
            throw new ArgumentException(filter);
        }
        public static T LoadAssetAtPath<T>(string path) where T: Obj => typeof(T) == typeof(Material) ? Fixture.Materials[path] as T : Fixture.Prefabs[path] as T;
        public static Obj[] LoadAllAssetsAtPath(string path) => path == "ProjectSettings/InputManager.asset" ? new Obj[] { Fixture.Input } : new Obj[0];
    }
    public class AssetImporter { public static AssetImporter GetAtPath(string path) => Fixture.Textures[path]; }
    public class TextureImporter : AssetImporter
    {
        public bool mipmapEnabled = true, isReadable, sRGBTexture = true;
        public void SaveAndReimport() { Fixture.imported = Fixture.Textures.Single(t => t.Value == this).Key; }
    }
    public static class PrefabUtility
    {
        public static bool IsPartOfPrefabInstance(Obj target) => target is GameObject && ((GameObject)target).kind == "Prefab";
        public static void RecordPrefabInstancePropertyModifications(Obj target) { if (!IsPartOfPrefabInstance(target)) throw new ArgumentException(); }
        public static GameObject SaveAsPrefabAsset(GameObject obj, string path)
        {
            File.WriteAllText(path, obj.name); return Fixture.Prefabs[path] = obj;
        }
        public static Obj InstantiatePrefab(Obj asset, Scene scene) => new GameObject(asset.name) {kind="Prefab", scene=scene};
    }
    public enum BuildTarget { StandaloneWindows64 }
    public enum BuildOptions { None }
    public static class EditorUserBuildSettings { public static BuildTarget activeBuildTarget = BuildTarget.StandaloneWindows64; }
    public static class BuildPipeline
    {
        public static BuildReport BuildPlayer(string[] scenes, string path, BuildTarget target, BuildOptions options)
        {
            Fixture.built = scenes.Single();
            File.WriteAllText(path, Fixture.built);
            return new BuildReport {result=BuildResult.Succeeded};
        }
    }
}
