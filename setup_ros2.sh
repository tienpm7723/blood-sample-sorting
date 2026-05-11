#!/bin/bash
# ROS 2 Jazzy Setup Script for Ubuntu 24.04 (WSL)
# Project: Automated Blood Sample Sorting via Simulated Robotic Arm
set -e

echo "============================================"
echo "  ROS 2 Jazzy Setup for Ubuntu 24.04 (WSL)"
echo "============================================"

# 1. Ensure locale is set
echo "[1/8] Setting up locale..."
sudo apt update && sudo apt install -y locales
sudo locale-gen en_US en_US.UTF-8
sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
export LANG=en_US.UTF-8

# 2. Add ROS 2 apt repository
echo "[2/8] Adding ROS 2 repository..."
sudo apt install -y software-properties-common curl
sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
sudo apt update

# 3. Install ROS 2 Jazzy Desktop (includes RViz, rqt, demos)
echo "[3/8] Installing ROS 2 Jazzy Desktop (this may take a while)..."
sudo apt install -y ros-jazzy-desktop

# 4. Install development tools (colcon, rosdep, etc.)
echo "[4/8] Installing ROS 2 development tools..."
sudo apt install -y ros-dev-tools python3-colcon-common-extensions python3-rosdep

# 5. Install Gazebo (ros_gz integration for Jazzy)
echo "[5/8] Installing Gazebo..."
sudo apt install -y ros-jazzy-ros-gz

# 6. Install MoveIt 2
echo "[6/8] Installing MoveIt 2..."
sudo apt install -y ros-jazzy-moveit

# 7. Install UR robot packages
echo "[7/8] Installing Universal Robots UR packages..."
sudo apt install -y ros-jazzy-ur-robot-driver ros-jazzy-ur-description ros-jazzy-ur-moveit-config || {
    echo "Note: Some UR packages may not be available as apt packages for Jazzy."
    echo "They can be built from source later if needed."
}

# 8. Install Python dependencies for the project
echo "[8/8] Installing Python dependencies..."
sudo apt install -y python3-opencv python3-pip python3-numpy python3-pil
pip3 install --break-system-packages pyzbar 2>/dev/null || pip3 install pyzbar 2>/dev/null || {
    sudo apt install -y python3-pyzbar 2>/dev/null || echo "pyzbar will need manual installation"
}

# Initialize rosdep
echo "Initializing rosdep..."
sudo rosdep init 2>/dev/null || true
rosdep update

# Add ROS 2 sourcing to bashrc
echo "Configuring shell..."
grep -q "source /opt/ros/jazzy/setup.bash" ~/.bashrc || echo "source /opt/ros/jazzy/setup.bash" >> ~/.bashrc

echo ""
echo "============================================"
echo "  ROS 2 Jazzy Setup Complete!"
echo "============================================"
echo ""
echo "ROS 2 distro: Jazzy (for Ubuntu 24.04)"
echo ""
echo "Note: Your project proposal mentions ROS 2 Humble/Iron,"
echo "but Ubuntu 24.04 requires Jazzy. The APIs are compatible."
echo ""
echo "To activate in any new terminal:"
echo "  source /opt/ros/jazzy/setup.bash"
echo ""
echo "Installed components:"
echo "  - ROS 2 Jazzy Desktop (RViz, rqt, core)"
echo "  - Gazebo (ros_gz bridge)"
echo "  - MoveIt 2 (motion planning)"
echo "  - UR robot packages (if available)"
echo "  - OpenCV, pyzbar, numpy, pillow"
echo ""
