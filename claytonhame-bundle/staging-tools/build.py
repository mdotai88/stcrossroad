"""Build the unlisted staging comparison page at public/staging/.

Usage (from this folder):  python build.py ["<photos folder>"]

The photos folder holds the originals as '117301_76 St Cross Road (N).jpg' and the
staged versions in a 'Staged' subfolder as 'N.jpg' (or the file named in ORDER).
Needs: pip install opencv-python-headless numpy
"""
import cv2, numpy as np, os, sys, json, shutil, zipfile, pathlib
HERE = pathlib.Path(__file__).resolve().parent
SRC = sys.argv[1] if len(sys.argv) > 1 else r'G:/My Drive/Transfer Folder [SHARED]/Photos'
OUT = str(HERE.parent / 'public' / 'staging')
# Page order. Each entry: (original photo number, label[, staged file name][, 'dusk']).
# 'dusk' switches on contrast-normalised matching for a day-vs-dusk pair.
ORDER = [
    (1, 'Front Elevation'), (2, 'Front Elevation'), (14, 'Hallway'), (4, 'Living Room'), (5, 'Living Room'),
    (9, 'Kitchen'), (10, 'Kitchen & Dining'), (11, 'Kitchen & Dining'), (12, 'Kitchen'), (8, 'Dining Area'),
    (13, 'Utility Room'), (19, 'Cloakroom WC'), (15, 'Staircase'),
    (7, 'Master Bedroom'), (20, 'Master Bedroom Dressing Area & En Suite'), (22, 'Master En Suite'),
    (23, 'Master En Suite'), (3, 'Balcony View'), (18, 'Bedroom 2'), (24, 'Bedroom 2 En Suite'),
    (17, 'Bedroom 3'), (16, 'Bedroom 4'), (21, 'Family Bathroom'),
    (25, 'Rear Elevation', '25a.png'), (26, 'Rear Elevation', '26a.png', 'dusk'), (27, 'Garden')]
for d in ('view', 'full'):   # start clean so renamed or removed photos leave nothing behind
    shutil.rmtree(os.path.join(OUT, d), ignore_errors=True); os.makedirs(os.path.join(OUT, d))
sift = cv2.SIFT_create(8000)
Q = [cv2.IMWRITE_JPEG_QUALITY, 86, cv2.IMWRITE_JPEG_PROGRESSIVE, 1]
items = []
zpath = os.path.join(OUT, '76-St-Cross-Road-Staged-Photos.zip')
z = zipfile.ZipFile(zpath, 'w', zipfile.ZIP_STORED)
for n, (i, label, *alt) in enumerate(ORDER, 1):
    o = cv2.imread(os.path.join(SRC, f'117301_76 St Cross Road ({i}).jpg'))
    H, W = o.shape[:2]
    cv2.imwrite(os.path.join(OUT, 'view', f'{n:02d}-before.jpg'), o, Q)
    it = dict(n=n, src=i, label=label, status='none')
    sp = os.path.join(SRC, 'Staged', alt[0] if alt else f'{i}.jpg')
    dusk = 'dusk' in alt
    if os.path.exists(sp):
        slug = label.replace(' & ', ' and ').replace(' ', '-')
        fname = f'76-St-Cross-Road-Staged-{n:02d}-{slug}' + os.path.splitext(sp)[1].lower()
        shutil.copyfile(sp, os.path.join(OUT, 'full', fname))
        z.write(sp, fname)
        s = cv2.imread(sp)
        it.update(file=fname, size=os.path.getsize(sp), px=f'{s.shape[1]}×{s.shape[0]}')
        if s.shape == o.shape and np.array_equal(s, o):
            it['status'] = 'same'
        else:
            go = cv2.cvtColor(o, cv2.COLOR_BGR2GRAY)
            pre = W / s.shape[1]
            gs = cv2.cvtColor(cv2.resize(s, (W, int(round(s.shape[0] * pre))), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
            fm = None; ratio = 0.7
            if dusk:   # day vs dusk: normalise contrast, ignore the foreground foliage, looser ratio test
                cl = cv2.createCLAHE(3.0, (8, 8)); go, gs = cl.apply(go), cl.apply(gs)
                fm = np.full(go.shape, 255, np.uint8); fm[:420, 800:] = 0; ratio = 0.8
            ko, do = sift.detectAndCompute(go, fm); ks, ds = sift.detectAndCompute(gs, None if fm is None else fm[:gs.shape[0]])
            good = [a for a, b in cv2.BFMatcher().knnMatch(ds, do, k=2) if a.distance < ratio * b.distance]
            ps = np.float32([ks[g.queryIdx].pt for g in good]) / pre
            po = np.float32([ko[g.trainIdx].pt for g in good])
            A, _ = cv2.estimateAffinePartial2D(ps, po, method=cv2.RANSAC, ransacReprojThreshold=2.0, maxIters=50000)
            warped = cv2.warpAffine(s, A, (W, H), flags=cv2.INTER_AREA)
            mask = cv2.warpAffine(np.full(s.shape[:2], 255, np.uint8), A, (W, H), flags=cv2.INTER_LINEAR)
            m = (mask.astype(np.float32) / 255)[..., None]
            out = warped * m + (o.astype(np.float32) * 0.35) * (1 - m)   # outside staged frame: dimmed original
            cv2.imwrite(os.path.join(OUT, 'view', f'{n:02d}-after.jpg'), out.clip(0, 255).astype(np.uint8), Q)
            it['status'] = 'staged'
            it['cropped'] = bool((mask < 128).mean() > 0.05)
    items.append(it)
z.close()
# Render the page from the template.
page = [{k: v for k, v in it.items() if k not in ('px', 'src')} for it in items]
html = (HERE / 'template.html').read_text(encoding='utf-8')
html = html.replace('__ITEMS__', json.dumps(page, separators=(',', ':')))
html = html.replace('__ZIPBYTES__', str(os.path.getsize(zpath))).replace('__ZIP__', os.path.basename(zpath))
with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8', newline=chr(10)) as f: f.write(html)
for it in items: print(f"{it['n']:02d}  {it['status']:6}  {it['label']}  (original {it['src']})")
print('zip', os.path.getsize(zpath), 'bytes')
