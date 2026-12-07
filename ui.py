import bpy


class LRT_UL_ConnectionList(bpy.types.UIList):
    """Custom UIList drawing each active retargeting pair cleanly."""

    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        if self.layout_type in {'DEFAULT', 'COMPACT'}:
            row = layout.row(align=True)

            # Icon according to mode
            icon_name = 'ORIENTATION_GIMBAL'
            if item.mode == 'LOCATION':
                icon_name = 'EMPTY_ARROWS'
            elif item.mode == 'ROTATION':
                icon_name = 'DRIVER_ROTATIONAL_DIFFERENCE'
            elif item.mode == 'IK':
                icon_name = 'CONSTRAINT_BONE'

            row.label(text="", icon=icon_name)

            # Source -> Target label
            col = row.column()
            col.label(text=f"{item.source_bone}  ->  {item.target_bone}")

            # Mute toggle
            mute_icon = 'HIDE_ON' if item.is_muted else 'HIDE_OFF'
            row.prop(item, "is_muted", text="", icon=mute_icon, emboss=False)

            # Remove button
            op = row.operator("live_retarget.remove_connection", text="", icon='X', emboss=False)
            op.index = index

        elif self.layout_type == 'GRID':
            layout.alignment = 'CENTER'
            layout.label(text=f"{item.target_bone}")


class LRT_PT_MainPanel(bpy.types.Panel):
    """Main Live Retargeting panel in the 3D Viewport Sidebar (N-Panel)."""
    bl_label = "Live Retargeting"
    bl_idname = "LRT_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retarget"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.live_retarget

        # -------------------------------------------------------------------------
        # 1. Armatures Selection Box
        # -------------------------------------------------------------------------
        box = layout.box()
        box.label(text="Armatures", icon='ARMATURE_DATA')

        col = box.column(align=True)
        col.prop(settings, "source_armature", text="Source (Mocap)")
        col.prop(settings, "target_armature", text="Target (Rig)")

        row = box.row(align=True)
        row.operator("live_retarget.pick_armatures", text="Pick from Selection", icon='RESTRICT_SELECT_OFF')
        row.operator("live_retarget.swap_armatures", text="Swap", icon='FILE_REFRESH')

        # -------------------------------------------------------------------------
        # 2. Connection Tools
        # -------------------------------------------------------------------------
        box = layout.box()
        box.label(text="Connection Setup", icon='LINKED')

        box.prop(settings, "conn_mode", text="Type")

        row = box.row(align=True)
        row.prop(settings, "maintain_offset", toggle=True, icon='CHECKBOX_HLT')
        row.prop(settings, "snap_to_position", toggle=True, icon='SNAP_ON')

        col = box.column(align=True)
        col.scale_y = 1.2
        col.operator("live_retarget.connect_selected", text="Connect Selected Bones", icon='CONSTRAINT')

        col_auto = box.column(align=True)
        col_auto.scale_y = 1.1
        col_auto.operator("live_retarget.auto_map_bones", text="Auto-Map All Bones", icon='AUTO')

        # -------------------------------------------------------------------------
        # 3. Active Connections List
        # -------------------------------------------------------------------------
        box = layout.box()
        header_row = box.row()
        header_row.label(text=f"Active Connections ({len(settings.connections)})", icon='OUTLINER_OB_ARMATURE')
        if len(settings.connections) > 0:
            header_row.operator("live_retarget.remove_all_connections", text="Clear All", icon='TRASH')

        box.template_list(
            "LRT_UL_ConnectionList",
            "",
            settings,
            "connections",
            settings,
            "active_connection_index",
            rows=6
        )

        # Bone selector quick buttons
        if 0 <= settings.active_connection_index < len(settings.connections):
            active_item = settings.connections[settings.active_connection_index]
            row = box.row(align=True)

            op_src = row.operator("live_retarget.select_bone", text=f"Select Source: {active_item.source_bone}", icon='BONE_DATA')
            op_src.armature_type = 'SOURCE'
            op_src.bone_name = active_item.source_bone

            op_tgt = row.operator("live_retarget.select_bone", text=f"Select Target: {active_item.target_bone}", icon='POSE_DATA')
            op_tgt.armature_type = 'TARGET'
            op_tgt.bone_name = active_item.target_bone


