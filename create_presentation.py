"""Generate ELEC4060 Progress Report 1 PowerPoint presentation."""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

# Theme colours
BG_DARK = RGBColor(0x1A, 0x1A, 0x2E)
BG_MID = RGBColor(0x22, 0x22, 0x3A)
ACCENT = RGBColor(0x00, 0xB4, 0xD8)
ACCENT2 = RGBColor(0x48, 0xCA, 0xE4)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GREY = RGBColor(0xCC, 0xCC, 0xCC)
GREEN = RGBColor(0x06, 0xD6, 0xA0)
ORANGE = RGBColor(0xFF, 0xD1, 0x66)
RED_SOFT = RGBColor(0xEF, 0x47, 0x6F)

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

# ── Helper functions ──

def add_bg(slide, color=BG_DARK):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_text_box(slide, left, top, width, height, text, font_size=18,
                 color=WHITE, bold=False, alignment=PP_ALIGN.LEFT, font_name='Calibri'):
    txBox = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = txBox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(font_size)
    p.font.color.rgb = color
    p.font.bold = bold
    p.font.name = font_name
    p.alignment = alignment
    return txBox


def add_bullet_list(slide, left, top, width, height, items, font_size=16,
                    color=LIGHT_GREY, bullet_color=ACCENT):
    txBox = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = txBox.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.space_before = Pt(6)
        p.space_after = Pt(4)

        # Bullet character
        run_b = p.add_run()
        run_b.text = "▸ "
        run_b.font.size = Pt(font_size)
        run_b.font.color.rgb = bullet_color
        run_b.font.name = 'Calibri'

        run_t = p.add_run()
        run_t.text = item
        run_t.font.size = Pt(font_size)
        run_t.font.color.rgb = color
        run_t.font.name = 'Calibri'
    return txBox


def add_accent_line(slide, left, top, width, color=ACCENT):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(left), Inches(top), Inches(width), Pt(3)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    return shape


def add_card(slide, left, top, width, height, title, items,
             card_color=BG_MID, title_color=ACCENT, item_color=LIGHT_GREY):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = card_color
    shape.line.color.rgb = RGBColor(0x33, 0x33, 0x55)
    shape.line.width = Pt(1)

    add_text_box(slide, left + 0.2, top + 0.15, width - 0.4, 0.4,
                 title, font_size=16, color=title_color, bold=True)
    add_bullet_list(slide, left + 0.2, top + 0.55, width - 0.4, height - 0.7,
                    items, font_size=13, color=item_color)


def slide_number(slide, num, total):
    add_text_box(slide, 11.8, 7.0, 1.3, 0.4, f"{num} / {total}",
                 font_size=11, color=RGBColor(0x66, 0x66, 0x88),
                 alignment=PP_ALIGN.RIGHT)


TOTAL_SLIDES = 8

# ══════════════════════════════════════════════════════════════
# SLIDE 1 — TITLE
# ══════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(prs.slide_layouts[6])  # blank
add_bg(sl)
add_accent_line(sl, 2.5, 2.9, 8.3)

add_text_box(sl, 1.5, 1.5, 10.3, 1.2,
             "Automated Blood Sample Sorting",
             font_size=40, color=WHITE, bold=True, alignment=PP_ALIGN.CENTER)
add_text_box(sl, 1.5, 2.3, 10.3, 0.6,
             "via Simulated Robotic Arm",
             font_size=28, color=ACCENT2, alignment=PP_ALIGN.CENTER)

add_text_box(sl, 1.5, 3.3, 10.3, 0.5,
             "ELEC4060  •  Progress Report 1",
             font_size=18, color=LIGHT_GREY, alignment=PP_ALIGN.CENTER)
add_text_box(sl, 1.5, 4.0, 10.3, 0.5,
             "Team of 3  •  April 2026",
             font_size=16, color=RGBColor(0x88, 0x88, 0xAA), alignment=PP_ALIGN.CENTER)
slide_number(sl, 1, TOTAL_SLIDES)

