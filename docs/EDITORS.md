# Unity and Unreal on Windows — preview

**Not tested in either real editor.** The behavior tests run the installed scripts against small substitutes for the Unity and Unreal APIs. They do not verify compilation in your editor, a licensed play session, reload, import, native undo, save, a working game build or speech recognition. Unreal uses Epic's experimental Python API. Use disposable copies first.

## Connect one project

Use a trusted project. Play, importing, opening assets and building can run **that project's own code**. Open Unity via Hub with its project path, or Unreal Editor with its `.uproject` file. Keep the editor in front. Speak English, one request at a time, or type with **Ctrl+Alt+K**. No model is needed for these commands.

Say **“Install your editor helper.”** Check the project and file on the card. One yes writes one editor script:

- Unity: `Assets/Editor/TerpPilotBridge.cs`. Give Unity focus and wait for compilation. With auto-refresh off, use **Assets → Refresh**. Use a standard project with the 3D physics, particles, text and audio modules and no custom assembly definition enclosing this Editor folder.
- Unreal: `Content/Python/init_unreal.py`. Under **Edit → Plugins**, enable **Python Editor Script Plugin** and **Editor Scripting Utilities** yourself. Restart Unreal after installing. If you already have an `init_unreal.py` there, TerpPilot refuses to replace it.

If you ask for a change before installing, that first yes installs only. Repeat the request when the editor is ready. **“Take your helper out of this project”** asks before deleting only the unchanged script. Restart to unload it. Like other project files the script may be included in version control; check before sharing. Without it you can still ask about errors in the log and find project files.

The scripts accept a fixed set of operations, not code, file paths to execute or arbitrary property names. No listening port. Each editor session uses a fresh folder under `%LOCALAPPDATA%\TerpPilot\Editors`. This is not a security boundary against other programs running as your Windows user. A stopped or timed-out request may already have been taken by the editor: check before repeating, especially for a build. Save work first; use the editor's Undo for object edits, not for files, imports or builds.

**Upgrading?** Use the previous version to take its helper out before installing the new one. TerpPilot will not overwrite an older or edited file.

## Try a scene edit

- “Move the leftmost cube up 4 units and double its size.” “Make the red cube a bit bigger.” Bigger adds a quarter; smaller takes off a fifth. Say a percentage for finer control.
- “Make Gate the same size as the other cube.” “Copy the material from Wall to Gate.” Say which property to copy. The other cube must be unique. Material assignment needs one renderer or mesh with one slot and a unique material in the project.
- “Set Banner text to Game Over.” Use an existing Unity TextMesh, UI Text or TextMeshPro component, or Unreal Text Render, not a widget Blueprint.
- **Unity:** “Spawn the Chest prefab as Prize at 1, 2, 3.” “Add a particle system to Jet and double its simulation speed.” Also supports maximum particles and constant start lifetime. “Bind Jump to J in the Input Manager” changes the positive button of an existing unique keyboard axis, not the new Input System.
- **Unreal:** “Add the Pickup Blueprint as Prize at 1, 2, 3.” “Make Sparks play twice as fast” changes the time dilation of an existing Cascade particle component, not Niagara. “Bind Jump to J in the Controls mapping context” changes an existing unique Enhanced Input mapping. Save the asset in Unreal to keep it.

Positions mean world axes, not the screen: right is positive X in Unity and positive Y in Unreal. Red, green and blue mean the dominant tint, not the final rendered colour. For Unreal meshes expose a single tint or base colour vector parameter. Use a name when a description is tied.

A request can combine up to six scene edits. “It” follows the last target within the request. The helper checks values as it edits and groups the changes for one editor Undo. A failed step should roll back the group. Check this in the disposable project before relying on it. Ask separately about input, importing, saving prefab files, play and builds.

## Five-minute Unity check

Use an already-open disposable 3D project, one saved `Main` scene outside Prefab Mode, and an imported texture named `Grass.png` with mipmaps on. Use **Windows x64** as the active build target. Start with no helper. Allow extra time for compilation or a first build. These are steps to verify, not a report that they passed.

