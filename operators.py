import bpy
import os
import json
from bpy_extras.io_utils import ExportHelper, ImportHelper
from . import core


class LRT_OT_PickArmatures(bpy.types.Operator):
    """Pick Source and Target armatures from current 3D viewport selection"""
    bl_idname = "live_retarget.pick_armatures"
    bl_label = "Pick from Selection"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        armatures = [obj for obj in context.selected_objects if obj.type == 'ARMATURE']
        return len(armatures) >= 1

    def execute(self, context):
        settings = context.scene.live_retarget
        armatures = [obj for obj in context.selected_objects if obj.type == 'ARMATURE']

        if len(armatures) == 1:
            # If only one selected, assign to active target or source depending on what is empty
            if not settings.target_armature:
                settings.target_armature = armatures[0]
                self.report({'INFO'}, f"Target Armature set to '{armatures[0].name}'")
            elif not settings.source_armature:
                settings.source_armature = armatures[0]
                self.report({'INFO'}, f"Source Armature set to '{armatures[0].name}'")
            else:
                settings.target_armature = armatures[0]
                self.report({'INFO'}, f"Target Armature set to '{armatures[0].name}'")

        elif len(armatures) >= 2:
            # Active object is Target, other is Source
            active = context.active_object if context.active_object in armatures else armatures[0]
            other = [a for a in armatures if a != active][0]
            settings.target_armature = active
            settings.source_armature = other
            self.report({'INFO'}, f"Source: '{other.name}' | Target: '{active.name}'")

        return {'FINISHED'}


class LRT_OT_SwapArmatures(bpy.types.Operator):
    """Swap Source and Target armatures"""
    bl_idname = "live_retarget.swap_armatures"
    bl_label = "Swap Source/Target"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        settings = context.scene.live_retarget
        tmp = settings.source_armature
        settings.source_armature = settings.target_armature
        settings.target_armature = tmp
        self.report({'INFO'}, "Swapped Source and Target Armatures.")
        return {'FINISHED'}


class LRT_OT_ConnectSelected(bpy.types.Operator):
    """Connect active selected source bone to active selected target bone"""
    bl_idname = "live_retarget.connect_selected"
    bl_label = "Create Connection"
    bl_options = {'REGISTER', 'UNDO'}

    source_bone_override: bpy.props.StringProperty(name="Source Bone", default="")
    target_bone_override: bpy.props.StringProperty(name="Target Bone", default="")

    @classmethod
    def poll(cls, context):
        settings = context.scene.live_retarget
        return settings.source_armature and settings.target_armature

    def execute(self, context):
        settings = context.scene.live_retarget

        src_bone = self.source_bone_override
        tgt_bone = self.target_bone_override

        # If not passed via args, detect from active pose bones
        if not src_bone and settings.source_armature.pose:
            active_pb = settings.source_armature.pose.bones.get(
                settings.source_armature.data.bones.active.name if settings.source_armature.data.bones.active else ""
            )
            if active_pb:
                src_bone = active_pb.name

        if not tgt_bone and settings.target_armature.pose:
            active_pb = settings.target_armature.pose.bones.get(
                settings.target_armature.data.bones.active.name if settings.target_armature.data.bones.active else ""
            )
            if active_pb:
                tgt_bone = active_pb.name

        if not src_bone or not tgt_bone:
            self.report({'ERROR'}, "Please specify or select both a Source bone and a Target bone.")
            return {'CANCELLED'}

        success, msg = core.create_connection(
            context,
            settings,
            source_bone_name=src_bone,
            target_bone_name=tgt_bone,
            mode=settings.conn_mode,
            maintain_offset=settings.maintain_offset,
            snap_to_position=settings.snap_to_position,
        )

        if success:
            settings.active_connection_index = len(settings.connections) - 1
            self.report({'INFO'}, msg)
            return {'FINISHED'}
        else:
            self.report({'ERROR'}, msg)
            return {'CANCELLED'}


