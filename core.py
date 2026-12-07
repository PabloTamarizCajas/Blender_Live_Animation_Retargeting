import bpy
import math
from mathutils import Matrix, Euler, Vector


HELPER_COLLECTION_NAME = "_LiveRetarget_Helpers_"
CONSTRAINT_PREFIX = "_LRT_"


def get_or_create_helper_collection(context):
    """Returns or creates a dedicated collection for retargeting helper objects."""
    col = bpy.data.collections.get(HELPER_COLLECTION_NAME)
    if not col:
        col = bpy.data.collections.new(HELPER_COLLECTION_NAME)
        context.scene.collection.children.link(col)
        # Exclude from renders
        col.hide_render = True
    return col


def cleanup_all_helpers(context):
    """Deletes all helper empties created by the addon and removes the helper collection."""
    to_delete = [obj for obj in bpy.data.objects if obj.name.startswith("_LRT_")]
    for obj in to_delete:
        bpy.data.objects.remove(obj, do_unlink=True)

    col = bpy.data.collections.get(HELPER_COLLECTION_NAME)
    if col:
        bpy.data.collections.remove(col)


def remove_target_constraints(target_arm, target_bone_name):
    """Removes any existing Live Retargeting constraints from a target pose bone."""
    if not target_arm or target_bone_name not in target_arm.pose.bones:
        return
    pbone = target_arm.pose.bones[target_bone_name]
    for c in list(pbone.constraints):
        if c.name.startswith(CONSTRAINT_PREFIX):
            pbone.constraints.remove(c)


def create_connection(context, settings, source_bone_name, target_bone_name, mode='BOTH', maintain_offset=True, snap_to_position=False):
    """
    Creates an interactive live connection between source_bone and target_bone.
    Positions a helper Empty with the exact relative delta, parents it to the source bone,
    and constrains the target bone to the Empty.
    """
    source_arm = settings.source_armature
    target_arm = settings.target_armature

    if not source_arm or not target_arm:
        return False, "Both Source and Target armatures must be specified."

    source_pbone = source_arm.pose.bones.get(source_bone_name)
    target_pbone = target_arm.pose.bones.get(target_bone_name)

    if not source_pbone:
        return False, f"Source bone '{source_bone_name}' not found in '{source_arm.name}'."
    if not target_pbone:
        return False, f"Target bone '{target_bone_name}' not found in '{target_arm.name}'."

    # Compute world matrices at current frame
    mat_source_world = source_arm.matrix_world @ source_pbone.matrix
    mat_target_world = target_arm.matrix_world @ target_pbone.matrix

    helper_col = get_or_create_helper_collection(context)

    # Helper empty naming
    empty_name = f"_LRT_{target_bone_name}"
    existing_empty = bpy.data.objects.get(empty_name)
    if existing_empty:
        bpy.data.objects.remove(existing_empty, do_unlink=True)

    empty = bpy.data.objects.new(empty_name, None)
    empty.empty_display_type = 'SPHERE' if mode == 'LOCATION' else 'PLAIN_AXES'
    empty.empty_display_size = 0.08
    helper_col.objects.link(empty)

    # Determine desired world matrix:
    # If snap_to_position: align directly to source joint world matrix
    # If maintain_offset: keep target bone's current world matrix
    if snap_to_position or not maintain_offset:
        desired_world_mat = mat_source_world.copy()
    else:
        desired_world_mat = mat_target_world.copy()

    empty.matrix_world = desired_world_mat

    # Parent empty to source bone
    empty.parent = source_arm
    empty.parent_type = 'BONE'
    empty.parent_bone = source_bone_name

    # Set parent inverse so empty maintains desired_world_mat without jumping
    # Desired = ParentWorld @ parent_inverse @ Basis(Identity)
    # parent_inverse = ParentWorld.inverted() @ Desired
    empty.matrix_parent_inverse = mat_source_world.inverted() @ desired_world_mat

    # Ensure zero local transform baseline
    empty.location = (0.0, 0.0, 0.0)
    empty.rotation_euler = (0.0, 0.0, 0.0)
    empty.scale = (1.0, 1.0, 1.0)

    # Clean existing retarget constraints on target bone
    remove_target_constraints(target_arm, target_bone_name)

    # Add appropriate constraints on target pose bone
    if mode == 'BOTH':
        c = target_pbone.constraints.new('COPY_TRANSFORMS')
        c.name = f"{CONSTRAINT_PREFIX}TRANSFORMS"
        c.target = empty
        c.target_space = 'WORLD'
        c.owner_space = 'WORLD'

    elif mode == 'ROTATION':
        c = target_pbone.constraints.new('COPY_ROTATION')
        c.name = f"{CONSTRAINT_PREFIX}ROTATION"
        c.target = empty
        c.target_space = 'WORLD'
        c.owner_space = 'WORLD'

    elif mode == 'LOCATION':
        c = target_pbone.constraints.new('COPY_LOCATION')
        c.name = f"{CONSTRAINT_PREFIX}LOCATION"
        c.target = empty
        c.target_space = 'WORLD'
        c.owner_space = 'WORLD'

    elif mode == 'IK':
        c_loc = target_pbone.constraints.new('COPY_LOCATION')
        c_loc.name = f"{CONSTRAINT_PREFIX}IK_LOC"
        c_loc.target = empty
        c_loc.target_space = 'WORLD'
        c_loc.owner_space = 'WORLD'

        c_rot = target_pbone.constraints.new('COPY_ROTATION')
        c_rot.name = f"{CONSTRAINT_PREFIX}IK_ROT"
        c_rot.target = empty
        c_rot.target_space = 'WORLD'
        c_rot.owner_space = 'WORLD'

    # Register pair in settings collection
    pair_item = None
    for item in settings.connections:
        if item.target_bone == target_bone_name:
            pair_item = item
            break

    if not pair_item:
        pair_item = settings.connections.add()

    pair_item.source_bone = source_bone_name
    pair_item.target_bone = target_bone_name
    pair_item.mode = mode
    pair_item.offset_rot = (0.0, 0.0, 0.0)
    pair_item.offset_loc = (0.0, 0.0, 0.0)
    pair_item.influence = 1.0
    pair_item.is_muted = False
    pair_item.helper_empty_name = empty_name

    context.view_layer.update()
    return True, f"Connected '{source_bone_name}' -> '{target_bone_name}'"


