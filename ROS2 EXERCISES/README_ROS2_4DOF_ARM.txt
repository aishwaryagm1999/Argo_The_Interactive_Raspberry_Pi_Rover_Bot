ROS 2 JAZZY 4-DOF ROBOT ARM
RUN, TEST, VISUALIZE, AND TRANSFER GUIDE
=======================================

CURRENT SYSTEM
--------------

Ubuntu VirtualBox VM:
  - Ubuntu 24.04
  - ROS 2 Jazzy
  - Workspace: ~/robot_arm_ws

Raspberry Pi:
  - IP: 192.168.0.211
  - TCP servo server: ~/arm_servo_server.py
  - TCP port: 5005
  - PCA9685 servo controller

Servo mapping:
  base  -> PCA9685 channel 0
  claw  -> PCA9685 channel 1
  left  -> PCA9685 channel 2
  right -> PCA9685 channel 3

Physical meanings:
  base  -> rotates the full arm
  left  -> raises and lowers the arm
  right -> moves the arm forward and backward
  claw  -> opens and closes the gripper

Main ROS packages:
  ~/robot_arm_ws/src/robot_arm_control
  ~/robot_arm_ws/src/aish_4dof_arm_moveit_config


============================================================
1. SOURCE ROS 2 AND THE WORKSPACE
============================================================

Run these in every new Ubuntu VM terminal:

source /opt/ros/jazzy/setup.bash
source ~/robot_arm_ws/install/setup.bash


============================================================
2. BUILD AFTER EDITING FILES
============================================================

Build both packages:

cd ~/robot_arm_ws
source /opt/ros/jazzy/setup.bash

colcon build \
  --packages-select \
  robot_arm_control \
  aish_4dof_arm_moveit_config \
  --symlink-install

source ~/robot_arm_ws/install/setup.bash


Build only the MoveIt package:

cd ~/robot_arm_ws
source /opt/ros/jazzy/setup.bash

colcon build \
  --packages-select aish_4dof_arm_moveit_config \
  --symlink-install

source ~/robot_arm_ws/install/setup.bash


============================================================
3. START THE RASPBERRY PI SERVO SERVER
============================================================

On the Raspberry Pi:

source ~/arm_bridge_env/bin/activate
python ~/arm_servo_server.py

Expected:

Arm server listening on 0.0.0.0:5005
No servo has been moved by the server.
Waiting for commands...


Test the Pi server from Ubuntu:

printf '{"command":"ping"}\n' | nc 192.168.0.211 5005


============================================================
4. STANDALONE RVIZ + PHYSICAL TOPIC CONTROL
============================================================

This mode uses:
  arm_bridge
  joint_state_bridge
  robot_state_publisher
  RViz

Do not run the MoveIt mock demo at the same time.

On the Raspberry Pi:

source ~/arm_bridge_env/bin/activate
python ~/arm_servo_server.py


On Ubuntu:

source /opt/ros/jazzy/setup.bash
source ~/robot_arm_ws/install/setup.bash

ros2 launch robot_arm_control arm_rviz.launch.py


Send individual servo commands:

ros2 topic pub --once \
  /arm/servo_command \
  std_msgs/msg/String \
  '{data: "base 1520"}'

ros2 topic pub --once \
  /arm/servo_command \
  std_msgs/msg/String \
  '{data: "left 1520"}'

ros2 topic pub --once \
  /arm/servo_command \
  std_msgs/msg/String \
  '{data: "right 1520"}'

ros2 topic pub --once \
  /arm/servo_command \
  std_msgs/msg/String \
  '{data: "claw 1520"}'


Listen for Raspberry Pi replies:

ros2 topic echo /arm/servo_response


Release one servo:

ros2 topic pub --once \
  /arm/servo_command \
  std_msgs/msg/String \
  '{data: "release base"}'


Release all four servos:

for joint in base claw left right; do
  ros2 topic pub --once \
    /arm/servo_command \
    std_msgs/msg/String \
    "{data: \"release $joint\"}"