# ══════════════════════════════════════════════════════════════
# SLIDE 2 — PROJECT OBJECTIVES
# ══════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(sl)
add_text_box(sl, 0.8, 0.4, 6, 0.6, "Project Objectives", font_size=32, color=WHITE, bold=True)
add_accent_line(sl, 0.8, 0.95, 3.5)

add_bullet_list(sl, 0.8, 1.3, 11.5, 5.5, [
    "Simulate a UR5 arm that picks up blood tubes, scans barcodes, and sorts them into trays",
    "Full pick → scan → sort → place cycle in Gazebo",
    "Modular ROS 2 nodes so vision, control, and sorting can be developed independently",
    "Hardcoded tube positions for now — CV detection planned for Phase 2",
], font_size=18, color=LIGHT_GREY)

add_card(sl, 0.8, 5.5, 5.5, 1.5, "Hardware", [
    "UR5 arm (6 DOF, 850mm reach)",
    "2-finger parallel gripper",
    "8 output trays, 4 tubes per run",
], title_color=ACCENT)

add_card(sl, 6.8, 5.5, 5.7, 1.5, "Software", [
    "ROS 2 Jazzy + Gazebo Harmonic + MoveIt 2",
    "gz_ros2_control, OMPL, KDL",
    "Python 3.12, Ubuntu 24.04 (WSL)",
], title_color=ACCENT)

slide_number(sl, 2, TOTAL_SLIDES)

# ══════════════════════════════════════════════════════════════
# SLIDE 3 — SYSTEM ARCHITECTURE
# ══════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(sl)
add_text_box(sl, 0.8, 0.4, 8, 0.6, "System Architecture", font_size=32, color=WHITE, bold=True)
add_accent_line(sl, 0.8, 0.95, 3.5)

add_text_box(sl, 0.8, 1.2, 11.5, 0.4,
             "3 packages  •  7 nodes  •  2 launch files",
             font_size=16, color=LIGHT_GREY)

# Package cards
add_card(sl, 0.5, 1.8, 3.8, 3.0, "blood_sample_bringup", [
    "arm_controller — state machine",
    "gripper_controller — open/close",
    "tube_detector — tube positions",
    "Launch files, URDF, configs",
], title_color=GREEN)

add_card(sl, 4.6, 1.8, 3.8, 3.0, "blood_sample_vision", [
    "barcode_decoder — pyzbar",
    "    (mock fallback for now)",
    "camera_node — camera feed",
    "    at scan station",
], title_color=ORANGE)

add_card(sl, 8.7, 1.8, 3.8, 3.0, "blood_sample_sorting", [
    "sorting_logic — blood type",
    "    → tray mapping (8 types)",
    "tray_manager — slot allocation",
    "    2×2 grid per tray",
], title_color=RED_SOFT)

# Infrastructure row
add_card(sl, 0.5, 5.2, 5.8, 2.0, "Simulation", [
    "Gazebo Harmonic — physics + camera sensor",
    "gz_ros2_control — JTC + gripper interface",
    "MoveIt 2 — OMPL planning + KDL IK",
    "ros_gz_bridge — clock + camera relay",
], title_color=ACCENT2)

add_card(sl, 6.6, 5.2, 5.9, 2.0, "Controllers", [
    "joint_trajectory_controller (6 arm joints)",
    "joint_state_broadcaster",
    "gripper_controller (2 finger joints)",
    "MoveGroup action server",
], title_color=ACCENT2)

slide_number(sl, 3, TOTAL_SLIDES)

# ══════════════════════════════════════════════════════════════
# SLIDE 4 — STATE MACHINE
# ══════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(sl)
add_text_box(sl, 0.8, 0.4, 8, 0.6, "Arm Controller — State Machine", font_size=32, color=WHITE, bold=True)
add_accent_line(sl, 0.8, 0.95, 4.5)