def update_helper_transform(item, context):
    """Applies user offset sliders (Euler degrees and translation) to the helper empty in real time."""
    if not item.helper_empty_name:
        return
    empty = bpy.data.objects.get(item.helper_empty_name)
    if not empty:
        return

    # Convert Euler degrees to radians
    empty.rotation_euler = Euler((
        math.radians(item.offset_rot[0]),
        math.radians(item.offset_rot[1]),
        math.radians(item.offset_rot[2])
    ), 'XYZ')

    empty.location = Vector(item.offset_loc)
    context.view_layer.update()


def update_constraint_influence(item, context):
    """Updates constraint influence dynamically from the UI slider."""
    settings = context.scene.live_retarget
    if not settings.target_armature or item.target_bone not in settings.target_armature.pose.bones:
        return

    pbone = settings.target_armature.pose.bones[item.target_bone]
    for c in pbone.constraints:
        if c.name.startswith(CONSTRAINT_PREFIX):
            c.influence = item.influence
    context.view_layer.update()


def update_constraint_mute(item, context):
    """Mutes or unmutes constraints dynamically from the UI."""
    settings = context.scene.live_retarget
    if not settings.target_armature or item.target_bone not in settings.target_armature.pose.bones:
        return

    pbone = settings.target_armature.pose.bones[item.target_bone]
    for c in pbone.constraints:
        if c.name.startswith(CONSTRAINT_PREFIX):
            c.mute = item.is_muted
    context.view_layer.update()


def remove_single_connection(context, settings, index):
    """Removes a single connection by index, cleaning up its constraint and empty."""
    if index < 0 or index >= len(settings.connections):
        return

    item = settings.connections[index]
    if item.helper_empty_name:
        empty = bpy.data.objects.get(item.helper_empty_name)
        if empty:
            bpy.data.objects.remove(empty, do_unlink=True)

    if settings.target_armature:
        remove_target_constraints(settings.target_armature, item.target_bone)

    settings.connections.remove(index)
    if settings.active_connection_index >= len(settings.connections):
        settings.active_connection_index = max(0, len(settings.connections) - 1)
    context.view_layer.update()


