// Assets/Editor/TerpPilotBridge.cs. Editor only. No socket, reflection, console or script evaluation.
#if UNITY_EDITOR
using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.Compilation;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace TerpPilot
{
    [InitializeOnLoad]
    static class Bridge
    {
        [Serializable]
        class Edit
        {
#pragma warning disable 0649 // Deserialized by Unity
            public string op, name, other, kind, field, source, mode, text;
            public float x, y, z, value;
            [NonSerialized] public GameObject target, from;
        }
        [Serializable]
        sealed class Request : Edit
        {
            public string id, root;
            public long until;
            public Edit[] steps;
#pragma warning restore 0649
        }
        [Serializable]
        sealed class Reply { public string said, wrong; }

        static readonly string Root = Path.GetDirectoryName(Application.dataPath);
        static readonly string Box;
        static string error;
        static double next;
        static bool busy;

        static Bridge()
        {
            if (Application.isBatchMode || AssetDatabase.IsAssetImportWorkerProcess()) return;
            var home = Environment.GetEnvironmentVariable("LOCALAPPDATA");
            if (String.IsNullOrEmpty(home)) return;
            string parent = Path.Combine(home, "TerpPilot", "Editors", System.Diagnostics.Process.GetCurrentProcess().Id.ToString());
            string key = Guid.NewGuid().ToString("N");
            Box = Directory.CreateDirectory(Path.Combine(parent, key)).FullName;
            File.WriteAllText(Path.Combine(parent, "ready"), key);
            Application.logMessageReceived += OnLog;
            CompilationPipeline.assemblyCompilationFinished += (assembly, messages) => {
                foreach (var m in messages)
                    if (m.type == CompilerMessageType.Error) Report(m.file, m.line, m.message);
            };
            EditorApplication.update += Tick;
        }

        static void Report(string file, int line, string message)
        {
            string text = message.Split('\n')[0];
            error = (String.IsNullOrEmpty(file) ? "" : Path.GetFileName(file) + ", line " + line + ": ")
                    + text.Substring(0, Math.Min(300, text.Length));
        }

        static void OnLog(string text, string stack, LogType type)
        {
            if (type != LogType.Error && type != LogType.Exception && type != LogType.Assert) return;
            var at = Regex.Match(stack ?? "", @"\(at (Assets[/\\][^:\n]+):(\d{1,8})\)");
            if (at.Success) Report(at.Groups[1].Value, Int32.Parse(at.Groups[2].Value), text);
            else if (error == null) Report(null, 0, text);
        }

        static void Tick()
        {
            if (busy || EditorApplication.timeSinceStartup < next || EditorApplication.isCompiling || EditorApplication.isUpdating) return;
            next = EditorApplication.timeSinceStartup + .05;
            var ask = Path.Combine(Box, "ask");
            if (!File.Exists(ask)) return;
            busy = true;
            var work = Path.Combine(Box, "reading");
            try
            {
                File.Move(ask, work);
                if (new FileInfo(work).Length > 8192) return;
                var r = JsonUtility.FromJson<Request>(File.ReadAllText(work));
                if (r == null || !Regex.IsMatch(r.id ?? "", @"\A[a-f0-9]{32}\z")) return;
                var answer = new Reply();
                try
                {
                    var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                    Require(r.until >= now && r.until <= now + 12 && String.Equals(Path.GetFullPath(r.root), Path.GetFullPath(Root), StringComparison.OrdinalIgnoreCase), "Old request or wrong project.");
                    answer.said = Do(r);
                }
                catch (Exception ex) { answer.wrong = ex.Message; }
                var path = Path.Combine(Box, r.id + ".say");
                File.WriteAllText(path + ".tmp", JsonUtility.ToJson(answer));
                File.Move(path + ".tmp", path);
            }
            catch (IOException) { /* The sender can cancel before the rename. Never retry a claimed request. */ }
            catch (ArgumentException) { /* Invalid JSON. */ }
            finally { busy = false; File.Delete(work); }
        }

        static void Require(bool ok, string message)
        {
            if (!ok) throw new InvalidOperationException(message);
        }

        static string Name(string s)
        {
            Require(Regex.IsMatch(s ?? "", @"\A[A-Za-z0-9]{1,64}\z") && !Regex.IsMatch(s, @"(?i)^(con|prn|aux|nul|com\d|lpt\d)$"), "Use a short name with letters and numbers.");
            return s;
        }

        static bool Matches(string actual, string wanted)
        {
            return String.Equals(actual.Replace(" ", "").Replace("_", "").Replace("-", ""), wanted, StringComparison.OrdinalIgnoreCase);
        }

        static string Kind(GameObject o)
        {
            var light = o.GetComponent(typeof(Light)) as Light;
            if (light != null) return light.type == LightType.Point ? "pointlight" : light.type == LightType.Spot ? "spotlight" : "light";
            if (o.GetComponent(typeof(Camera)) != null) return "camera";
            if (o.GetComponent(typeof(SpriteRenderer)) != null) return "sprite";
            var mesh = o.GetComponent(typeof(MeshFilter)) as MeshFilter;
            return mesh == null || mesh.sharedMesh == null ? "" : mesh.sharedMesh.name.ToLowerInvariant();
        }

        static bool Tinted(GameObject o, string tint)
        {
            var light = o.GetComponent(typeof(Light)) as Light;
            var sprite = o.GetComponent(typeof(SpriteRenderer)) as SpriteRenderer;
            Color c;
            if (light != null) c = light.color;
            else if (sprite != null) c = sprite.color;
            else
            {
                var renderers = o.GetComponents<Renderer>();
                if (renderers.Length != 1 || renderers[0].sharedMaterials.Length != 1) return false;
                var m = renderers[0].sharedMaterial;
                if (m == null || (!m.HasProperty("_Color") && !m.HasProperty("_BaseColor"))) return false;
                c = m.color;
            }
            if (tint == "red") return c.r > 2 * Math.Max(c.g, c.b);
            if (tint == "green") return c.g > 2 * Math.Max(c.r, c.b);
            return tint == "blue" && c.b > 2 * Math.Max(c.r, c.g);
        }

        static bool IsLabel(Component c)
        {
            return c != null && (c is TextMesh || c.GetType().FullName == "UnityEngine.UI.Text" ||
                c.GetType().FullName == "TMPro.TextMeshProUGUI" || c.GetType().FullName == "TMPro.TextMeshPro");
        }

        static SerializedProperty LabelOf(GameObject obj)
        {
            var labels = obj.GetComponents<Component>().Where(IsLabel).ToArray();
            Require(labels.Length == 1, "Name one text component.");
            var serialized = new SerializedObject(labels[0]);
            var text = serialized.FindProperty("m_Text") ?? serialized.FindProperty("m_text");
            Require(text != null, "Unsupported text component.");
            return text;
        }

        static bool Called(GameObject obj, string wanted)
        {
            var name = obj.name.Replace(" ", "").Replace("_", "").Replace("-", "");
            if (!wanted.StartsWith(name, StringComparison.OrdinalIgnoreCase) && !wanted.EndsWith(name, StringComparison.OrdinalIgnoreCase)) return false;
            string kind = Kind(obj);
            if (kind != "" && (Matches(name + kind, wanted) || Matches(kind + name, wanted))) return true;
            if (kind.EndsWith("light") && (Matches(name + "light", wanted) || Matches("light" + name, wanted))) return true;
            if (obj.GetComponents<Component>().Any(IsLabel) &&
                (Matches(name + "label", wanted) || Matches("label" + name, wanted) ||
                Matches(name + "text", wanted) || Matches("text" + name, wanted))) return true;
            if (obj.GetComponent(typeof(ParticleSystem)) == null) return false;
            return Matches(name + "particles", wanted) || Matches("particles" + name, wanted) ||
                Matches(name + "particlesystem", wanted) || Matches("particlesystem" + name, wanted) ||
                Matches(name + "particleeffect", wanted) || Matches("particleeffect" + name, wanted);
        }

        static GameObject ObjectIn(Scene scene, string name, bool unused = false, GameObject other = null)
        {
            Require(!String.IsNullOrEmpty(name), "Say which object.");
            var all = scene.GetRootGameObjects().SelectMany(o => o.GetComponentsInChildren<Transform>(true)).Select(t => t.gameObject);
            var hits = name == "@" ? Selection.gameObjects.Where(o => o.scene == scene) : all.Where(o => Matches(o.name, name) || (!unused && Called(o, name)));
            if (!unused && name.StartsWith("#"))
            {
                var parts = name.Substring(1).Split('|');
                var d = parts[0].Split(':');
                if (d[0] == "other")
                {
                    string kind = other != null ? Kind(other) : "";
                    bool anyLight = d[1] == "light" && kind.EndsWith("light");
                    Require(kind != "" && (d[1] == "one" || d[1] == "" || kind == d[1] || anyLight), "Which other object?");
                    hits = all.Where(o => o != other && (anyLight ? Kind(o).EndsWith("light") : Kind(o) == kind));
                }
                else
                {
                    Require(d.Length == 3, "Unknown description.");
                    hits = all.Where(o => (d[1] == "object" || d[1] == "one" || Kind(o) == d[1] ||
                        (d[1] == "light" && o.GetComponent(typeof(Light)) != null) ||
                        (d[1] == "mesh" && o.GetComponent(typeof(MeshFilter)) != null)) && (d[2] == "" || Tinted(o, d[2])));
                    if (d[0] != "")
                    {
                        var candidates = hits.ToArray();
                        Require(candidates.Length > 0, "No matching object.");
                        Func<GameObject,float> coordinate = o => d[0] == "left" || d[0] == "right" ? o.transform.position.x : o.transform.position.y;
                        float edge = d[0] == "left" || d[0] == "bottom" ? candidates.Min(coordinate) : candidates.Max(coordinate);
                        hits = candidates.Where(o => Mathf.Approximately(coordinate(o), edge));
                    }
                    if (parts.Length == 2) hits = hits.Where(o => Matches(o.name, parts[1]));
                }
            }
            var found = hits.Take(2).ToArray();
            Require(unused ? found.Length == 0 : found.Length == 1, unused ? "That object name is taken." : "Name one unique object or select just one.");
            return unused ? null : found[0];
        }

        static string Asset(string name, string type, string extension)
        {
            var paths = AssetDatabase.FindAssets("t:" + type, new[] { "Assets" }).Select(AssetDatabase.GUIDToAssetPath)
                .Where(p => p.StartsWith("Assets/", StringComparison.Ordinal) && p.EndsWith(extension, StringComparison.OrdinalIgnoreCase) && Matches(Path.GetFileNameWithoutExtension(p), name)).Take(2).ToArray();
            Require(paths.Length == 1, "I need exactly one " + type + " called " + name + ".");
            return paths[0];
        }

        static string Fresh(string name, string ext)
        {
            string path = "Assets/" + Name(name) + ext;
            Require(!File.Exists(path) && !File.Exists(path + ".meta") && !Directory.Exists(path), "I won't replace an asset.");
            return path;
        }

        static string Do(Request r)
        {
            switch (r.op)
            {
                case "status": return EditorApplication.isPlaying ? "Playing." : "Stopped.";
                case "errors": return error ?? "none";
                case "play": case "stop":
                    EditorApplication.isPlaying = r.op == "play";
                    return "Requested.";
            }
            Require(!EditorApplication.isPlayingOrWillChangePlaymode, "Stop play mode before editing.");
            Require(SceneManager.sceneCount == 1 && PrefabStageUtility.GetCurrentPrefabStage() == null, "Open just one scene outside Prefab Mode.");
            var scene = SceneManager.GetActiveScene();
            switch (r.op)
            {
                case "save":
                    Require(scene.path.StartsWith("Assets/", StringComparison.Ordinal) && EditorSceneManager.SaveScene(scene) && !scene.isDirty, "Save the scene under Assets first.");
                    return "Saved " + scene.path;
                case "new": case "open":
                    Require(!scene.isDirty, "Save your scene first; I won't discard changes.");
                    string path = r.op == "new" ? Fresh(r.name, ".unity") : Asset(r.name, "Scene", ".unity");
                    if (r.op == "new")
                        Require(EditorSceneManager.SaveScene(EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single), path), "I could not save the new scene.");
                    else EditorSceneManager.OpenScene(path, OpenSceneMode.Single);
                    Require(SceneManager.GetActiveScene().path == path, "That scene didn't open.");
                    return "Open scene: " + path;
                case "build": return Build(scene);
                case "inspectTexture": case "texture": return Texture(r);
                case "get": return Property(ObjectIn(scene, r.name), r);
                case "select":
                    var target = ObjectIn(scene, r.name);
                    Selection.activeGameObject = target;
                    Require(Selection.activeGameObject == target, "Selection didn't change.");
                    return "Selected " + target.name;
                case "prefab":
                    var original = ObjectIn(scene, r.name);
                    var file = Fresh(String.IsNullOrEmpty(r.other) ? original.name : r.other, ".prefab");
                    Require(PrefabUtility.SaveAsPrefabAsset(original, file) != null && AssetDatabase.LoadAssetAtPath<GameObject>(file) != null, "Prefab not saved.");
                    return "Saved " + file;
            }
            Edit[] edits = r.op == "batch" ? r.steps : new Edit[] {r};
            Require(edits != null && edits.Length >= 1 && edits.Length <= 6, "Too many changes at once.");
            // Descriptions refer to the scene as it was when he asked. A first
            // move or material change can change which cube is leftmost or red.
            foreach (var edit in edits)
            {
                if (edit.name != null && edit.name.StartsWith("#")) edit.target = ObjectIn(scene, edit.name);
                if (edit.source != null && edit.source.StartsWith("#") && !edit.source.StartsWith("#other:"))
                    edit.from = ObjectIn(scene, edit.source);
            }
            var selected = Selection.objects;
            Undo.IncrementCurrentGroup();
            int group = Undo.GetCurrentGroup();
            try
            {
                Undo.SetCurrentGroupName("TerpPilot");
                GameObject previous = null;
                var answers = new string[edits.Length];
                for (int i = 0; i < edits.Length; ++i)
                {
                    var change = edits[i];
                    if (change.op == "key" && r.op == "key") answers[i] = Binding(change);
                    else if (change.op == "add" || change.op == "spawn")
                    {
                        previous = Create(scene, change);
                        answers[i] = "Created " + previous.name;
                    }
                    else
                    {
                        if (previous == null || change.name != "@") previous = change.target ?? ObjectIn(scene, change.name);
                        if (!String.IsNullOrEmpty(change.source) && change.from == null)
                            change.from = ObjectIn(scene, change.source, false, previous);
                        answers[i] = Change(scene, previous, change);
                    }
                }
                Undo.FlushUndoRecordObjects();
                Undo.CollapseUndoOperations(group);
                return String.Join(". ", answers);
            }
            catch
            {
                Undo.FlushUndoRecordObjects();
                Undo.RevertAllDownToGroup(group);
                Selection.objects = selected;
                throw;
            }
            finally { Undo.IncrementCurrentGroup(); }
        }

        static string Change(Scene scene, GameObject obj, Edit r)
        {
            switch (r.op)
            {
                case "rename":
                    ObjectIn(scene, Name(r.other), true);
                    Undo.RecordObject(obj, "Rename " + obj.name);
                    obj.name = r.other;
                    Require(obj.name == r.other, "Rename not verified.");
                    Changed(obj);
                    return "Renamed to " + obj.name;
                case "component":
                    Type part = ComponentType(r.kind);
                    Require(obj.GetComponent(part) == null, "That component is already there.");
                    Undo.AddComponent(obj, part);
                    Require(obj.GetComponent(part) != null, "Could not add that component.");
                    return obj.name + " has a " + part.Name;
                case "material":
                    var renderer = One<Renderer>(obj);
                    Require(renderer.sharedMaterials.Length == 1, "Name a renderer with one material slot.");
                    Material mat;
                    if (String.IsNullOrEmpty(r.source))
                        mat = AssetDatabase.LoadAssetAtPath<Material>(Asset(Name(r.other), "Material", ".mat"));
                    else
                    {
                        var source = One<Renderer>(r.from);
                        Require(source.sharedMaterials.Length == 1, "The source has more than one material.");
                        mat = source.sharedMaterial;
                    }
                    Require(mat != null, "Missing material.");
                    Undo.RecordObject(renderer, "Assign material");
                    renderer.sharedMaterial = mat;
                    Changed(renderer);
                    Require(renderer.sharedMaterial == mat, "Check the material slot.");
                    return obj.name + " material: " + renderer.sharedMaterial.name;
                case "text":
                    if (!String.IsNullOrEmpty(r.source)) r.text = LabelOf(r.from).stringValue;
                    Require(!String.IsNullOrEmpty(r.text) && r.text.Length <= 160, "Use a short label.");
                    var text = LabelOf(obj);
                    var serialized = text.serializedObject;
                    text.stringValue = r.text;
                    serialized.ApplyModifiedProperties();
                    serialized.Update();
                    Require(text.stringValue == r.text, "Check the label in the Inspector.");
                    return obj.name + " text: " + text.stringValue;
                case "set": case "transform": return Property(obj, r);
                default: throw new InvalidOperationException("Unknown editor operation.");
            }
        }

        // Legacy Input Manager. Never edit a package asset, a duplicate axis, or an analog axis.
        static string Binding(Edit r)
        {
            Require(Regex.IsMatch(r.other ?? "", @"\A([A-Z]|Space|Enter|Tab|Escape)\z"), "Unsupported key.");
            var settings = AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/InputManager.asset");
            Require(settings.Length == 1, "Open a project using Input Manager.");
            var so = new SerializedObject(settings[0]);
            var axes = so.FindProperty("m_Axes");
            SerializedProperty positive = null;
            for (int i = 0; i < axes.arraySize; ++i)
            {
                var item = axes.GetArrayElementAtIndex(i);
                if (!Matches(item.FindPropertyRelative("m_Name").stringValue, r.name)) continue;
                Require(positive == null && item.FindPropertyRelative("type").intValue == 0, "Name a unique keyboard axis.");
                positive = item.FindPropertyRelative("positiveButton");
            }
            Require(positive != null, "No such keyboard axis.");
            string key = r.other == "Enter" ? "return" : r.other.ToLowerInvariant();
            positive.stringValue = key;
            so.ApplyModifiedProperties();
            so.Update();
            Require(positive.stringValue == key, "Check Input Manager.");
            return r.name + " positive button: " + positive.stringValue;
        }

        static void Changed(UnityEngine.Object target)
        {
            if (PrefabUtility.IsPartOfPrefabInstance(target)) PrefabUtility.RecordPrefabInstancePropertyModifications(target);
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
        }

        static Type ComponentType(string kind)
        {
            switch (kind)
            {
                case "rigidbody": return typeof(Rigidbody);
                case "boxcollider": return typeof(BoxCollider);
                case "spherecollider": return typeof(SphereCollider);
                case "capsulecollider": return typeof(CapsuleCollider);
                case "camera": return typeof(Camera);
                case "light": return typeof(Light);
                case "audiosource": return typeof(AudioSource);
                case "particlesystem": return typeof(ParticleSystem);
                default: throw new InvalidOperationException("Unsupported component.");
            }
        }

        static GameObject Create(Scene scene, Edit r)
        {
            string name = Name(String.IsNullOrEmpty(r.other) ? r.name : r.other);
            ObjectIn(scene, name, true);
            GameObject obj;
            if (r.op == "spawn")
            {
                string asset = Asset(r.name, "Prefab", ".prefab");
                obj = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(asset), scene);
            }
            else switch (r.kind)
            {
                case "empty": obj = new GameObject(name); break;
                case "particlesystem": obj = new GameObject(name, typeof(ParticleSystem)); break;
                case "camera": obj = new GameObject(name, typeof(Camera)); break;
                case "light": case "pointlight": obj = new GameObject(name, typeof(Light)); break;
                case "cube": obj = GameObject.CreatePrimitive(PrimitiveType.Cube); break;
                case "sphere": obj = GameObject.CreatePrimitive(PrimitiveType.Sphere); break;
                case "cylinder": obj = GameObject.CreatePrimitive(PrimitiveType.Cylinder); break;
                case "capsule": obj = GameObject.CreatePrimitive(PrimitiveType.Capsule); break;
                case "plane": obj = GameObject.CreatePrimitive(PrimitiveType.Plane); break;
                case "quad": obj = GameObject.CreatePrimitive(PrimitiveType.Quad); break;
                default: throw new InvalidOperationException("Unsupported object.");
            }
            Require(obj != null && obj.scene == scene, "The object was not created in the active scene.");
            Undo.RegisterCreatedObjectUndo(obj, "Create " + name);
            obj.name = name;
            Changed(obj);
            Selection.activeGameObject = obj;
            Require(obj.name == name, "Could not verify the new name.");
            return obj;
        }

        static T One<T>(GameObject obj) where T : Component
        {
            var parts = obj.GetComponents<T>();
            Require(parts.Length == 1, obj.name + " needs exactly one " + typeof(T).Name);
            return parts[0];
        }

        static string Scalar<T>(GameObject obj, Edit r, Func<T,float> get, Action<T,float> set, float min, float max, bool flag = false) where T : Component
        {
            var part = One<T>(obj);
            if (r.op != "get")
            {
                Require(!flag || String.IsNullOrEmpty(r.mode), "On or off only.");
                if (!String.IsNullOrEmpty(r.source)) r.value = get(One<T>(r.from));
                else if (r.mode == "times") r.value *= get(part);
                else if (r.mode == "by") r.value += get(part);
                Require(r.op == "set" && r.value >= min && r.value <= max && (!flag || r.value == 0 || r.value == 1), "Invalid value for " + r.field);
                Undo.RecordObject(part, "Set " + r.field);
                set(part, r.value);
                Changed(part);
                Require(Mathf.Approximately(get(part), r.value), "Unity did not keep that exact value. Check the Inspector.");
            }
            return obj.name + " " + r.field + ": " + (flag ? (get(part) == 1 ? "on" : "off") : get(part).ToString(CultureInfo.InvariantCulture));
        }

        static string Property(GameObject o, Edit r)
        {
            switch (r.field)
            {
                case "mass": return Scalar<Rigidbody>(o, r, p => p.mass, (p,v) => p.mass = v, .0001f, 1000000);
                case "gravity": return Scalar<Rigidbody>(o, r, p => p.useGravity ? 1 : 0, (p,v) => p.useGravity = v == 1, 0, 1, true);
                case "kinematic": return Scalar<Rigidbody>(o, r, p => p.isKinematic ? 1 : 0, (p,v) => p.isKinematic = v == 1, 0, 1, true);
                case "trigger": return Scalar<Collider>(o, r, p => p.isTrigger ? 1 : 0, (p,v) => p.isTrigger = v == 1, 0, 1, true);
                case "radius": return Scalar<SphereCollider>(o, r, p => p.radius, (p,v) => p.radius = v, 0, 1000000);
                case "fov": return Scalar<Camera>(o, r, p => p.fieldOfView, (p,v) => p.fieldOfView = v, 1, 179);
                case "intensity": return Scalar<Light>(o, r, p => p.intensity, (p,v) => p.intensity = v, 0, 1000000);
                case "range": return Scalar<Light>(o, r, p => p.range, (p,v) => p.range = v, .01f, 1000000);
                case "volume": return Scalar<AudioSource>(o, r, p => p.volume, (p,v) => p.volume = v, 0, 1);
                case "pitch": return Scalar<AudioSource>(o, r, p => p.pitch, (p,v) => p.pitch = v, -3, 3);
                case "speed": return Scalar<ParticleSystem>(o, r, p => p.main.simulationSpeed, (p,v) => { var main = p.main; main.simulationSpeed = v; }, 0, 100);
                case "amount": return Scalar<ParticleSystem>(o, r, p => p.main.maxParticles, (p,v) => { var main = p.main; main.maxParticles = (int)v; }, 1, 1000000);
                case "lifetime":
                    Require(One<ParticleSystem>(o).main.startLifetime.mode == ParticleSystemCurveMode.Constant, "Use a constant lifetime first.");
                    return Scalar<ParticleSystem>(o, r, p => p.main.startLifetime.constant, (p,v) => { var main = p.main; main.startLifetime = v; }, .001f, 10000);
                case "position": case "offset": case "scale": case "rotation": break;
                default: throw new InvalidOperationException("Unknown property.");
            }
            var t = o.transform;
            bool scale = r.field == "scale", rotate = r.field == "rotation";
            if (r.op != "get")
            {
                var v = new Vector3(r.x, r.y, r.z);
                if (!String.IsNullOrEmpty(r.source))
                {
                    var source = r.from.transform;
                    v = scale ? source.localScale : rotate ? source.eulerAngles : source.position;
                }
                else if (scale && r.mode == "times") v = t.localScale * r.value;
                else if (r.field == "offset") v += t.position;
                Require(r.op == "transform" && v.sqrMagnitude <= 3e12f, "Invalid coordinates.");
                Undo.RecordObject(t, "Move " + o.name);
                if (scale) t.localScale = v;
                else if (rotate) t.eulerAngles = v;
                else t.position = v;
                Changed(t);
                Require(rotate ? Quaternion.Angle(Quaternion.Euler(v), t.rotation) < .1f : (scale ? t.localScale : t.position) == v, "Check the transform in Unity.");
            }
            return o.name + " " + r.field + ": " + (scale ? t.localScale : rotate ? t.eulerAngles : t.position).ToString("G6");
        }

        static string Texture(Request r)
        {
            string path = Asset(r.name, "Texture2D", "");
            var t = AssetImporter.GetAtPath(path) as TextureImporter;
            Require(t != null, "That is not a texture import.");
            Require(r.field == "mipmaps" || r.field == "readable" || r.field == "srgb", "Unknown import setting.");
            if (r.op == "texture")
            {
                Require(r.value == 0 || r.value == 1, "Choose on or off.");
                if (r.field == "mipmaps") t.mipmapEnabled = r.value == 1;
                else if (r.field == "readable") t.isReadable = r.value == 1;
                else t.sRGBTexture = r.value == 1;
                t.SaveAndReimport();
                t = (TextureImporter)AssetImporter.GetAtPath(path);
            }
            bool current = r.field == "mipmaps" ? t.mipmapEnabled : r.field == "readable" ? t.isReadable : t.sRGBTexture;
            Require(r.op != "texture" || current == (r.value == 1), "Unity did not keep that import setting.");
            return path + " " + r.field + (current ? " on" : " off");
        }

        static string Build(Scene scene)
        {
            Require(!scene.isDirty && scene.path.StartsWith("Assets/", StringComparison.Ordinal), "Save this scene before building.");
            Require(EditorUserBuildSettings.activeBuildTarget == BuildTarget.StandaloneWindows64, "Switch the build target to Windows x64 first.");
            string folder = Path.Combine(Root, "Builds", Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(folder);
            string path = Path.Combine(folder, "Game.exe");
            var report = BuildPipeline.BuildPlayer(new[] { scene.path }, path, BuildTarget.StandaloneWindows64, BuildOptions.None);
            Require(report.summary.result == BuildResult.Succeeded && File.Exists(path) && new FileInfo(path).Length > 0, "No successful Windows build. Check the Console.");
            return "Windows build: " + path;
        }
    }
}
#endif