done


============================================================
5. SMOOTH SERVO MOVEMENT
============================================================

Example: move the base from 1500 to 1550 microseconds
over 2 seconds:

source /opt/ros/jazzy/setup.bash
source ~/robot_arm_ws/install/setup.bash

python3 ~/smooth_servo_move.py base 1500 1550 2


Return to the centre:

python3 ~/smooth_servo_move.py base 1550 1500 2


General format:

python3 ~/smooth_servo_move.py \
  JOINT \
  START_PULSE \
  TARGET_PULSE \
  DURATION_SECONDS


Valid joint names:

base
claw
left
right


============================================================
6. INTERACTIVE TEST OF ALL FOUR SERVOS
============================================================

Keep the Raspberry Pi server and arm_bridge running.

On Ubuntu:

source /opt/ros/jazzy/setup.bash
source ~/robot_arm_ws/install/setup.bash

python3 ~/test_all_servos.py

The script pauses before every joint.
Press:
  Enter -> test the selected servo
  s     -> skip the selected servo
  q     -> stop testing


============================================================
7. MOVEIT MOCK VISUALIZATION MODE
============================================================

This mode uses simulated ros2_control hardware.
The physical robot must not move.

Stop these first if they are running:

pkill -TERM -f arm_bridge 2>/dev/null
pkill -TERM -f joint_state_bridge 2>/dev/null
pkill -TERM -f arm_rviz.launch.py 2>/dev/null


Launch MoveIt:

source /opt/ros/jazzy/setup.bash
source ~/robot_arm_ws/install/setup.bash

LIBGL_ALWAYS_SOFTWARE=1 \
ros2 launch \
  aish_4dof_arm_moveit_config \
  demo.launch.py


In RViz:

Fixed Frame:
  world

MotionPlanning panel:
  Planning Group: arm
  Start State: <current>
  Goal State: home or <random valid>

Use:
  Plan
  Execute
  Plan & Execute


For the claw:

Planning Group:
  gripper

Named goals:
  open
  closed


Important:
  Keep the separate RobotModel display unticked if the
  MotionPlanning plugin is already displaying the robot.
  Otherwise two robot models can appear on top of each other.


============================================================
8. CHECK MOVEIT CONTROLLERS
============================================================

source /opt/ros/jazzy/setup.bash
source ~/robot_arm_ws/install/setup.bash

ros2 control list_controllers

Expected:

arm_controller          active
gripper_controller      active
joint_state_broadcaster active


List trajectory actions:

ros2 action list -t


Expected actions include:

/arm_controller/follow_joint_trajectory
/gripper_controller/follow_joint_trajectory


Check current joint state:

ros2 topic echo /joint_states --once


Ensure there is only one joint-state publisher:

ros2 topic info /joint_states -v


============================================================
9. DIRECT MOVEIT ARM-CONTROLLER TEST
============================================================

Move to a small test pose:

ros2 action send_goal \
  --feedback \
  /arm_controller/follow_joint_trajectory \
  control_msgs/action/FollowJointTrajectory \
  "{
    trajectory: {
      joint_names: [
        base_joint,
        left_joint,
        right_joint
      ],
      points: [
        {
          positions: [0.2, 0.15, -0.2],
          time_from_start: {
            sec: 3,
            nanosec: 0
          }
        }
      ]
    }
  }"


Return to home:

ros2 action send_goal \
  --feedback \
  /arm_controller/follow_joint_trajectory \
  control_msgs/action/FollowJointTrajectory \
  "{
    trajectory: {
      joint_names: [
        base_joint,
        left_joint,
        right_joint
      ],
      points: [
        {
          positions: [0.0, 0.0, 0.0],
          time_from_start: {
            sec: 3,
            nanosec: 0
          }
        }
      ]
    }
  }"


============================================================
10. DIRECT MOVEIT GRIPPER TEST
============================================================

