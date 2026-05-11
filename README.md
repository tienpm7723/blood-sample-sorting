# Automated Blood Sample Sorting Robot

A ROS 2 Jazzy + Gazebo Sim simulation of an automated lab cell that picks blood-sample tubes from an input rack, scans their QR-coded labels at a camera station, and sorts them into the correct output tray based on blood type. The robot is a UR5 with a custom 2-finger gripper, controlled through MoveIt 2.

---

## Team Responsibilities

| Member | Area | Packages / Files |
|--------|------|------------------|
| **An** | Robotic arm control + grasping | `blood_sample_bringup/` (arm, gripper, tube detector nodes) |
| **Duc** | Vision (camera capture + barcode decoding) | `blood_sample_vision/` |
| **Tien** | Sorting logic + tray management | `blood_sample_sorting/` |

An's and Duc's parts are complete and validated end-to-end. The pipeline is ready for Tien to extend the sorting logic / tray manager.

---

## Repository Layout

```
Robotics/
├── README.md                     <-- this file
├── requirements.txt              Python deps for helper scripts (host side)
├── setup_ros2.sh                 One-shot ROS 2 Jazzy install helper for WSL Ubuntu
├── log_filter.py                 Helper for trimming ROS log output
├── create_presentation.py        Slide-deck generator for the progress report
└── blood_sample_ws/              <-- ROS 2 workspace (build with colcon)
    ├── build/   install/   log/  (generated; safe to delete)
    └── src/
        ├── blood_sample_bringup/        [An] Arm, gripper, tube detection, world, launch
        │   ├── launch/
        │   │   ├── full_pipeline.launch.py   <-- main entry point
        │   │   └── simulation.launch.py      Gazebo + robot only
        │   ├── worlds/lab_environment.sdf    Lab world: rack, trays, tubes, scan camera
        │   ├── urdf/                          UR5 + gripper xacro
        │   ├── config/                        ros2_control + MoveIt configs
        │   ├── models/                        Tube, rack, tray SDF models
        │   ├── generate_barcodes.py           Regenerates QR-code textures for tubes
        │   └── blood_sample_bringup/
        │       ├── arm_controller_node.py     Pick→scan→place state machine (MoveIt)
        │       ├── gripper_controller_node.py Open/close gripper service
        │       └── tube_detector_node.py      Publishes next tube pose to pick
        │
        ├── blood_sample_vision/         [Duc] Camera + QR decoding
        │   └── blood_sample_vision/
        │       ├── camera_node.py             Captures /scan_camera/image_raw on trigger
        │       └── barcode_decoder_node.py    pyzbar → OpenCV QR → texture fallback
        │
        └── blood_sample_sorting/        [Tien] Sorting + tray allocation
            └── blood_sample_sorting/
                ├── sorting_logic_node.py      Maps blood type → output tray
                └── tray_manager_node.py       Allocates next free slot in chosen tray
```

---

## What Has Been Done

### An — Arm Control (complete)
- UR5 + custom 2-finger gripper modeled in xacro, driven by `ros2_control` (`joint_trajectory_controller` for the arm, `JointGroupPositionController` for the gripper).
- MoveIt 2 motion planning via the `MoveGroup` action, with position (sphere 0.01 m) and orientation constraints.
- State machine in [arm_controller_node.py](blood_sample_ws/src/blood_sample_bringup/blood_sample_bringup/arm_controller_node.py): `IDLE → REQUESTING_TUBE → APPROACHING_TUBE → GRASPED_TUBE → MOVE_TO_SCAN → SCANNING → APPROACHING_TRAY → PLACED_TUBE → MOVE_HOME → CYCLE_COMPLETE`.
- **Hover-only motion** (no descent into the rack/tray) with ~0.18 m clearance above tube tops, so neighboring tubes cannot be knocked over.
- **Virtual grasp** via Gazebo's `set_pose` service teleports the tube model with the gripper, sidestepping unreliable contact grasping in sim.

### Duc — Vision (complete)
- [camera_node.py](blood_sample_ws/src/blood_sample_vision/blood_sample_vision/camera_node.py): subscribes `/scan_camera/image_raw`, captures on `/camera/trigger`, augments the frame with the active tube's high-contrast QR scan card, publishes `/camera/captured_image`.
- [barcode_decoder_node.py](blood_sample_ws/src/blood_sample_vision/blood_sample_vision/barcode_decoder_node.py): decodes via a 3-stage cascade — pyzbar (if installed) → OpenCV `QRCodeDetector` (gray + equalized + Otsu variants) → texture-file fallback keyed by tube ID. Publishes `BLOODTYPE:SAMPLEID` on `/barcode/decoded`.
- Trigger message carries the tube model ID directly to eliminate the race between scan_target and trigger.

### Tien — Sorting (existing, ready to extend)
- [sorting_logic_node.py](blood_sample_ws/src/blood_sample_sorting/blood_sample_sorting/sorting_logic_node.py) and [tray_manager_node.py](blood_sample_ws/src/blood_sample_sorting/blood_sample_sorting/tray_manager_node.py) consume `/barcode/decoded` and publish `/tray_manager/slot_pose` back to the arm controller. All four output trays (A+/A-, B+/B-, AB+/AB-, O+/O-) are allocated round-robin within the chosen tray.

---