class LRT_PT_LiveTweaksPanel(bpy.types.Panel):
    """Subpanel for interactive offset adjustment in real time."""
    bl_label = "Live Tweaks (Real-Time)"
    bl_idname = "LRT_PT_live_tweaks_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retarget"
    bl_parent_id = "LRT_PT_main_panel"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.live_retarget

        if not settings.connections or settings.active_connection_index >= len(settings.connections):
            layout.label(text="No connection selected to tweak.", icon='INFO')
            return

        item = settings.connections[settings.active_connection_index]

        box = layout.box()
        box.label(text=f"Tweak: {item.source_bone} -> {item.target_bone}", icon='EDITMODE_HLT')

        col = box.column(align=True)
        col.prop(item, "offset_rot", text="Rotation Offset (deg)")

        col.separator()
        col.prop(item, "offset_loc", text="Translation Offset")

        col.separator()
        col.prop(item, "influence", slider=True, text="Influence")

        row = box.row()
        row.operator("live_retarget.reset_offset", text="Reset Offsets", icon='LOOP_BACK')


class LRT_PT_BakePanel(bpy.types.Panel):
    """Subpanel for baking the retargeted animation."""
    bl_label = "Bake Animation"
    bl_idname = "LRT_PT_bake_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retarget"
    bl_parent_id = "LRT_PT_main_panel"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.live_retarget

        box = layout.box()

        row = box.row(align=True)
        row.operator("live_retarget.sync_timeline_range", text="Sync Frame Range", icon='TIME')

        row_frames = box.row(align=True)
        row_frames.prop(settings, "bake_start_frame", text="Start")
        row_frames.prop(settings, "bake_end_frame", text="End")
        row_frames.prop(settings, "bake_step", text="Step")

        box.prop(settings, "bake_clean_curves", text="Clean Redundant Curves")

        col = box.column()
        col.scale_y = 1.4
        col.operator("live_retarget.bake_animation", text="Bake Animation to Rig", icon='RENDER_ANIMATION')


class LRT_PT_PresetsPanel(bpy.types.Panel):
    """Subpanel for saving and loading JSON mapping profiles."""
    bl_label = "Presets & Profiles"
    bl_idname = "LRT_PT_presets_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retarget"
    bl_parent_id = "LRT_PT_main_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        settings = context.scene.live_retarget

        box = layout.box()
        box.prop(settings, "preset_name", text="Profile Name")

        row = box.row(align=True)
        row.operator("live_retarget.save_preset", text="Save Preset", icon='EXPORT')
        row.operator("live_retarget.load_preset", text="Load Preset", icon='IMPORT')


class LRT_PT_BatchPanel(bpy.types.Panel):
    """Subpanel for batch retargeting multiple FBX files."""
    bl_label = "Batch Retargeting (FBX)"
    bl_idname = "LRT_PT_batch_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retarget"
    bl_parent_id = "LRT_PT_main_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        settings = context.scene.live_retarget

        box = layout.box()
        box.prop(settings, "batch_input_dir", text="FBX Input Folder")
        box.prop(settings, "batch_output_dir", text="Export Output Folder")

        col = box.column()
        col.scale_y = 1.2
        col.operator("live_retarget.batch_retarget", text="Batch Retarget & Export", icon='FILE_FOLDER')


classes = (
    LRT_UL_ConnectionList,
    LRT_PT_MainPanel,
    LRT_PT_LiveTweaksPanel,
    LRT_PT_BakePanel,
    LRT_PT_PresetsPanel,
    LRT_PT_BatchPanel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
