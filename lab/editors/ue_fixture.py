"""A tiny loaded map, assets and Slate tick for the actual init_unreal.py. Run by prove.py only."""
from copy import copy, deepcopy
import json
import os
import runpy
import sys
import time
from pathlib import Path


class Paths:
    project_dir = staticmethod(os.getcwd)
    convert_relative_path_to_full = staticmethod(os.path.abspath)


class EditorLoadingAndSavingUtils:
    get_dirty_map_packages = staticmethod(lambda: [level.path] if level.dirty else [])
    get_dirty_content_packages = staticmethod(lambda: [grass] if grass.changed else [])


class LevelEditorSubsystem:
    playing = dirty = lighting = False
    path = '/Game/Main'
    saved = ''

    def is_in_play_in_editor(self): return self.playing
    def editor_request_begin_play(self): self.playing = True
    def editor_request_end_play(self): self.playing = False
    def get_current_level(self): return self
    def get_path_name(self): return self.path + '.PersistentLevel'
    def save_current_level(self):
        self.saved, self.dirty = self.path, False
        return True
    def load_level(self, path):
        if path not in maps: return False
        self.path, actors.selected = path, []
        return True
    def new_level(self, path):
        maps[path] = []
        return self.load_level(path)
    def build_light_maps(self):
        self.lighting = True
        return True


class Vector:
    def __init__(self, x, y, z): self.x, self.y, self.z = x, y, z


class Rotator:
    def __init__(self, roll, pitch, yaw): self.roll, self.pitch, self.yaw = roll, pitch, yaw


class Editable:
    changed = False
    def modify(self): self.changed = True
    def get_editor_property(self, key): return getattr(self, key)
    def set_editor_property(self, key, value):
        assert self.changed and hasattr(self, key)
        setattr(self, key, value)


class Texture2D(Editable): srgb = True
class Color:
    def __init__(self, r, g, b): self.r, self.g, self.b = r, g, b
class LightComponent(Editable):
    intensity = 1
    light_color = Color(1, 1, 1)
class PointLightComponent(LightComponent): attenuation_radius = 1000
class CameraComponent(Editable): field_of_view = 90
class ParticleSystemComponent(Editable): custom_time_dilation = 1


class Named:
    def __init__(self, name): self.name = name
    def get_name(self): return self.name


class MaterialInterface(Named): pass
class Material(MaterialInterface):
    def __init__(self, name, tint):
        super().__init__(name)
        self.tint = tint


class MaterialEditingLibrary:
    @staticmethod
    def get_vector_parameter_names(mat): return ['Base Color'] if isinstance(mat, Material) else []
    @staticmethod
    def get_material_default_vector_parameter_value(mat, key):
        assert key == 'Base Color'
        return mat.tint


class MeshComponent(Editable):
    def __init__(self, color):
        self.override_materials = []
        self.base = Material(color, Color(1, 0, 0) if color == 'Red' else Color(0, 0, 1))
    def get_num_materials(self): return 1
    def get_material(self, index):
        return (self.override_materials or [self.base])[index]
    def set_material(self, index, material):
        assert self.changed and index == 0
        self.override_materials = [material]


class StaticMeshComponent(MeshComponent):
    static_mesh = Named('Cube')


class TextRenderComponent(Editable):
    text = 'Start'
    def set_text(self, text):
        assert self.changed
        self.text = text


Text = str


class Key(Editable):
    key_name = 'SpaceBar'
    changed = True


class Mapping(Editable):
    action = Named('Jump')
    key = Key()
    changed = True
    def copy(self): return copy(self)


class InputMappingContext(Editable):
    def __init__(self): self.mappings = [Mapping()]


class Actor(Editable):
    label = ''
    part = None
    scale = Vector(1, 1, 1)
    rotation = Rotator(0, 0, 0)
    def get_actor_label(self): return self.label
    def set_actor_label(self, label): self.label = label
    def get_actor_location(self): return self.location
    def set_actor_location(self, where, sweep, teleport): self.location = where
    def get_actor_rotation(self): return self.rotation
    def set_actor_rotation(self, angles, teleport): self.rotation = angles
    def get_actor_scale3d(self): return self.scale
    def set_actor_scale3d(self, scale): self.scale = scale
    def get_components_by_class(self, cls): return [self.part] if isinstance(self.part, cls) else []


class PointLight(Actor):
    def __init__(self): self.part = PointLightComponent()
class CameraActor(Actor):
    def __init__(self): self.part = CameraComponent()