class LRT_OT_AutoMapBones(bpy.types.Operator):
    """Automatically detect and connect matching bones based on standard nomenclature"""
    bl_idname = "live_retarget.auto_map_bones"
    bl_label = "Auto-Map All Bones"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        settings = context.scene.live_retarget
        return settings.source_armature and settings.target_armature

    def execute(self, context):
        settings = context.scene.live_retarget
        matches = core.auto_detect_mappings(settings.source_armature, settings.target_armature)

        if not matches:
            self.report({'WARNING'}, "No matching bone pairs found between armatures.")
            return {'CANCELLED'}

        count = 0
        for src, tgt, mode in matches:
            success, _ = core.create_connection(
                context,
                settings,
                source_bone_name=src,
                target_bone_name=tgt,
                mode=mode,
                maintain_offset=settings.maintain_offset,
                snap_to_position=settings.snap_to_position,
            )
            if success:
                count += 1

        self.report({'INFO'}, f"Auto-mapped {count} bone pairs in real time!")
        return {'FINISHED'}


class LRT_OT_RemoveConnection(bpy.types.Operator):
    """Remove a connection from the active retargeting list"""
    bl_idname = "live_retarget.remove_connection"
    bl_label = "Remove Connection"
    bl_options = {'REGISTER', 'UNDO'}

    index: bpy.props.IntProperty(default=-1)

    def execute(self, context):
        settings = context.scene.live_retarget
        target_index = self.index if self.index >= 0 else settings.active_connection_index
        core.remove_single_connection(context, settings, target_index)
        return {'FINISHED'}


class LRT_OT_RemoveAllConnections(bpy.types.Operator):
    """Remove all active connections and clean up helper objects"""
    bl_idname = "live_retarget.remove_all_connections"
    bl_label = "Disconnect All"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        settings = context.scene.live_retarget
        core.remove_all_connections(context, settings)
        self.report({'INFO'}, "Removed all active retargeting connections.")
        return {'FINISHED'}


class LRT_OT_SelectBone(bpy.types.Operator):
    """Select a specific bone on the source or target armature in the 3D viewport"""
    bl_idname = "live_retarget.select_bone"
    bl_label = "Select Bone in Viewport"
    bl_options = {'REGISTER', 'UNDO'}

    armature_type: bpy.props.EnumProperty(items=[('SOURCE', "Source", ""), ('TARGET', "Target", "")])
    bone_name: bpy.props.StringProperty()

    def execute(self, context):
        settings = context.scene.live_retarget
        arm = settings.source_armature if self.armature_type == 'SOURCE' else settings.target_armature

        if not arm or not self.bone_name:
            return {'CANCELLED'}

        context.view_layer.objects.active = arm
        arm.select_set(True)

        if context.mode != 'POSE':
            bpy.ops.object.mode_set(mode='POSE')

        bpy.ops.pose.select_all(action='DESELECT')
        pbone = arm.pose.bones.get(self.bone_name)
        if pbone:
            pbone.bone.select = True
            arm.data.bones.active = pbone.bone
            self.report({'INFO'}, f"Selected {self.armature_type.lower()} bone '{self.bone_name}'")
            return {'FINISHED'}

        return {'CANCELLED'}


class LRT_OT_ResetOffset(bpy.types.Operator):
    """Reset rotation and position offsets of the active connection to zero"""
    bl_idname = "live_retarget.reset_offset"
    bl_label = "Reset Offsets"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        settings = context.scene.live_retarget
        idx = settings.active_connection_index
        if 0 <= idx < len(settings.connections):
            item = settings.connections[idx]
            item.offset_rot = (0.0, 0.0, 0.0)
            item.offset_loc = (0.0, 0.0, 0.0)
            core.update_helper_transform(item, context)
            self.report({'INFO'}, f"Reset offsets for '{item.target_bone}'")
        return {'FINISHED'}


class LRT_OT_SyncTimelineRange(bpy.types.Operator):
    """Sync bake frame range with current scene playback or source mocap Action range"""
    bl_idname = "live_retarget.sync_timeline_range"
    bl_label = "Sync Frame Range"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        settings = context.scene.live_retarget
        source_arm = settings.source_armature

        # Check if source has an active action with keyframes
        if source_arm and source_arm.animation_data and source_arm.animation_data.action:
            action = source_arm.animation_data.action
            frame_range = action.frame_range
            settings.bake_start_frame = int(frame_range[0])
            settings.bake_end_frame = int(frame_range[1])
            self.report({'INFO'}, f"Synced from Mocap Action: frames {settings.bake_start_frame} to {settings.bake_end_frame}")
        else:
            settings.bake_start_frame = context.scene.frame_start
            settings.bake_end_frame = context.scene.frame_end
            self.report({'INFO'}, f"Synced from Scene Timeline: frames {settings.bake_start_frame} to {settings.bake_end_frame}")

        return {'FINISHED'}


