"""Generate QR code barcode textures for blood sample tubes.

Each QR code encodes: "BLOOD_TYPE:SAMPLE_ID"
e.g. "A+:SAMPLE001"

Produces PNG images that can be applied as textures to tube models
in the Gazebo simulation.
"""
import os
import sys

try:
    import qrcode
except ImportError:
    print("Installing qrcode library...")
    os.system(f"{sys.executable} -m pip install qrcode[pil]")
    import qrcode


# Sample definitions: (filename, barcode_data, blood_type)
SAMPLES = [
    ('tube_1_barcode.png', 'A+:SAMPLE001', 'A+'),
    ('tube_2_barcode.png', 'B-:SAMPLE002', 'B-'),
    ('tube_3_barcode.png', 'O+:SAMPLE003', 'O+'),
    ('tube_4_barcode.png', 'AB+:SAMPLE004', 'AB+'),
]


def generate_barcodes(output_dir: str):
    os.makedirs(output_dir, exist_ok=True)

    for filename, data, blood_type in SAMPLES:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=4,
            border=2,
        )
        qr.add_data(data)
        qr.make(fit=True)

        img = qr.make_image(fill_color='black', back_color='white')

        filepath = os.path.join(output_dir, filename)
        img.save(filepath)
        print(f'Generated: {filepath} -> {data} ({blood_type})')

    print(f'\nGenerated {len(SAMPLES)} barcode textures in {output_dir}')


if __name__ == '__main__':
    script_dir = os.path.dirname(os.path.abspath(__file__))
    texture_dir = os.path.join(script_dir, 'models', 'textures')
    generate_barcodes(texture_dir)
