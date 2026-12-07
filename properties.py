import bpy
from bpy.props import (
    StringProperty,
    BoolProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    EnumProperty,
    PointerProperty,
    CollectionProperty,
)
import math


def on_offset_changed(self, context):
    """Callback triggered whenever an offset slider is adjusted in the UI."""
    from . import core
    core.update_helper_transform(self, context)


def on_influence_changed(self, context):
    """Callback triggered whenever the influence slider is adjusted."""
    from . import core
    core.update_constraint_influence(self, context)


def on_mute_changed(self, context):
    """Callback triggered whenever a connection is muted or unmuted."""
    from . import core
    core.update_constraint_mute(self, context)


class LiveRetargetPair(bpy.types.PropertyGroup):
    """Represents an active connection between a source bone and target bone."""

    source_bone: StringProperty(
        name="Source Bone",
        description="Name of the driving bone in the source (mocap) armature",
        default="",
    )

    target_bone: StringProperty(
        name="Target Bone",
        description="Name of the driven bone / controller in the target rig",
        default="",
    )

    mode: EnumProperty(
        name="Mode",
        description="Transformation channels to drive",
        items=[
            ('BOTH', "Rotation & Position", "Drive both rotation and translation"),
            ('ROTATION', "Rotation Only", "Drive only rotation (FK standard)"),
            ('LOCATION', "Translation Only", "Drive only position (IK / Root standard)"),
            ('IK', "IK Connection", "Specialized IK handle tracking with position & optional rotation"),
        ],
        default='BOTH',
    )

    offset_rot: FloatVectorProperty(
        name="Rotation Offset",
        description="Real-time rotation offset in degrees (Euler XYZ)",
        size=3,
        default=(0.0, 0.0, 0.0),
        subtype='EULER',
        update=on_offset_changed,
    )

    offset_loc: FloatVectorProperty(
        name="Translation Offset",
        description="Real-time position offset (XYZ)",
        size=3,
        default=(0.0, 0.0, 0.0),
        subtype='TRANSLATION',
        update=on_offset_changed,
    )

    influence: FloatProperty(
        name="Influence",
        description="Blending influence of this connection (0.0 to 1.0)",
        default=1.0,
        min=0.0,
        max=1.0,
        update=on_influence_changed,
    )

    is_muted: BoolProperty(
        name="Mute",
        description="Temporarily disable this connection without deleting it",
        default=False,
        update=on_mute_changed,
    )

    helper_empty_name: StringProperty(
        name="Helper Empty",
        description="Internal name of the helper empty managing this connection",
        default="",
    )


class LiveRetargetSettings(bpy.types.PropertyGroup):
    """Global addon settings stored in the current Blender scene."""

    source_armature: PointerProperty(
        name="Source Armature",
        description="Mocap skeleton or driving armature",
        type=bpy.types.Object,
        poll=lambda self, obj: obj.type == 'ARMATURE',
    )

    target_armature: PointerProperty(
        name="Target Armature",
        description="Character rig or driven armature",
        type=bpy.types.Object,
        poll=lambda self, obj: obj.type == 'ARMATURE',
    )

    connections: CollectionProperty(
        type=LiveRetargetPair,
        name="Active Connections",
    )

    active_connection_index: IntProperty(
        name="Active Connection Index",
        default=0,
    )

    # Creation parameters
    conn_mode: EnumProperty(
        name="Connection Type",
        description="Default connection type for new pairings",
        items=[
            ('BOTH', "Rotation & Position", "Drive both rotation and translation"),
            ('ROTATION', "Rotation Only", "Drive only rotation (standard for FK limbs)"),
            ('LOCATION', "Translation Only", "Drive only translation (standard for Root/Hips)"),
            ('IK', "IK Connection", "Drive IK controls with translation and rotation"),
        ],
        default='BOTH',
    )

    maintain_offset: BoolProperty(
        name="Maintain Offset",
        description="Preserve the target rig's current rest/setup pose when connecting (retains relative delta)",
        default=True,
    )

    snap_to_position: BoolProperty(
        name="Snap to Source",
        description="Snap target bone directly to source bone's position and orientation (overrides Maintain Offset)",
        default=False,
    )

    # Baking settings
    bake_start_frame: IntProperty(
        name="Start Frame",
        description="First frame to bake",
        default=1,
    )

    bake_end_frame: IntProperty(
        name="End Frame",
        description="Last frame to bake",
        default=250,
    )

    bake_step: IntProperty(
        name="Frame Step",
        description="Frame increment during baking (1 = every frame)",
        default=1,
        min=1,
    )

    bake_clean_curves: BoolProperty(
        name="Clean Curves",
        description="Optimize redundant animation keyframes after baking",
        default=True,
    )

    # Batch processing
    batch_input_dir: StringProperty(
        name="Input FBX Folder",
        description="Directory containing FBX animations to batch retarget",
        subtype='DIR_PATH',
        default="",
    )

    batch_output_dir: StringProperty(
        name="Output Folder",
        description="Directory where baked FBX files will be saved",
        subtype='DIR_PATH',
        default="",
    )

    preset_name: StringProperty(
        name="Preset Name",
        description="Name of the mapping profile preset",
        default="My_Retarget_Profile",
    )


classes = (
    LiveRetargetPair,
    LiveRetargetSettings,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.live_retarget = PointerProperty(type=LiveRetargetSettings)


def unregister():
    if hasattr(bpy.types.Scene, "live_retarget"):
        del bpy.types.Scene.live_retarget
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
