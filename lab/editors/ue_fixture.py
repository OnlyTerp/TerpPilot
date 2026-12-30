"""A tiny loaded map, assets and Slate tick for the actual init_unreal.py. Run by prove.py only."""
import json
import os
import runpy
import sys
import time
from contextlib import contextmanager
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
class LightComponent(Editable): intensity = 1
class PointLightComponent(LightComponent): attenuation_radius = 1000
class CameraComponent(Editable): field_of_view = 90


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


class EditorAssetLibrary:
    @staticmethod
    def list_assets(root, recursive, include_folder):
        assert root == '/Game' and recursive and not include_folder
        return list(maps) + ['/Game/Props/Pickup.Pickup', '/Game/Grass.Grass']
    does_asset_exist = staticmethod(lambda path: path in maps)
    load_blueprint_class = staticmethod(lambda path: Pickup if path == '/Game/Props/Pickup' else None)
    load_asset = staticmethod(lambda path: grass if path == '/Game/Grass' else None)


@contextmanager
def ScopedEditorTransaction(title):
    history.append(title)
    yield


def get_editor_subsystem(cls): return {EditorActorSubsystem: actors, LevelEditorSubsystem: level}[cls]


def register_slate_post_tick_callback(callback):
    callbacks.append(callback)
    return len(callbacks)


def snapshot():
    state = dict(playing=level.playing, scene=level.path, saved=level.saved, lighting=level.lighting, srgb=grass.srgb)
    if actors.selected: state['selected'] = actors.selected[0].label
    for a in actors.get_all_level_actors():
        state[a.label] = type(a).__name__
        for key in ('location', 'scale', 'rotation'):
            state[a.label + '.' + key] = list(vars(getattr(a, key)).values())
        if a.part:
            for key in ('intensity', 'attenuation_radius', 'field_of_view'):
                if hasattr(a.part, key): state[a.label + '.' + key] = getattr(a.part, key)
    Path('frame.tmp').write_text(json.dumps(state))
    os.replace('frame.tmp', 'snapshot.json')


if __name__ == '__main__':
    level, actors, grass = LevelEditorSubsystem(), EditorActorSubsystem(), Texture2D()
    maps, history, callbacks = {'/Game/Main': []}, [], []
    actors.selected = []
    sys.modules['unreal'] = sys.modules[__name__]
    runpy.run_path('Content/Python/init_unreal.py')
    print('ready', flush=True)
    for _ in range(30000):
        for callback in callbacks:
            callback(.01)
        if Path('snapshot.request').exists():
            snapshot()
            Path('snapshot.request').unlink()
        time.sleep(.004)
