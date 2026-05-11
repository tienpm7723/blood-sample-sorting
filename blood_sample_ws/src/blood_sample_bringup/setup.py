import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'blood_sample_bringup'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.py')),
        (os.path.join('share', package_name, 'worlds'),
            glob('worlds/*.sdf')),
        (os.path.join('share', package_name, 'config'),
            glob('config/*.yaml') + glob('config/*.srdf')),
        (os.path.join('share', package_name, 'urdf'),
            glob('urdf/*.xacro')),
        (os.path.join('share', package_name, 'textures'),
            glob('models/textures/*.png')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='sheepie',
    maintainer_email='sheepie@todo.todo',
    description='Bringup package for blood sample sorting simulation',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'tube_detector = blood_sample_bringup.tube_detector_node:main',
            'arm_controller = blood_sample_bringup.arm_controller_node:main',
            'gripper_controller = blood_sample_bringup.gripper_controller_node:main',
        ],
    },
)
