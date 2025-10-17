bl_info = {
    "name": "Supercell 3D (.scw)",
    "author": "JeanxPereira",
    "version": (0, 3, 3),
    "blender": (4, 0, 0),
    "location": "File > Import > Supercell 3D (.scw)",
    "category": "Import-Export",
}

import os
import bpy
import logging
import importlib
from bpy.types import Operator
from bpy_extras.io_utils import ImportHelper
from bpy.props import StringProperty, CollectionProperty, BoolProperty
from .build_scene import import_files

_model_buffer = []

class IO_BS_OT_import(Operator, ImportHelper):
    bl_idname = "import_scene.scw_brawlstars"
    bl_label = "Import Supercell 3D (.scw)"
    filename_ext = ".scw"
    filter_glob: StringProperty(default="*.scw", options={"HIDDEN"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement)
    directory: StringProperty(subtype="DIR_PATH")
    import_anims: BoolProperty(name="Import animations", default=True)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "import_anims")

    def _collect_paths(self):
        paths = []
        if self.files:
            for f in self.files:
                paths.append(self.directory + f.name)
        else:
            if self.filepath:
                paths.append(self.filepath)
        return paths

    def _derive_anim_filter(self, model_paths):
        token = ""
        if model_paths:
            base = os.path.splitext(os.path.basename(model_paths[0]))[0]
            parts = base.split("_")
            if parts:
                token = parts[0] + "_"
        tokens = []
        if token:
            tokens.append(token)
        if "string_" not in tokens:
            tokens.append("string_")
        pats = [f"*{t}*.scw" for t in tokens]
        return ";".join(pats) if pats else "*.scw"

    def execute(self, context):
        global _model_buffer
        model_paths = self._collect_paths()
        if self.import_anims:
            _model_buffer = model_paths
            start_dir = ""
            if model_paths:
                start_dir = os.path.dirname(model_paths[0])
            elif self.filepath:
                start_dir = os.path.dirname(self.filepath)
            elif self.directory:
                start_dir = self.directory
            prefilter = self._derive_anim_filter(model_paths)
            bpy.ops.import_scene.scw_brawlstars_anim('INVOKE_DEFAULT', directory=start_dir, filter_glob=prefilter)
            return {"FINISHED"}
        import_files(model_paths, context, [])
        return {"FINISHED"}

class IO_BS_OT_import_anims(Operator, ImportHelper):
    bl_idname = "import_scene.scw_brawlstars_anim"
    bl_label = "Select Animation SC3D (.scw)"
    filename_ext = ".scw"
    filter_glob: StringProperty(default="*.scw", options={"HIDDEN"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement)
    directory: StringProperty(subtype="DIR_PATH")
    import_all_in_directory: BoolProperty(name="Import all .scw in this folder", default=False)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "import_all_in_directory")

    def _collect_paths(self):
        paths = []
        if self.import_all_in_directory and self.directory:
            try:
                for name in sorted(os.listdir(self.directory)):
                    if name.lower().endswith(".scw"):
                        paths.append(os.path.join(self.directory, name))
            except Exception:
                pass
            return paths
        if self.files:
            for f in self.files:
                paths.append(self.directory + f.name)
        else:
            if self.filepath:
                paths.append(self.filepath)
        return paths

    def execute(self, context):
        addonpkg = importlib.import_module(__package__)
        model_paths = getattr(addonpkg, "_model_buffer", [])[:]
        anim_paths = self._collect_paths()
        import_files(model_paths, context, anim_paths)
        setattr(addonpkg, "_model_buffer", [])
        return {"FINISHED"}

def menu_func_import(self, context):
    self.layout.operator(IO_BS_OT_import.bl_idname, text="Supercell 3D (.scw)")

classes = (IO_BS_OT_import, IO_BS_OT_import_anims)

def register():
    logger = logging.getLogger("io_brawlstars.sc3d")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        h = logging.StreamHandler()
        fmt = logging.Formatter("[SC3D] %(levelname)s: %(message)s")
        h.setFormatter(fmt)
        logger.addHandler(h)
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.TOPBAR_MT_file_import.append(menu_func_import)

def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(menu_func_import)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