class SpotLight(PointLight): pass
class StaticMeshActor(Actor): pass
class PlayerStart(Actor): pass
class TargetPoint(Actor): pass
class Pickup(Actor): pass
class Emitter(Actor):
    def __init__(self): self.part = ParticleSystemComponent()
class TextRenderActor(Actor):
    def __init__(self): self.part = TextRenderComponent()


class EditorActorSubsystem:
    def get_all_level_actors(self): return maps[level.path]
    def get_selected_level_actors(self): return self.selected
    def set_selected_level_actors(self, chosen): self.selected = chosen
    def spawn_actor_from_class(self, cls, location):
        actor = cls()
        actor.location = location
        self.get_all_level_actors().append(actor)
        level.dirty = True
        return actor
    def destroy_actor(self, actor):
        self.get_all_level_actors().remove(actor)
        return True


class EditorAssetLibrary:
    @staticmethod
    def list_assets(root, recursive, include_folder):
        assert root == '/Game' and recursive and not include_folder
        return list(maps) + ['/Game/Props/Pickup.Pickup', '/Game/Grass.Grass'] + list(assets)
    does_asset_exist = staticmethod(lambda path: path in maps)
    load_blueprint_class = staticmethod(lambda path: Pickup if path == '/Game/Props/Pickup' else None)
    load_asset = staticmethod(lambda path: grass if path == '/Game/Grass' else assets.get(path))


class ScopedEditorTransaction:
    def __init__(self, title): self.title = title
    def __enter__(self):
        history.append(deepcopy((maps, assets, actors.selected)))
        return self
    def cancel(self): history.pop()
    def __exit__(self, *exc): return False


def extended():
    assets.update({'/Game/' + k: MaterialInterface(k) for k in ('Stone', 'Copper')})
    assets['/Game/Controls'] = InputMappingContext()
    for label, cls, offset in (('Player', Actor, 0), ('Alder', StaticMeshActor, -20), ('Birch', StaticMeshActor, 20),
                               ('Lamp', PointLight, -10), ('Torch', PointLight, 10), ('Lens', CameraActor, 0),
                               ('Banner', TextRenderActor, 0), ('Sparks', Emitter, 0)):
        a = actors.spawn_actor_from_class(cls, Vector(0, offset, 0))
        a.label = label
        if cls is StaticMeshActor:
            a.part = StaticMeshComponent('Red' if offset < 0 else 'Blue')
            if offset > 0: a.scale = Vector(3, 3, 3)
        if cls is PointLight:
            a.part.intensity = 4 if offset < 0 else 10
    actors.selected = [maps[level.path][0]]
    level.dirty = False


def get_editor_subsystem(cls): return {EditorActorSubsystem: actors, LevelEditorSubsystem: level}[cls]


def register_slate_post_tick_callback(callback):
    callbacks.append(callback)
    return len(callbacks)


def snapshot():
    state = dict(playing=level.playing, scene=level.path, saved=level.saved, lighting=level.lighting, srgb=grass.srgb)
    state['undo'] = len(history)
    if assets: state['key.Jump'] = assets['/Game/Controls'].mappings[0].key.key_name
    if actors.selected: state['selected'] = actors.selected[0].label
    for a in actors.get_all_level_actors():
        state[a.label] = type(a).__name__
        for key in ('location', 'scale', 'rotation'):
            state[a.label + '.' + key] = list(vars(getattr(a, key)).values())
        if a.part:
            if isinstance(a.part, MeshComponent): state[a.label + '.material'] = a.part.get_material(0).get_name()
            for key in ('intensity', 'attenuation_radius', 'field_of_view', 'custom_time_dilation', 'text'):
                if hasattr(a.part, key): state[a.label + '.' + key] = getattr(a.part, key)
    Path('frame.tmp').write_text(json.dumps(state))
    os.replace('frame.tmp', 'snapshot.json')


if __name__ == '__main__':
    level, actors, grass = LevelEditorSubsystem(), EditorActorSubsystem(), Texture2D()
    maps, history, callbacks = {'/Game/Main': []}, [], []
    actors.selected = []
    assets = {}
    if os.getenv('EDITOR_ROUNDS') == '1':
        extended()
    sys.modules['unreal'] = sys.modules[__name__]
    runpy.run_path('Content/Python/init_unreal.py')
    print('ready', flush=True)
    for _ in range(30000):
        for callback in callbacks:
            callback(.01)
        if Path('undo.request').exists():
            maps, assets, actors.selected = history.pop()
            Path('undo.request').unlink()
        if Path('snapshot.request').exists():
            snapshot()
            Path('snapshot.request').unlink()
        time.sleep(.004)
