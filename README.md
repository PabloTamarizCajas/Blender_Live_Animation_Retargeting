# Live Animation Retargeting (Blender)

Constraint-based mocap-to-rig retargeting add-on for Blender 4.2+ with real-time offset tweaking, auto-mapping, JSON presets, batch FBX export, and one-click baking. Inspired by the live constraint workflow of Maya's *Animation Retargeting Tool* by Joar Engberg.

## Video

Demo video link will be added here.

## Features

- **Real-Time Viewport Feedback**: Scrub or play back the timeline while constraints evaluate live on the target rig.
- **Live Offset Tweaking**: Adjust rotation offsets (e.g., A-Pose vs. T-Pose correction), translation offsets, and per-bone blend influence (`0.0` to `1.0`), or mute/solo individual connections during playback.
- **Auto-Map**: Matches common mocap skeletons (Mixamo, Rokoko, AccuRIG, Unreal Mannequin) to Blender rigs (Rigify, Auto-Rig Pro, custom rigs).
- **FK and IK Connection Modes**: Supports `Both (Rotation + Location)`, `Rotation Only`, `Location Only`, and dedicated `IK` controller mapping.
- **Non-Destructive Setup**: Uses maintain-offset delta helpers so rest poses stay intact without joint snapping.
- **One-Click Bake & Cleanup**: Bakes live constraints into clean F-Curves / Actions on the target rig and removes temporary helper objects.
- **JSON Presets & Batch FBX**: Save/load bone-mapping profiles (includes `presets/mixamo_to_rigify.json`) and batch-retarget a folder of FBX mocap clips.

## Workflow Comparison (Maya vs. Blender)

```text
Maya Workflow (joaen)                 Blender Live Retargeting
---------------------                 ------------------------
Joint + Controller Selection   -->    Pose Bone Pair Selection
        |                                     |
        v                                     v
Parented Locators              -->    Delta-Inverted Helper Empties
        |                                     |
        v                                     v
parentConstraint               -->    Live Bone Constraints (Copy Transforms/Rot/Loc)
        |                                     |
        v                                     v
Interactive Scrubbing          -->    Viewport Playback + Live Offset Sliders
        |                                     |
        v                                     v
cmds.bakeResults(...)          -->    Native NLA Visual Bake + Helper Cleanup
```

## Installation

### Blender 4.2+ (Extension)
1. Download the release `.zip` (or compress the repository folder as `live_animation_retargeting.zip`).
2. Open `Edit > Preferences > Get Extensions`.
3. Open the top-right menu (`Install from Disk...`) and select the `.zip` file.

### Manual Folder Install
1. Copy the folder into your Blender add-ons directory:
   - Windows: `%APPDATA%\Blender Foundation\Blender\<version>\scripts\addons\`
   - macOS: `~/Library/Application Support/Blender/<version>/scripts/addons/`
   - Linux: `~/.config/blender/<version>/scripts/addons/`
2. Restart Blender and enable **Live Animation Retargeting**.

## Usage

1. Open `View3D > Sidebar (N) > Retarget`.
2. Set `Source (Mocap)` and `Target (Rig)` (or select both armatures and click `Pick from Selection`).
3. Click `Auto-Map All Bones` or pair bones manually with `Connect Selected Bones`.
4. Play back the animation (`Spacebar`) and adjust per-bone offsets in `Live Tweaks` if needed.
5. Click `Sync Frame Range` and `Bake Animation to Rig` to write keyframes and clean up temporary helpers.

## Project Structure

```text
Blender_Live_Animation_Retargeting/
|-- __init__.py
|-- blender_manifest.toml
|-- core.py
|-- operators.py
|-- properties.py
|-- ui.py
|-- presets/
|   `-- mixamo_to_rigify.json
|-- LICENSE
|-- .gitignore
`-- README.md
```

## License

GNU General Public License v3.0 (GPL-3.0). See [LICENSE](LICENSE).

## Author

Pablo Tamariz — Character Rigger, Character Animator, Technical Animator
- Portfolio: https://pablotamariz.com
- GitHub: https://github.com/PabloTamarizCajas
- LinkedIn: https://www.linkedin.com/in/pablotamariz
- ArtStation: https://www.artstation.com/pablotamariz
