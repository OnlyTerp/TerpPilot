"""Rebuild src/studioapi.json, the part of Roblox's API that a build may use, from the full dump of the current Studio version:
https://raw.githubusercontent.com/MaximumADHD/Roblox-Client-Tracker/roblox/Full-API-Dump.json
python lab/studioapi.py Full-API-Dump.json"""
import json
import sys
from pathlib import Path

MAKE = """Folder Model Configuration Part WedgePart CornerWedgePart TrussPart SpawnLocation Seat VehicleSeat SpecialMesh BlockMesh Attachment WeldConstraint Weld
Motor6D SurfaceGui BillboardGui ScreenGui Frame TextLabel TextButton TextBox ImageLabel ImageButton ScrollingFrame CanvasGroup UICorner UIStroke UIListLayout UIGridLayout UIPadding
UIGradient UIAspectRatioConstraint UISizeConstraint UITextSizeConstraint UIScale PointLight SpotLight SurfaceLight ParticleEmitter Fire Smoke Sparkles Highlight Trail Beam
Sound SoundGroup PitchShiftSoundEffect ReverbSoundEffect EqualizerSoundEffect ClickDetector ProximityPrompt RemoteEvent UnreliableRemoteEvent RemoteFunction BindableEvent BindableFunction
IntValue NumberValue StringValue BoolValue ObjectValue Color3Value Vector3Value CFrameValue Tool Script LocalScript ModuleScript Humanoid Animator Team Atmosphere Sky
BloomEffect BlurEffect ColorCorrectionEffect SunRaysEffect DepthOfFieldEffect Clouds LinearVelocity AngularVelocity VectorForce AlignPosition AlignOrientation ForceField Explosion
SelectionBox BoxHandleAdornment Decal""".split()
HERE = """Workspace Players Player Lighting ReplicatedStorage ReplicatedFirst ServerStorage ServerScriptService StarterGui StarterPack StarterPlayer StarterPlayerScripts
StarterCharacterScripts SoundService Teams TextChatService BubbleChatConfiguration ChatWindowConfiguration PlayerGui PlayerScripts Backpack Camera Terrain RunService TweenService
UserInputService ContextActionService CollectionService Debris PathfindingService ProximityPromptService GuiService HapticService Tween Path InputObject ChangeHistoryService ScriptEditorService""".split()
ENUMS = """KeyCode UserInputType UserInputState EasingStyle EasingDirection HumanoidStateType PlaybackState NormalId Axis RaycastFilterType PathStatus PathWaypointAction ContextActionResult
CoreGuiType AnimationPriority RenderPriority FinishRecordingOperation Material PartType Font FontWeight FontStyle TweenStatus""".split()
FILL = dict(Range="8", Brightness="1", Color="1, 1, 1", Enabled="true", Angle="90", Face="Front", Shadows="false")       # lights, which the dump skips


def main(path):
    dump = json.loads(Path(path).read_text("utf-8"))
    classes, out, enums = {c["Name"]: c for c in dump["Classes"]}, {}, set(ENUMS)

    def add(name):
        c = classes[name]
        if name in out:
            return
        if c["Superclass"] in classes:
            add(c["Superclass"])
        props, calls, events, old = {}, [], [], {}
        for m in c["Members"]:
            tags = m.get("Tags") or []
            words = {t for t in tags if isinstance(t, str)}
            safe = m.get("Security")
            if "NotScriptable" in words or (safe.get("Read") if isinstance(safe, dict) else safe) not in (None, "None", "PluginSecurity"):
                continue
            if "Deprecated" in words:
                better = next((t["PreferredDescriptorName"] for t in tags if isinstance(t, dict)), "")
                old[m["Name"]] = better
                continue
            if m["MemberType"] == "Property":
                kind, default = m["ValueType"], m.get("Default")
                if kind["Category"] == "Enum":
                    enums.add(kind["Name"])
                if default is None or default.startswith("__api"):
                    default = FILL.get(m["Name"]) if "Light" in name else None
                props[m["Name"]] = [kind["Category"][0], kind["Name"], default, "ReadOnly" in words]
            elif m["MemberType"] in ("Function", "Callback"):
                calls.append(m["Name"])
            else:
                events.append(m["Name"])
        out[name] = dict(up=c["Superclass"] if c["Superclass"] in classes else None, props=props, calls=calls, events=events, old=old, make=name in MAKE)

    for name in MAKE + HERE:
        add(name)
    listed = {e["Name"]: {i["Name"]: i["Value"] for i in e["Items"]} for e in dump["Enums"] if e["Name"] in enums}
    target = Path(__file__).parents[1] / "src" / "studioapi.json"
    target.write_text(json.dumps(dict(classes=out, enums=listed), separators=(",", ":")), "utf-8", newline="\n")
    print(len(out), "classes", len(listed), "enums", target.stat().st_size, "bytes")


main(sys.argv[1])
