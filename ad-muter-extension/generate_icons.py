"""
Generate PNG icons for the Ad Audio Muter extension.
Requires: pip install Pillow
"""

import struct
import zlib
import os

def create_png(size, bg_color, fg_color):
    """Create a simple PNG with a speaker/mute icon."""
    # Build a minimal PNG programmatically (no Pillow needed)
    img = []

    br, bg, bb = bg_color  # background RGB
    fr, fg2, fb = fg_color  # foreground RGB

    for y in range(size):
        row = []
        for x in range(size):
            # Normalized coordinates -1..1
            nx = (x / size) * 2 - 1
            ny = (y / size) * 2 - 1

            # Draw gradient rounded square background
            dist = max(abs(nx), abs(ny))
            corner_r = 0.35  # corner radius factor

            def rounded_rect(nx, ny, r):
                qx = abs(nx) - (1 - r)
                qy = abs(ny) - (1 - r)
                d = ((max(qx, 0)**2 + max(qy, 0)**2)**0.5) - r
                return d

            inside_bg = rounded_rect(nx, ny, corner_r) < 0

            if inside_bg:
                # Speaker body: small rectangle left-center
                sp_x = nx + 0.15
                sp_y = ny
                in_body = (-0.45 < sp_x < -0.05) and (-0.25 < sp_y < 0.25)

                # Speaker cone: triangle to the right
                in_cone = (sp_x > -0.05) and (sp_x < 0.25) and (abs(sp_y) < (sp_x + 0.05) * 1.6 + 0.25)

                # Mute X lines
                in_x1 = abs((sp_x - 0.55) - (sp_y * 1.0)) < 0.07 and 0.3 < sp_x < 0.75
                in_x2 = abs((sp_x - 0.55) + (sp_y * 1.0)) < 0.07 and 0.3 < sp_x < 0.75

                if in_body or in_cone or in_x1 or in_x2:
                    row.extend([fr, fg2, fb, 255])
                else:
                    # Gradient background (dark purple to pink)
                    t = (ny + 1) / 2
                    r2 = int(br * (1 - t) + 180 * t)
                    g2 = int(bg * (1 - t) + 30 * t)
                    b2 = int(bb * (1 - t) + 100 * t)
                    row.extend([r2, g2, b2, 255])
            else:
                row.extend([0, 0, 0, 0])  # transparent

        img.append(bytes([0] + row))  # filter byte

    def png_chunk(name, data):
        c = zlib.crc32(name + data) & 0xffffffff
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', c)

    raw = zlib.compress(b''.join(img))
    ihdr_data = struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0)

    png = (
        b'\x89PNG\r\n\x1a\n' +
        png_chunk(b'IHDR', ihdr_data) +
        png_chunk(b'IDAT', raw) +
        png_chunk(b'IEND', b'')
    )
    return png


os.makedirs('icons', exist_ok=True)

for size in [16, 48, 128]:
    data = create_png(size, (40, 10, 80), (255, 255, 255))
    path = f'icons/icon{size}.png'
    with open(path, 'wb') as f:
        f.write(data)
    print(f'Created {path} ({size}x{size})')

print('Icons generated.')