# State flow boxes
states = [
    ("IDLE",             "Request next tube",         0.3, 1.5, GREEN),
    ("WAITING\nFOR TUBE","Receive tube pose",          2.3, 1.5, LIGHT_GREY),
    ("APPROACH\nPICK",   "Move above tube\n(+8cm)",   4.3, 1.5, ACCENT),
    ("PICK\nDOWN",       "Descend to tube\ncenter",    6.3, 1.5, ACCENT),
    ("CLOSE\nGRIPPER",   "Grasp tube",                 8.3, 1.5, ORANGE),
    ("MOVE TO\nSCAN",    "Go to scan station",        10.3, 1.5, ACCENT),
    ("WAITING\nDECODE",  "Barcode decode\n(15-frame)", 10.3, 3.6, ORANGE),
    ("WAITING\nSLOT",    "Get tray slot\nfrom manager", 8.3, 3.6, LIGHT_GREY),
    ("APPROACH\nPLACE",  "Move above slot\n(+8cm)",    6.3, 3.6, ACCENT),
    ("PLACE\nDOWN",      "Descend, open\ngripper",     4.3, 3.6, ACCENT),
    ("MOVE\nHOME",       "Return to\nhome pose",       2.3, 3.6, GREEN),
]

for label, desc, x, y, color in states:
    # State box
    shape = sl.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(x), Inches(y), Inches(1.7), Inches(0.75)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = BG_MID
    shape.line.color.rgb = color
    shape.line.width = Pt(2)
    tf = shape.text_frame
    tf.word_wrap = True
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    for i, line in enumerate(label.split('\n')):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
            p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = line
        run.font.size = Pt(11)
        run.font.color.rgb = color
        run.font.bold = True
        run.font.name = 'Calibri'

    # Description below
    add_text_box(sl, x - 0.05, y + 0.8, 1.8, 0.65, desc,
                 font_size=10, color=RGBColor(0x99, 0x99, 0xBB),
                 alignment=PP_ALIGN.CENTER)

# Arrow hint text
add_text_box(sl, 0.3, 2.55, 11.5, 0.3,
             "→  →  →  →  →  →",
             font_size=20, color=RGBColor(0x44, 0x44, 0x66), alignment=PP_ALIGN.CENTER)
add_text_box(sl, 0.3, 4.65, 11.5, 0.3,
             "←  ←  ←  ←  ←",
             font_size=20, color=RGBColor(0x44, 0x44, 0x66), alignment=PP_ALIGN.CENTER)

# Key details
add_card(sl, 0.5, 5.5, 5.8, 1.6, "Tick Design", [
    "2s tick interval, 5 retries per step",
    "Monitors JTC to prevent overlapping moves",
    "Skips tube if max retries exceeded",
], title_color=GREEN)

add_card(sl, 6.6, 5.5, 5.9, 1.6, "Key Values", [
    "HOME (0.3, 0, 0.6) — SCAN (0, 0.35, 0.6)",
    "Approach: 8cm above target",
    "TCP offset: 6cm (tool0 to fingertip)",
], title_color=GREEN)

slide_number(sl, 4, TOTAL_SLIDES)

# ══════════════════════════════════════════════════════════════
# SLIDE 5 — LAB ENVIRONMENT
# ══════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(sl)
add_text_box(sl, 0.8, 0.4, 8, 0.6, "Gazebo Lab Environment", font_size=32, color=WHITE, bold=True)
add_accent_line(sl, 0.8, 0.95, 4.0)

add_text_box(sl, 0.8, 1.2, 11.5, 0.5,
             "Custom SDF world — lab table, trays, camera, and tube models",
             font_size=16, color=LIGHT_GREY)

# Tray layout
add_text_box(sl, 0.8, 1.9, 6, 0.4, "Output Tray Layout (8 blood types)",
             font_size=18, color=WHITE, bold=True)

