import subprocess, os, glob

SRC = '/tmp/img/'
OUT = '/workspace/aqeedah/assets/photos/'

def run(args):
    subprocess.run(args, check=True)

def make(src, dst, w, h, crop_gravity='center', quality=82):
    # cover-crop to w x h then resize
    run(['magick', src, '-auto-orient', '-resize', f'{w}x{h}^', '-gravity', crop_gravity,
         '-extent', f'{w}x{h}', '-strip', '-interlace', 'Plane', '-sampling-factor', '4:2:0',
         '-quality', str(quality), OUT + dst])
    print(dst, os.path.getsize(OUT + dst) // 1024, 'KB')

# index hero: existing
make(SRC + '../site/al-aqeedah/assets/photos/hero.jpg', 'hero.jpg', 1800, 1000, 'center', 80)

# article heroes 1600x760
make(SRC + 'pasture2.jpg', 'maran.jpg', 1600, 760, 'center')
make(SRC + 'stars.jpg', 'night-sky.jpg', 1600, 760, 'north')
make(SRC + 'camels.jpg', 'camels.jpg', 1600, 760, 'center')
make(SRC + 'bukhari.jpg', 'bukhari.jpg', 1600, 760, 'north')
make(SRC + 'rider.jpg', 'camel-rider.jpg', 1600, 760, 'center')
make(SRC + '../site/al-aqeedah/assets/photos/quran.jpg', 'quran.jpg', 1600, 760, 'center', 80)
make(SRC + '../site/al-aqeedah/assets/photos/calligraphy.jpg', 'calligraphy.jpg', 1600, 760, 'center', 80)

# ghashiyeh strip 900x620
make(SRC + 'sky.jpg', 'sky.jpg', 900, 620, 'center')
make(SRC + 'mountains.jpg', 'mountains.jpg', 900, 620, 'center')
make(SRC + 'camels.jpg', 'earth.jpg', 900, 620, 'south')

# cards 900x600 for index
for src, dst in [('maran.jpg', 'card-maran.jpg'), ('night-sky.jpg', 'card-night.jpg'),
                 ('camels.jpg', 'card-camels.jpg'), ('bukhari.jpg', 'card-bukhari.jpg'),
                 ('camel-rider.jpg', 'card-rider.jpg')]:
    make(OUT + src, dst, 900, 600, 'center', 78)

# videos
vids = ['4fjIcyzvnqU', 'BBCCwWT1b1Y', '1AGtxXrE94w', '8SaqtikdXu8', 'z6jUXR5Orf0', '7vOUfJVetDM', 'I10WAx4ks8I']
for i, v in enumerate(vids, 1):
    src = f'/tmp/th-{v}.jpg'
    make(src, f'v{i}.jpg', 640, 360, 'center', 78)
print('done')