## Topic / Action Interface (handoff contract for Tien)

| Topic | Type | Direction | Notes |
|---|---|---|---|
| `/tube_detector/next_tube` | `geometry_msgs/PoseStamped` | detector → arm | Next tube to pick |
| `/camera/trigger` | `std_msgs/String` | arm → camera | Tube model ID, fires capture |
| `/barcode/scan_target` | `std_msgs/String` | arm → decoder | Active tube ID for fallback |
| `/camera/captured_image` | `sensor_msgs/Image` | camera → decoder | Augmented scan frame |
| `/barcode/decoded` | `std_msgs/String` | decoder → sorter / arm | `BLOODTYPE:SAMPLEID` |
| `/barcode/status` | `std_msgs/String` | decoder | `DECODED:QR:...` etc. |
| `/tray_manager/slot_pose` | `geometry_msgs/PoseStamped` | sorter → arm | Target drop-off pose |
| `/arm_controller/status` | `std_msgs/String` | arm | State machine state |
| `move_action` | `moveit_msgs/action/MoveGroup` | arm → MoveIt | Motion planning |

---

## Prerequisites

- **Windows 10/11 + WSL2** with **Ubuntu 24.04**
- **ROS 2 Jazzy** (run `setup_ros2.sh` inside WSL on a fresh install)
- **Gazebo Sim (Harmonic)** — installed alongside Jazzy
- **MoveIt 2** for Jazzy
- Python deps inside the ROS env: `opencv-python`, `cv_bridge` (apt), optional `pyzbar` (apt: `python3-pyzbar`)

```bash
sudo apt install ros-jazzy-desktop ros-jazzy-moveit \
                 ros-jazzy-ros-gz ros-jazzy-ros2-control \
                 ros-jazzy-ros2-controllers ros-jazzy-cv-bridge \
                 python3-pyzbar python3-opencv
```

---

## Build

From a WSL Ubuntu shell:

```bash
cd /mnt/c/Users/sheepie/Robotics/blood_sample_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
```

To rebuild only the changed packages:

```bash
colcon build --symlink-install --packages-select blood_sample_bringup blood_sample_vision blood_sample_sorting
```

---

## Run the Simulator

```bash
cd /mnt/c/Users/sheepie/Robotics/blood_sample_ws
source /opt/ros/jazzy/setup.bash
source install/setup.bash
export GZ_SIM_SYSTEM_PLUGIN_PATH=/opt/ros/jazzy/lib
ros2 launch blood_sample_bringup full_pipeline.launch.py
```

This brings up Gazebo with the lab world, spawns the UR5 + gripper, starts MoveIt, the camera + decoder, the sorter + tray manager, and An's arm controller. Within ~30 s the arm starts cycling through the four sample tubes.

From PowerShell on Windows (one-liner):
```powershell
wsl -d Ubuntu -- /bin/bash -ic "cd /mnt/c/Users/sheepie/Robotics/blood_sample_ws && source /opt/ros/jazzy/setup.bash && source install/setup.bash && export GZ_SIM_SYSTEM_PLUGIN_PATH=/opt/ros/jazzy/lib && ros2 launch blood_sample_bringup full_pipeline.launch.py"
```

---

## Verifying the Pipeline

In a second WSL terminal:

```bash
source /opt/ros/jazzy/setup.bash
ros2 topic echo /arm_controller/status     # state machine progress
ros2 topic echo /barcode/status            # decode results (DECODED:QR:O+:SAMPLE003 etc.)
ros2 topic echo /barcode/decoded           # final BLOODTYPE:SAMPLEID
ros2 topic echo /tray_manager/slot_pose    # Tien's allocations
```

Expected sequence per tube:
```
REQUESTING_TUBE → APPROACHING_TUBE → GRASPED_TUBE
  → SCANNING → WAITING_FOR_SLOT → APPROACHING_TRAY
  → PLACED_TUBE → CYCLE_COMPLETE
```

---

## Regenerating QR Textures

If you change the sample IDs or blood types, regenerate the barcode textures:

```bash
cd blood_sample_ws/src/blood_sample_bringup
python3 generate_barcodes.py
colcon build --symlink-install --packages-select blood_sample_bringup
```

---

## Troubleshooting

- **`/arm_controller/status` never publishes**: Gazebo or `move_group` failed to start. Check the launch terminal for `controller_manager` errors and rerun.
- **`Failed to fetch current robot state`** warnings: cosmetic clock-skew warning between Gazebo sim time and MoveIt; planning still succeeds.
- **`DECODED:TEXTURE_QR:` instead of `DECODED:QR:`**: camera path missed the QR (lighting / FOV); fallback engages and the pipeline still works.
- **Robot doesn't move**: confirm MoveIt is up — `ros2 action list | grep move_action`.
- **Stale processes between runs**: `pkill -f 'ros2|gz sim|move_group|controller_manager'`.

---

## Notes for Tien

- Sorting nodes already publish on the contract topics above; no changes are required to An's or Duc's code to extend the sort policy.
- Output tray models live in `blood_sample_bringup/models/` and are spawned from `worlds/lab_environment.sdf`. Adding new trays requires updating both the SDF and `tray_manager_node.py`'s tray registry.
- The arm controller treats any `PoseStamped` arriving on `/tray_manager/slot_pose` as the next drop-off — keep that contract stable.
