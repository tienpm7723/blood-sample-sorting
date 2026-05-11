from setuptools import find_packages, setup

package_name = 'blood_sample_sorting'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='sheepie',
    maintainer_email='sheepie@todo.todo',
    description='Sorting logic and tray management for blood sample sorting',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'sorting_logic = blood_sample_sorting.sorting_logic_node:main',
            'tray_manager = blood_sample_sorting.tray_manager_node:main',
        ],
    },
)