tray_data = [
    # row 1
    ("A+", 0.8, 2.5, RGBColor(0xCC, 0x22, 0x22)),
    ("A−", 0.8, 3.0, RGBColor(0xCC, 0x66, 0x33)),
    ("B+", 0.8, 3.5, RGBColor(0x33, 0x99, 0x33)),
    ("B−", 0.8, 4.0, RGBColor(0x33, 0xCC, 0x66)),
    ("AB+", 3.5, 2.5, RGBColor(0x99, 0x33, 0x99)),
    ("AB−", 3.5, 3.0, RGBColor(0x99, 0x66, 0x99)),
    ("O+", 3.5, 3.5, RGBColor(0x33, 0x33, 0xCC)),
    ("O−", 3.5, 4.0, RGBColor(0x66, 0x66, 0xCC)),
]

for label, x, y, color in tray_data:
    shape = sl.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(x), Inches(y), Inches(2.2), Inches(0.42)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    tf = shape.text_frame
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    run = tf.paragraphs[0].add_run()
    run.text = label + "  (2×2 grid, 4 slots)"
    run.font.size = Pt(13)
    run.font.color.rgb = WHITE
    run.font.bold = True
    run.font.name = 'Calibri'

# Right side — world details
add_card(sl, 6.5, 1.9, 6.0, 2.8, "World Details", [
    "Lab table: 1.8 × 1.2m",
    "Input tray with 4 tubes (2×2 grid)",
    "Tubes: 6mm radius, 75mm tall, 15g",
    "Camera: 640×480, 60° FOV, 30fps",
    "1ms physics timestep",
], title_color=ACCENT)

# Bottom — insert screenshot placeholder
shape = sl.shapes.add_shape(
    MSO_SHAPE.ROUNDED_RECTANGLE,
    Inches(0.8), Inches(4.8), Inches(11.7), Inches(2.4)
)
shape.fill.solid()
shape.fill.fore_color.rgb = RGBColor(0x2A, 0x2A, 0x44)
shape.line.color.rgb = RGBColor(0x44, 0x44, 0x66)
shape.line.width = Pt(1)
tf = shape.text_frame
tf.paragraphs[0].alignment = PP_ALIGN.CENTER
run = tf.paragraphs[0].add_run()
run.text = "[ INSERT GAZEBO SCREENSHOT HERE ]"
run.font.size = Pt(20)
run.font.color.rgb = RGBColor(0x66, 0x66, 0x88)
run.font.name = 'Calibri'

slide_number(sl, 5, TOTAL_SLIDES)

# ══════════════════════════════════════════════════════════════
# SLIDE 6 — DEMO RESULTS
# ══════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(sl)
add_text_box(sl, 0.8, 0.4, 8, 0.6, "Demo Results", font_size=32, color=WHITE, bold=True)
add_accent_line(sl, 0.8, 0.95, 2.8)

add_text_box(sl, 0.8, 1.2, 11.5, 0.5,
             "Motion planning & state machine cycle working — physical grasping still in progress",
             font_size=18, color=ORANGE, bold=True)

# Results checklist
results = [
    ("✓", "Arm plans & executes trajectories to all tube positions via MoveIt", GREEN),
    ("✓", "Gripper open/close commands sent correctly via gripper_controller", GREEN),
    ("✓", "Arm navigates to scan station, triggers barcode decode", GREEN),
    ("✓", "Mock barcode decoded: A+, B−, O+, AB+ labels assigned", GREEN),
    ("✓", "Sorting logic maps blood type → correct output tray", GREEN),
    ("✓", "Tray manager allocates individual slots (2×2 grid per tray)", GREEN),
    ("✓", "Full 4-tube state machine cycle completes autonomously", GREEN),
    ("✗", "Gazebo lacks physics-based grasp — tubes not yet lifted (WIP)", ORANGE),
]

for i, (icon, text, color) in enumerate(results):
    y = 1.9 + i * 0.52
    # Icon
    add_text_box(sl, 0.8, y, 0.4, 0.4, icon, font_size=20, color=color, bold=True)
    # Text
    add_text_box(sl, 1.3, y, 11.0, 0.4, text, font_size=17, color=LIGHT_GREY)