Open:

ros2 action send_goal \
  --feedback \
  /gripper_controller/follow_joint_trajectory \
  control_msgs/action/FollowJointTrajectory \
  "{
    trajectory: {
      joint_names: [claw_joint],
      points: [
        {
          positions: [0.8],
          time_from_start: {
            sec: 2,
            nanosec: 0
          }
        }
      ]
    }
  }"


Close:

ros2 action send_goal \
  --feedback \
  /gripper_controller/follow_joint_trajectory \
  control_msgs/action/FollowJointTrajectory \
  "{
    trajectory: {
      joint_names: [claw_joint],
      points: [
        {
          positions: [0.0],
          time_from_start: {
            sec: 2,
            nanosec: 0
          }
        }
      ]
    }
  }"


The second claw finger is a mimic joint and moves in the
opposite direction automatically.


============================================================
11. USEFUL ROS INSPECTION COMMANDS
============================================================

List nodes:

ros2 node list | sort


List topics:

ros2 topic list | sort


Inspect the MoveIt node:

ros2 node info /move_group


Inspect the physical bridge:

ros2 node info /arm_bridge


Display the ROS graph:

rqt_graph


Check TF topics:

ros2 topic list | grep tf


Validate the URDF:

check_urdf \
  ~/robot_arm_ws/src/aish_4dof_arm_moveit_config/config/aish_4dof_arm.urdf


Validate the SRDF XML:

xmllint --noout \
  ~/robot_arm_ws/src/aish_4dof_arm_moveit_config/config/aish_4dof_arm.srdf


============================================================
12. SAVE THE CURRENT RVIZ VISUALIZATION
============================================================

In RViz:

File
  -> Save Config As

Save it here:

/home/aish/robot_arm_ws/src/
aish_4dof_arm_moveit_config/config/
aish_4dof_arm_moveit.rviz


The RViz file preserves:
  - Displays
  - MotionPlanning panel
  - Fixed frame
  - Camera viewpoint
  - Window layout
  - Display properties

After saving, rebuild the MoveIt package so the file is
included in the project export:

cd ~/robot_arm_ws
source /opt/ros/jazzy/setup.bash

colcon build \
  --packages-select aish_4dof_arm_moveit_config \
  --symlink-install

source ~/robot_arm_ws/install/setup.bash


============================================================
13. FILES THAT REPRESENT THE VISUALIZATIONS
============================================================

Main physical/visual model:

~/robot_arm_ws/src/
aish_4dof_arm_moveit_config/config/
aish_4dof_arm.urdf


Standalone RViz copy:

~/robot_arm_ws/src/
robot_arm_control/urdf/
aish_4dof_arm.urdf


MoveIt semantic model:

~/robot_arm_ws/src/
aish_4dof_arm_moveit_config/config/
aish_4dof_arm.srdf


Saved RViz layout:

~/robot_arm_ws/src/
aish_4dof_arm_moveit_config/config/
aish_4dof_arm_moveit.rviz


MoveIt configuration:

kinematics.yaml
joint_limits.yaml
ompl_planning.yaml
ros2_controllers.yaml
moveit_controllers.yaml


Launch files:

~/robot_arm_ws/src/robot_arm_control/launch/
~/robot_arm_ws/src/aish_4dof_arm_moveit_config/launch/


============================================================
14. EXPORT THE PROJECT FROM UBUNTU TO WINDOWS DESKTOP
============================================================

RECOMMENDED METHOD: VIRTUALBOX SHARED FOLDER

A. On Windows, create:

C:\Users\YOUR_WINDOWS_USERNAME\Desktop\RobotArmTransfer


B. Shut down the Ubuntu VM.

In VirtualBox:

Settings
  -> Shared Folders
  -> Add Shared Folder

Folder Path:
  C:\Users\YOUR_WINDOWS_USERNAME\Desktop\RobotArmTransfer

Folder Name:
  RobotArmTransfer