def remove_all_connections(context, settings):
    """Removes all active connections and cleans up the scene."""
    if settings.target_armature:
        for item in settings.connections:
            remove_target_constraints(settings.target_armature, item.target_bone)

    cleanup_all_helpers(context)
    settings.connections.clear()
    settings.active_connection_index = 0
    context.view_layer.update()


def bake_retarget_animation(context, settings):
    """
    Bakes the retargeted motion directly into standard F-Curves / Action on the target rig,
    then automatically clears all temporary constraints and helper objects.
    """
    target_arm = settings.target_armature
    source_arm = settings.source_armature

    if not target_arm or not target_arm.pose:
        return False, "Target Armature is not valid."

    if len(settings.connections) == 0:
        return False, "No active connections to bake."

    # Ensure target armature is active and in Pose Mode
    context.view_layer.objects.active = target_arm
    target_arm.select_set(True)

    original_mode = context.mode
    if context.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')

    # Deselect all, then select only bones that have active connections
    bpy.ops.pose.select_all(action='DESELECT')
    connected_count = 0
    for item in settings.connections:
        pbone = target_arm.pose.bones.get(item.target_bone)
        if pbone:
            pbone.bone.select = True
            connected_count += 1

    if connected_count == 0:
        if original_mode != 'POSE':
            bpy.ops.object.mode_set(mode='OBJECT')
        return False, "None of the connected target bones were found on the rig."

    # Perform Blender native NLA visual baking
    bpy.ops.nla.bake(
        frame_start=settings.bake_start_frame,
        frame_end=settings.bake_end_frame,
        step=settings.bake_step,
        only_selected=True,
        visual_keying=True,
        clear_constraints=True,
        clear_parents=False,
        use_current_action=False,
        clean_curves=settings.bake_clean_curves,
        bake_types={'POSE'}
    )

    # Rename generated action nicely
    src_name = source_arm.name if source_arm else "Mocap"
    action_name = f"{target_arm.name}_{src_name}_Retargeted"
    if target_arm.animation_data and target_arm.animation_data.action:
        target_arm.animation_data.action.name = action_name

    # Clean up helper empties and collection
    cleanup_all_helpers(context)
    settings.connections.clear()
    settings.active_connection_index = 0

    return True, f"Baked {connected_count} bones to Action '{action_name}' ({settings.bake_start_frame}-{settings.bake_end_frame})"


