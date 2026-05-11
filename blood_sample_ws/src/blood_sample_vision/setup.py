from setuptools import find_packages, setup

package_name = 'blood_sample_vision'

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
    description='Computer vision and barcode decoding for blood sample sorting',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'barcode_decoder = blood_sample_vision.barcode_decoder_node:main',
            'camera_node = blood_sample_vision.camera_node:main',
        ],
    },
)