Tick:
  Auto-mount
  Make Permanent


C. Start Ubuntu.

The folder normally appears as:

/media/sf_RobotArmTransfer


If permission is denied:

sudo usermod -aG vboxsf "$USER"
sudo reboot


D. Run the supplied export script:

chmod +x ~/export_robot_arm_to_windows.sh
~/export_robot_arm_to_windows.sh


The script creates an archive in:

~/Aish_4DOF_Robot_Arm_Project_YYYYMMDD_HHMMSS.tar.gz


If the shared folder is mounted, the script also copies the
archive to:

/media/sf_RobotArmTransfer/


============================================================
15. MANUAL PROJECT EXPORT COMMANDS
============================================================

Create the export folder:

rm -rf ~/robot_arm_export

mkdir -p \
  ~/robot_arm_export/ubuntu_vm \
  ~/robot_arm_export/raspberry_pi \
  ~/robot_arm_export/documentation


Copy ROS source packages:

rsync -a \
  ~/robot_arm_ws/src/ \
  ~/robot_arm_export/ubuntu_vm/robot_arm_ws_src/


Copy helper scripts if present:

for file in \
  ~/smooth_servo_move.py \
  ~/test_all_servos.py \
  ~/replace_lobster_claw.py \
  ~/replace_curved_claws.py \
  ~/replace_inward_curved_claws.py
do
  if [ -f "$file" ]; then
    cp "$file" ~/robot_arm_export/ubuntu_vm/
  fi
done


Copy this README if it is stored in the workspace:

if [ -f ~/robot_arm_ws/README.txt ]; then
  cp ~/robot_arm_ws/README.txt \
     ~/robot_arm_export/documentation/
fi


Copy the Raspberry Pi server to Ubuntu:

scp \
  aish@192.168.0.211:/home/aish/arm_servo_server.py \
  ~/robot_arm_export/raspberry_pi/


Create the Raspberry Pi Python requirements file:

printf '%s\n' \
  'adafruit-circuitpython-servokit' \
  > ~/robot_arm_export/raspberry_pi/requirements.txt


Create the compressed archive:

cd ~

tar -czf \
  Aish_4DOF_Robot_Arm_Project_$(date +%Y%m%d_%H%M%S).tar.gz \
  robot_arm_export


Show the archive:

ls -lh ~/Aish_4DOF_Robot_Arm_Project_*.tar.gz


Copy the newest archive into the shared Windows folder:

LATEST_ARCHIVE="$(
  ls -t ~/Aish_4DOF_Robot_Arm_Project_*.tar.gz |
  head -n 1
)"

cp "$LATEST_ARCHIVE" /media/sf_RobotArmTransfer/


============================================================
16. RESTORE THE PROJECT LATER
============================================================

Extract:

tar -xzf Aish_4DOF_Robot_Arm_Project_YYYYMMDD_HHMMSS.tar.gz


Copy the ROS source back into a workspace:

mkdir -p ~/robot_arm_ws/src

cp -a \
  robot_arm_export/ubuntu_vm/robot_arm_ws_src/. \
  ~/robot_arm_ws/src/


Install dependencies and rebuild:

cd ~/robot_arm_ws
source /opt/ros/jazzy/setup.bash

rosdep install \
  --from-paths src \
  --ignore-src \
  -r \
  -y

colcon build --symlink-install

source ~/robot_arm_ws/install/setup.bash


============================================================
17. SAFETY
============================================================

The MoveIt demo currently uses mock hardware.

Do not connect MoveIt trajectory execution directly to the
physical arm until all of these are calibrated:

  - Real minimum and maximum pulse for every servo
  - Real joint angle corresponding to each pulse
  - Direction of every joint
  - Safe velocity and acceleration
  - Real collision geometry
  - Emergency stop and cancellation handling
  - Startup position synchronization

The URDF dimensions, joint limits, mimic linkage, and collision
shapes are currently visual/functional approximations.