# Standard mapping heuristics for popular rigs (Mixamo, Rigify, MakeHuman, etc.)
STANDARD_MAPPINGS = [
    # Hips / Pelvis / Root
    (["mixamorig:hips", "hips", "pelvis", "b_root", "root"], ["torso", "hips", "pelvis", "root", "c_pos"]),
    # Spine hierarchy
    (["mixamorig:spine", "spine", "spine_01", "spine1"], ["spine", "spine_01", "spine.001"]),
    (["mixamorig:spine1", "spine1", "spine_02"], ["spine.002", "spine_02", "chest"]),
    (["mixamorig:spine2", "spine2", "spine_03"], ["spine.003", "chest", "upper_chest"]),
    # Neck and Head
    (["mixamorig:neck", "neck", "neck_01"], ["neck", "neck.001"]),
    (["mixamorig:head", "head", "head_01"], ["head"]),
    # Left Arm
    (["mixamorig:leftshoulder", "leftshoulder", "shoulder.l", "clavicle_l"], ["shoulder.l", "clavicle.l"]),
    (["mixamorig:leftarm", "leftarm", "arm.l", "upperarm_l"], ["upper_arm.l", "arm.l", "upperarm_l"]),
    (["mixamorig:leftforearm", "leftforearm", "forearm.l", "lowerarm_l"], ["forearm.l", "lowerarm_l"]),
    (["mixamorig:lefthand", "lefthand", "hand.l", "hand_l"], ["hand.l", "hand_ik.l", "hand_fk.l"]),
    # Right Arm
    (["mixamorig:rightshoulder", "rightshoulder", "shoulder.r", "clavicle_r"], ["shoulder.r", "clavicle.r"]),
    (["mixamorig:rightarm", "rightarm", "arm.r", "upperarm_r"], ["upper_arm.r", "arm.r", "upperarm_r"]),
    (["mixamorig:rightforearm", "rightforearm", "forearm.r", "lowerarm_r"], ["forearm.r", "lowerarm_r"]),
    (["mixamorig:righthand", "righthand", "hand.r", "hand_r"], ["hand.r", "hand_ik.r", "hand_fk.r"]),
    # Left Leg
    (["mixamorig:leftupleg", "leftupleg", "thigh.l", "thigh_l"], ["thigh.l", "upper_leg.l", "thigh_fk.l"]),
    (["mixamorig:leftleg", "leftleg", "shin.l", "calf_l"], ["shin.l", "lower_leg.l", "shin_fk.l"]),
    (["mixamorig:leftfoot", "leftfoot", "foot.l", "foot_l"], ["foot.l", "foot_ik.l", "foot_fk.l"]),
    (["mixamorig:lefttoebase", "lefttoebase", "toe.l", "ball_l"], ["toe.l", "toes_ik.l", "toe_fk.l"]),
    # Right Leg
    (["mixamorig:rightupleg", "rightupleg", "thigh.r", "thigh_r"], ["thigh.r", "upper_leg.r", "thigh_fk.r"]),
    (["mixamorig:rightleg", "rightleg", "shin.r", "calf_r"], ["shin.r", "lower_leg.r", "shin_fk.r"]),
    (["mixamorig:rightfoot", "rightfoot", "foot.r", "foot_r"], ["foot.r", "foot_ik.r", "foot_fk.r"]),
    (["mixamorig:righttoebase", "righttoebase", "toe.r", "ball_r"], ["toe.r", "toes_ik.r", "toe_fk.r"]),
]


def clean_bone_name(name):
    """Strips common namespace prefixes and separators for fuzzy matching."""
    s = name.lower()
    for prefix in ["mixamorig:", "mixamorig_", "b_", "def-", "org-", "mch-", "root_"]:
        if s.startswith(prefix):
            s = s[len(prefix):]
    return s.replace("_", "").replace(".", "").replace("-", "")


def auto_detect_mappings(source_arm, target_arm):
    """
    Scans source and target armatures to suggest matching bone pairs
    based on standard nomenclature patterns and exact/fuzzy name matching.
    """
    matches = []
    if not source_arm or not target_arm:
        return matches

    src_bones = {clean_bone_name(b.name): b.name for b in source_arm.pose.bones}
    tgt_bones = {clean_bone_name(b.name): b.name for b in target_arm.pose.bones}

    # 1. Exact cleaned name matching
    matched_targets = set()
    for clean_src, real_src in src_bones.items():
        if clean_src in tgt_bones:
            real_tgt = tgt_bones[clean_src]
            mode = 'LOCATION' if 'hip' in clean_src or 'root' in clean_src else 'ROTATION'
            matches.append((real_src, real_tgt, mode))
            matched_targets.add(real_tgt)

    # 2. Heuristic catalog matching for unmapped bones
    already_mapped_src = {m[0] for m in matches}
    for src_patterns, tgt_patterns in STANDARD_MAPPINGS:
        found_src = None
        for sp in src_patterns:
            for b in source_arm.pose.bones:
                if b.name.lower() == sp or clean_bone_name(b.name) == clean_bone_name(sp):
                    if b.name not in already_mapped_src:
                        found_src = b.name
                        break
            if found_src:
                break

        if not found_src:
            continue

        found_tgt = None
        for tp in tgt_patterns:
            for b in target_arm.pose.bones:
                if b.name.lower() == tp or clean_bone_name(b.name) == clean_bone_name(tp):
                    if b.name not in matched_targets:
                        found_tgt = b.name
                        break
            if found_tgt:
                break

        if found_src and found_tgt:
            mode = 'BOTH' if ('hip' in found_src.lower() or 'pelvis' in found_src.lower()) else 'ROTATION'
            matches.append((found_src, found_tgt, mode))
            already_mapped_src.add(found_src)
            matched_targets.add(found_tgt)

    return matches