# Screenshot placeholders
for j, label in enumerate(["[ SCREENSHOT: Arm picking tube ]", "[ SCREENSHOT: Tube in output tray ]"]):
    shape = sl.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(0.8 + j * 6.2), Inches(6.1), Inches(5.8), Inches(1.1)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor(0x2A, 0x2A, 0x44)
    shape.line.color.rgb = RGBColor(0x44, 0x44, 0x66)
    tf = shape.text_frame
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    run = tf.paragraphs[0].add_run()
    run.text = label
    run.font.size = Pt(14)
    run.font.color.rgb = RGBColor(0x66, 0x66, 0x88)

slide_number(sl, 6, TOTAL_SLIDES)

# ══════════════════════════════════════════════════════════════
# SLIDE 7 — CHALLENGES & SOLUTIONS
# ══════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(sl)
add_text_box(sl, 0.8, 0.4, 8, 0.6, "Challenges & Solutions", font_size=32, color=WHITE, bold=True)
add_accent_line(sl, 0.8, 0.95, 4.0)

challenges = [
    ("Trajectory Overlap",
     "MoveIt returned success before JTC finished — caused segfaults",
     "Monitor JTC status, block new goals until done"),
    ("Clock Sync",
     "Controller manager needs sim time, RSP needs wall clock — TF jumps",
     "Hybrid: clock bridge for controllers, wall clock for RSP/MoveIt"),
    ("Gripper Height",
     "Fingers 6cm below tool0 — arm crashes into tubes",
     "Added TCP_OFFSET (6cm) — still tuning approach height"),
    ("IK Singularity",
     "Home pose directly above base — IK solver fails",
     "Moved home to (0.3, 0, 0.6)"),
]

for i, (title, problem, solution) in enumerate(challenges):
    y = 1.3 + i * 1.5
    add_text_box(sl, 0.8, y, 11.5, 0.35, title, font_size=18, color=ORANGE, bold=True)
    add_text_box(sl, 1.1, y + 0.35, 5.3, 0.6, "Problem: " + problem, font_size=13, color=RGBColor(0xBB, 0x88, 0x88))
    add_text_box(sl, 6.8, y + 0.35, 5.7, 0.6, "Fix: " + solution, font_size=13, color=RGBColor(0x88, 0xBB, 0x88))

slide_number(sl, 7, TOTAL_SLIDES)

# ══════════════════════════════════════════════════════════════
# SLIDE 8 — NEXT STEPS
# ══════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(sl)
add_text_box(sl, 0.8, 0.4, 8, 0.6, "Next Steps", font_size=32, color=WHITE, bold=True)
add_accent_line(sl, 0.8, 0.95, 2.3)

add_card(sl, 0.5, 1.3, 5.9, 2.5, "Grasping & CV", [
    "Fix gripper approach height",
    "Add physics-based grasping (attach plugin)",
    "CV-based tube detection (OpenCV)",
    "Real barcode decoding (pyzbar)",
], title_color=ORANGE)

add_card(sl, 6.8, 1.3, 5.9, 2.5, "Robustness", [
    "Camera-to-world coordinate transform",
    "Error recovery for dropped tubes",
    "Dynamic re-planning",
    "Headless Gazebo for speed",
], title_color=ACCENT)

add_card(sl, 0.5, 4.2, 5.9, 2.3, "Integration", [
    "Plug in teammate's CV pipeline",
    "Test with real barcode decoding",
    "Larger tube sets (8+)",
], title_color=GREEN)

add_card(sl, 6.8, 4.2, 5.9, 2.3, "Deliverables", [
    "Node diagram (rqt_graph)",
    "Video demo",
    "Final report",
], title_color=GREEN)

slide_number(sl, 8, TOTAL_SLIDES)

# ── Save ──
output_path = r"c:\Users\sheepie\Robotics\ELEC4060_Progress_Report_1.pptx"
prs.save(output_path)
print(f"Presentation saved to: {output_path}")