1. **0:00** — “Install your editor helper.” Say no. Confirm the file is absent. Ask again, check the project and say yes. Wait for compilation. No new Console error should mention the helper.
2. **1:00** — “Create a cube named Crate.” “Rename it to Box.” “Move Box to 1, 2, -3.” Check the Hierarchy and Transform. Press Ctrl+Z in Unity; verify the old position. Ctrl+Y should restore the new one.
3. **2:00** — “Add a rigid body to Box.” “Set the mass of Box to 2.5.” “What is the mass of Box?” Compare the answer with the Inspector. “Save Box as a prefab called Parcel.” Check `Assets/Parcel.prefab`. “Instantiate the Parcel prefab as Gift.” Check the new linked instance in the Hierarchy.
4. **3:00** — “Disable mipmaps for Grass.” Inspect **Generate Mip Maps** after reimport. “Save the scene.” “Create a new scene named Garage.” “Open the Main scene.” Verify Box and Gift survived. “Enter play mode.” Wait for the Play button to turn on. “Stop the game.” Check that it goes off.
5. **4:00** — Create a **new** `Assets/Probe.cs` containing only `#error TP_PROBE` on line 1. Focus Unity and wait for compilation. “Show me the last compiler error.” Expect `Probe.cs`, line 1 and `TP_PROBE`. Remove only that test file and wait for a clean compile. “Build the game for Windows.” Check the separate approval. After completion check for a new nonempty `Builds/<unique folder>/Game.exe`. Only the current saved scene is built. Nothing is published.

## Five-minute Unreal check

Use a disposable local project with the plugins enabled, a saved level `Main`, no other dirty assets, and no startup script. Allow extra time for restart and shaders. Keep Play set to the selected viewport.

1. **0:00** — “Install your editor helper.” Check the project, say yes and restart. Check **Output Log** for Python errors.
2. **1:00** — “Spawn a point light named Lamp.” “Rename it to Torch.” “Move Torch to 10 20 30.” Verify the Outliner label and Details X/Y/Z. “Move it up 100 units.” Expect Z = 130, not Y.
3. **2:00** — “Set intensity on Torch to 500.” Check **Intensity**. “Create a camera actor called Eye.” “Set the FOV of Eye to 65.” Check **Field of View**. “Create a new level named Lobby” should refuse while the level has unsaved changes.
4. **3:00** — “Save the level.” “Create a new level named Lobby.” “Open level Main.” Check the light and camera are still there. If you have a unique actor Blueprint called Pickup, “Add the Pickup blueprint as Gem.” Check the instance, then save again.
5. **4:00** — “Start play in editor.” Observe the running viewport. “End PIE.” Confirm editing returns. “Build the lighting.” Decline and check that no build starts. “Take your helper out of this project.” Approve removal, confirm the startup script is gone and restart.

For either check, record the exact editor version, request, answer and actual value or file. Stop on a mismatch. Don't include private project files or full logs in a report.

## Limits and references

Use short unique names. Spaces in new names become capitals (`red door` becomes `RedDoor`). Duplicate names need a single selection and “it”. Movement uses world coordinates, scale is local in Unity, and angles are in degrees. Unity supports empty objects, primitives, camera and light; components are Rigidbody, Box/Sphere/Capsule Collider, Light, Camera and AudioSource. Settings include mass, gravity, kinematic, trigger, sphere radius, FOV, range, intensity, volume and pitch. Texture options are mipmaps, read/write and sRGB. Existing prefabs aren't overwritten. The last reported error is not a live Console listing; the fallback Unity editor log can include earlier projects.

Unreal supports loaded actors only, not unloaded World Partition cells. It places point/spot lights, cameras, player starts, target points, empty static mesh actors and existing actor Blueprints. It edits transforms and existing light/camera components, not arbitrary component creation or Blueprint authoring. Texture sRGB changes need a manual asset save. Building means **light maps**, not packaging a game. Error reporting uses `Saved/Logs`; a file and line are available only if logged. Version and project settings can limit these operations.

- [Unity public releases](https://unity.com/releases/editor/archive), [editor initialization](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/InitializeOnLoadAttribute.html), [build API](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/BuildPipeline.BuildPlayer.html)
- [Epic's Python startup instructions](https://dev.epicgames.com/documentation/unreal-engine/scripting-the-unreal-editor-using-python), [levels and PIE](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/LevelEditorSubsystem?application_version=5.7), [actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EditorActorSubsystem), [dirty packages](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EditorLoadingAndSavingUtils), [textures](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/Texture2D)