class LRT_OT_BakeAnimation(bpy.types.Operator):
    """Bake live retargeted motion into permanent keyframes and clean up constraints"""
    bl_idname = "live_retarget.bake_animation"
    bl_label = "Bake Animation"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        settings = context.scene.live_retarget
        return settings.target_armature and len(settings.connections) > 0

    def execute(self, context):
        settings = context.scene.live_retarget
        success, msg = core.bake_retarget_animation(context, settings)

        if success:
            self.report({'INFO'}, msg)
            return {'FINISHED'}
        else:
            self.report({'ERROR'}, msg)
            return {'CANCELLED'}


class LRT_OT_SavePreset(bpy.types.Operator, ExportHelper):
    """Save current bone mapping profile and offsets to a JSON preset file"""
    bl_idname = "live_retarget.save_preset"
    bl_label = "Save Preset Profile"
    filename_ext = ".json"

    filter_glob: bpy.props.StringProperty(
        default="*.json",
        options={'HIDDEN'},
        maxlen=255,
    )

    def execute(self, context):
        settings = context.scene.live_retarget
        data = {
            "name": settings.preset_name or "Retarget_Profile",
            "connections": []
        }

        for item in settings.connections:
            data["connections"].append({
                "source_bone": item.source_bone,
                "target_bone": item.target_bone,
                "mode": item.mode,
                "influence": item.influence,
                "offset_rot": list(item.offset_rot),
                "offset_loc": list(item.offset_loc),
            })

        try:
            with open(self.filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
            self.report({'INFO'}, f"Preset saved to {os.path.basename(self.filepath)}")
            return {'FINISHED'}
        except Exception as e:
            self.report({'ERROR'}, f"Failed to save preset: {str(e)}")
            return {'CANCELLED'}


class LRT_OT_LoadPreset(bpy.types.Operator, ImportHelper):
    """Load and apply a bone mapping profile preset from a JSON file"""
    bl_idname = "live_retarget.load_preset"
    bl_label = "Load Preset Profile"
    filename_ext = ".json"

    filter_glob: bpy.props.StringProperty(
        default="*.json",
        options={'HIDDEN'},
        maxlen=255,
    )

    @classmethod
    def poll(cls, context):
        settings = context.scene.live_retarget
        return settings.source_armature and settings.target_armature

    def execute(self, context):
        settings = context.scene.live_retarget

        try:
            with open(self.filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            self.report({'ERROR'}, f"Failed to read preset: {str(e)}")
            return {'CANCELLED'}

        connections = data.get("connections", [])
        loaded_count = 0

        for entry in connections:
            src = entry.get("source_bone")
            tgt = entry.get("target_bone")
            mode = entry.get("mode", "BOTH")
            offset_rot = entry.get("offset_rot", [0, 0, 0])
            offset_loc = entry.get("offset_loc", [0, 0, 0])
            influence = entry.get("influence", 1.0)

            if src and tgt:
                success, _ = core.create_connection(
                    context,
                    settings,
                    source_bone_name=src,
                    target_bone_name=tgt,
                    mode=mode,
                    maintain_offset=settings.maintain_offset,
                    snap_to_position=settings.snap_to_position,
                )
                if success:
                    # Apply saved offsets
                    for item in settings.connections:
                        if item.target_bone == tgt:
                            item.offset_rot = tuple(offset_rot)
                            item.offset_loc = tuple(offset_loc)
                            item.influence = influence
                            core.update_helper_transform(item, context)
                            core.update_constraint_influence(item, context)
                            break
                    loaded_count += 1

        self.report({'INFO'}, f"Loaded {loaded_count} connections from preset.")
        return {'FINISHED'}


class LRT_OT_BatchRetarget(bpy.types.Operator):
    """Batch retarget all FBX mocap files in a folder and export baked results"""
    bl_idname = "live_retarget.batch_retarget"
    bl_label = "Run Batch Retarget"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        settings = context.scene.live_retarget
        return (
            settings.target_armature and
            len(settings.connections) > 0 and
            os.path.isdir(bpy.path.abspath(settings.batch_input_dir)) and
            os.path.isdir(bpy.path.abspath(settings.batch_output_dir))
        )

    def execute(self, context):
        settings = context.scene.live_retarget
        input_dir = bpy.path.abspath(settings.batch_input_dir)
        output_dir = bpy.path.abspath(settings.batch_output_dir)

        fbx_files = [f for f in os.listdir(input_dir) if f.lower().endswith(".fbx")]
        if not fbx_files:
            self.report({'WARNING'}, f"No .fbx files found in {input_dir}")
            return {'CANCELLED'}

        # Store connection specs
        saved_pairs = []
        for item in settings.connections:
            saved_pairs.append({
                "src": item.source_bone,
                "tgt": item.target_bone,
                "mode": item.mode,
                "rot": tuple(item.offset_rot),
                "loc": tuple(item.offset_loc),
                "inf": item.influence,
            })

        processed = 0
        target_arm = settings.target_armature

        for fbx_name in fbx_files:
            fbx_path = os.path.join(input_dir, fbx_name)

            # Import FBX
            before_objs = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=fbx_path)
            new_objs = set(bpy.data.objects) - before_objs
            imported_arm = next((o for o in new_objs if o.type == 'ARMATURE'), None)

            if not imported_arm:
                # Cleanup any imported non-armature objects
                for o in new_objs:
                    bpy.data.objects.remove(o, do_unlink=True)
                continue

            settings.source_armature = imported_arm

            # Determine frame range from imported animation
            if imported_arm.animation_data and imported_arm.animation_data.action:
                fr = imported_arm.animation_data.action.frame_range
                settings.bake_start_frame = int(fr[0])
                settings.bake_end_frame = int(fr[1])

            # Re-establish connections on imported armature
            settings.connections.clear()
            for pair in saved_pairs:
                if pair["src"] in imported_arm.pose.bones and pair["tgt"] in target_arm.pose.bones:
                    core.create_connection(
                        context,
                        settings,
                        source_bone_name=pair["src"],
                        target_bone_name=pair["tgt"],
                        mode=pair["mode"],
                        maintain_offset=settings.maintain_offset,
                        snap_to_position=settings.snap_to_position,
                    )
                    # Apply offsets
                    for item in settings.connections:
                        if item.target_bone == pair["tgt"]:
                            item.offset_rot = pair["rot"]
                            item.offset_loc = pair["loc"]
                            item.influence = pair["inf"]
                            core.update_helper_transform(item, context)
                            core.update_constraint_influence(item, context)

            # Bake animation
            core.bake_retarget_animation(context, settings)

            # Export baked target rig
            out_fbx_name = f"baked_{fbx_name}"
            out_fbx_path = os.path.join(output_dir, out_fbx_name)

            # Deselect all, select target arm
            bpy.ops.object.mode_set(mode='OBJECT')
            bpy.ops.object.select_all(action='DESELECT')
            target_arm.select_set(True)
            context.view_layer.objects.active = target_arm

            bpy.ops.export_scene.fbx(
                filepath=out_fbx_path,
                use_selection=True,
                bake_anim=True,
                bake_anim_use_nla_strips=False,
                bake_anim_use_all_actions=False,
            )

            # Remove imported mocap objects
            for o in new_objs:
                if o.name in bpy.data.objects:
                    bpy.data.objects.remove(o, do_unlink=True)

            processed += 1

        self.report({'INFO'}, f"Batch complete: Baked and exported {processed} FBX files.")
        return {'FINISHED'}


classes = (
    LRT_OT_PickArmatures,
    LRT_OT_SwapArmatures,
    LRT_OT_ConnectSelected,
    LRT_OT_AutoMapBones,
    LRT_OT_RemoveConnection,
    LRT_OT_RemoveAllConnections,
    LRT_OT_SelectBone,
    LRT_OT_ResetOffset,
    LRT_OT_SyncTimelineRange,
    LRT_OT_BakeAnimation,
    LRT_OT_SavePreset,
    LRT_OT_LoadPreset,
    LRT_OT_BatchRetarget,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
