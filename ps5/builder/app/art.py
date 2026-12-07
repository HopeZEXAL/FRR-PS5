"""The title's pictures: the player's own image, cropped, for the icon and the
background the PS5 shows for the title.

The PS5 shows a title's background from sce_sys/pic0.dds and pic1.dds:
3840 x 2160, BC7 compressed, in a DX10 DDS file (as the Crash Bandicoot:
The Wrath of Cortex port's title has them). A PNG there is not shown.

The builder ships only its own default pictures. A player who wants another
picks an image on their PC; the crop window shows it with a frame of the
picture's shape (square for the icon, 16:9 for the background) that they
move and resize, and the build cuts that part out and scales it.
"""
from pathlib import Path

ICON = {'name': 'icon', 'file': 'icon0.png', 'size': (512, 512), 'title': 'Title icon'}
BACKGROUND = {'name': 'background', 'file': 'pic0.dds', 'also': ('pic1.dds',), 'size': (3840, 2160),
              'title': 'Title background', 'preview': 'background.png'}
KINDS = (ICON, BACKGROUND)
IMAGE_TYPES = [('Images', '*.png *.jpg *.jpeg *.webp *.bmp *.gif'), ('All files', '*.*')]


def fit_box(width, height, aspect):
    """The largest box of the aspect (width / height) in the image, centred."""
    if width / height > aspect:
        h = height
        w = round(h * aspect)
    else:
        w = width
        h = round(w / aspect)
    return [(width - w) // 2, (height - h) // 2, w, h]


def render(source, box, size, out, encoder=None):
    """Cuts box (x, y, w, h in the image's pixels) out of source and saves it
    at size: a PNG, or for a .dds a BC7 DDS made with encoder (bc7enc).
    Used by the build."""
    from PIL import Image, ImageOps

    out = Path(out)
    with Image.open(source) as image:
        image = ImageOps.exif_transpose(image).convert('RGB')
        x, y, w, h = box
        picture = image.crop((x, y, x + w, y + h)).resize(size, Image.LANCZOS)
    if out.suffix.lower() != '.dds':
        picture.save(out, 'PNG', optimize=True)
        return
    png = out.with_suffix('.work.png')
    picture.save(png, 'PNG')
    try:
        bc7_dds(png, out, encoder)
    finally:
        png.unlink(missing_ok=True)


def bc7_dds(png, out, encoder):
    """png as a BC7 DDS, with the header the PS5's own backgrounds have."""
    import subprocess
    import os

    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    result = subprocess.run([str(encoder), '-g', str(png), str(out)], capture_output=True, text=True, **flags)
    if result.returncode != 0 or not Path(out).is_file():
        raise RuntimeError(f'bc7enc failed: {result.stdout[-400:]}{result.stderr[-400:]}')
    with open(out, 'r+b') as dds:
        header = bytearray(dds.read(148))
        if header[:4] != b'DDS ' or header[84:88] != b'DX10':
            raise RuntimeError('bc7enc wrote an unexpected file')
        flags_word = int.from_bytes(header[8:12], 'little') | 0x20000  # DDSD_MIPMAPCOUNT
        header[8:12] = flags_word.to_bytes(4, 'little')
        header[24:28] = (1).to_bytes(4, 'little')    # depth
        header[28:32] = (1).to_bytes(4, 'little')    # one mip level
        header[144:148] = (1).to_bytes(4, 'little')  # alpha mode: straight
        dds.seek(0)
        dds.write(header)


def crop_window(parent, source, kind, box=None, colours=None):
    """The crop window: returns the chosen box, or None if cancelled."""
    import tkinter as tk
    from PIL import Image, ImageOps, ImageTk

    navy, text, soft, accent, card = colours or ('#0b1630', '#ffffff', '#9fb0d0', '#f2a900', '#13234a')
    with Image.open(source) as opened:
        image = ImageOps.exif_transpose(opened).convert('RGB')
    width, height = image.size
    out_w, out_h = kind['size']
    aspect = out_w / out_h
    if not box or box[2] <= 0 or box[3] <= 0 or box[0] + box[2] > width or box[1] + box[3] > height:
        box = fit_box(width, height, aspect)
    box = list(box)

    window = tk.Toplevel(parent)
    window.title(f'{kind["title"]}: choose the part to use')
    window.configure(bg=navy)
    window.transient(parent)
    window.grab_set()
    view_w, view_h = 900, 560
    scale = min(view_w / width, view_h / height, 1.0)
    shown = image.resize((max(1, round(width * scale)), max(1, round(height * scale))), Image.LANCZOS)
    photo = ImageTk.PhotoImage(shown)
    canvas = tk.Canvas(window, width=shown.width, height=shown.height, bg=navy, highlightthickness=0,
                       cursor='fleur')
    canvas.pack(padx=16, pady=(16, 8))
    canvas.create_image(0, 0, anchor='nw', image=photo)
    canvas.photo = photo
    # Dims everything outside the frame.
    shades = [canvas.create_rectangle(0, 0, 0, 0, fill='black', stipple='gray50', width=0) for _ in range(4)]
    frame = canvas.create_rectangle(0, 0, 0, 0, outline=accent, width=3)
    handle = canvas.create_rectangle(0, 0, 0, 0, fill=accent, outline=navy)
    minimum = max(16, round(min(width, height) * 0.05))

    preview_scale = 160 / max(out_w, out_h)
    preview_size = (round(out_w * preview_scale), round(out_h * preview_scale))
    side = tk.Frame(window, bg=navy)
    side.pack(fill='x', padx=16)
    preview = tk.Label(side, bg=card)
    preview.pack(side='left')
    info = tk.Label(side, bg=navy, fg=soft, justify='left', font=('Segoe UI', 10),
                    text=('Drag the frame to move it. Drag its corner, or use the mouse wheel, to resize it.\n'
                          f'The part inside the frame becomes the {kind["title"].lower()} '
                          f'({out_w} x {out_h}).'))
    info.pack(side='left', padx=12, anchor='n')

    def clamp():
        box[2] = max(minimum, min(box[2], width))
        box[3] = round(box[2] / aspect)
        if box[3] > height:
            box[3] = height
            box[2] = round(height * aspect)
        box[0] = max(0, min(box[0], width - box[2]))
        box[1] = max(0, min(box[1], height - box[3]))

    def redraw():
        clamp()
        x0, y0 = box[0] * scale, box[1] * scale
        x1, y1 = (box[0] + box[2]) * scale, (box[1] + box[3]) * scale
        sw, sh = shown.width, shown.height
        for item, rect in zip(shades, ((0, 0, sw, y0), (0, y1, sw, sh), (0, y0, x0, y1), (x1, y0, sw, y1))):
            canvas.coords(item, *rect)
        canvas.coords(frame, x0, y0, x1, y1)
        canvas.coords(handle, x1 - 12, y1 - 12, x1, y1)
        thumb = image.crop((box[0], box[1], box[0] + box[2], box[1] + box[3])).resize(preview_size, Image.BILINEAR)
        preview.photo = ImageTk.PhotoImage(thumb)
        preview.configure(image=preview.photo)

    drag = {}

    def press(event):
        x1, y1 = (box[0] + box[2]) * scale, (box[1] + box[3]) * scale
        drag.update(x=event.x, y=event.y, box=list(box),
                    mode='resize' if abs(event.x - x1) < 18 and abs(event.y - y1) < 18 else 'move')

    def motion(event):
        if not drag:
            return
        dx, dy = (event.x - drag['x']) / scale, (event.y - drag['y']) / scale
        start = drag['box']
        if drag['mode'] == 'move':
            box[0], box[1] = round(start[0] + dx), round(start[1] + dy)
        else:
            box[0], box[1] = start[0], start[1]
            box[2] = round(start[2] + max(dx, dy * aspect))
            box[2] = min(box[2], width - box[0], round((height - box[1]) * aspect))
        redraw()

    def release(_):
        drag.clear()

    def wheel(event):
        step = 1.1 if (getattr(event, 'delta', 0) > 0 or getattr(event, 'num', 0) == 4) else 1 / 1.1
        cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
        box[2] = round(box[2] / step)
        box[3] = round(box[2] / aspect)
        box[0], box[1] = round(cx - box[2] / 2), round(cy - box[3] / 2)
        redraw()

    canvas.bind('<ButtonPress-1>', press)
    canvas.bind('<B1-Motion>', motion)
    canvas.bind('<ButtonRelease-1>', release)
    canvas.bind('<MouseWheel>', wheel)
    canvas.bind('<Button-4>', wheel)
    canvas.bind('<Button-5>', wheel)

    result = {}
    buttons = tk.Frame(window, bg=navy)
    buttons.pack(fill='x', padx=16, pady=16)

    def use():
        result['box'] = list(box)
        window.destroy()

    def whole():
        box[:] = fit_box(width, height, aspect)
        redraw()

    tk.Button(buttons, text='Use this', command=use, bg=accent, fg=navy, relief='flat',
              font=('Segoe UI', 11, 'bold'), padx=18, pady=4).pack(side='right')
    tk.Button(buttons, text='Cancel', command=window.destroy, bg=card, fg=text, relief='flat',
              padx=14, pady=4).pack(side='right', padx=8)
    tk.Button(buttons, text='Largest', command=whole, bg=card, fg=text, relief='flat',
              padx=14, pady=4).pack(side='left')
    window.bind('<Return>', lambda _: use())
    window.bind('<Escape>', lambda _: window.destroy())
    redraw()
    window.wait_window()
    return result.get('box')


def thumbnail(source, box, kind, height=54):
    """A small picture of the chosen crop for the main window, or None."""
    from PIL import Image, ImageOps, ImageTk

    try:
        with Image.open(source) as opened:
            image = ImageOps.exif_transpose(opened).convert('RGB')
        if box:
            image = image.crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
        w, h = kind['size']
        return ImageTk.PhotoImage(image.resize((round(height * w / h), height), Image.BILINEAR))
    except Exception:
        return None


def default_picture(here, kind):
    """A picture of the builder's own (the background's DDS can't be shown in
    the window, so it has a PNG copy beside the title)."""
    if 'preview' in kind:
        return Path(here) / 'title' / kind['preview']
    return Path(here) / 'title' / 'PPSA48220' / 'sce_sys' / kind['file']
