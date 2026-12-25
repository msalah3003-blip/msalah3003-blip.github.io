from PIL import Image
import numpy as np, subprocess, os

vids = ['4fjIcyzvnqU', 'BBCCwWT1b1Y', '1AGtxXrE94w', '8SaqtikdXu8', 'z6jUXR5Orf0', '7vOUfJVetDM', 'I10WAx4ks8I']
OUT = '/workspace/aqeedah/assets/photos/'
for i, v in enumerate(vids, 1):
    im = Image.open(f'/tmp/th-{v}.jpg').convert('RGB')
    a = np.asarray(im).astype(int)
    lum = a.sum(axis=2)
    mask = lum > 40
    cols = np.where(mask.any(axis=0))[0]
    rows = np.where(mask.any(axis=1))[0]
    if len(cols) == 0:
        box = (0, 0, im.width, im.height)
    else:
        box = (cols.min(), rows.min(), cols.max() + 1, rows.max() + 1)
    crop = im.crop(box)
    # pad to 9:16 without distorting
    tw, th = crop.width, int(round(crop.width * 16 / 9))
    if th > crop.height:
        canvas = Image.new('RGB', (tw, th), (9, 14, 24))
        canvas.paste(crop, (0, (th - crop.height) // 2))
        crop = canvas
    else:
        top = (crop.height - th) // 2
        crop = crop.crop((0, top, tw, top + th))
    crop = crop.resize((450, 800), Image.LANCZOS)
    p = OUT + f'v{i}.jpg'
    crop.save(p, quality=80, optimize=True, progressive=True)
    print(i, v, box, crop.size, os.path.getsize(p) // 1024, 'KB')
