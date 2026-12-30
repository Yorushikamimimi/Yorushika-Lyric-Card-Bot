"""Reference-based, non-secret spread watermark and visual comparison."""
import hashlib
import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares

GRID = 80
STRENGTH = 2
THRESHOLD = .28


def pattern(code):
    # Independent spatial template per known publication ID. Not authentication.
    if not 0 < code < 2**32:
        raise ValueError("invalid code")
    bits = hashlib.shake_256(f"yoru-v2/{code}".encode()).digest(GRID**2 // 8)
    return np.unpackbits(np.frombuffer(bits, np.uint8)).reshape(GRID, GRID)*2.0-1


def mark(im, code):
    if im.mode != 'RGB' or min(im.size) < 320:
        raise ValueError('仅适用短边至少 320 的 RGB 静图')
    field = Image.fromarray((pattern(code)>0).astype('uint8')).resize(im.size, Image.Resampling.NEAREST)
    a = np.asarray(im, dtype=np.int16)
    a += (np.asarray(field, dtype=np.int16)*2-1)[:, :, None]*STRENGTH
    return Image.fromarray(a.clip(0, 255).astype('uint8'))


def gray(im, n, box=None):
    return np.asarray(im.convert('L').resize((n,n), Image.Resampling.BOX, box=box), float)


def normalize(a):
    a = a-a.mean(axis=(-1,-2),keepdims=True)
    return a/np.maximum(1e-6, a.std(axis=(-1,-2),keepdims=True))


def align(original, query):
    """Estimate query bounds on original, as fractional edge coordinates."""
    box = np.array([0.,0.,1.,1.])
    for n in (48,128,320):
        a,b = gray(original,n),gray(query,n)
        # Fit intensity separately so exposure doesn't mimic a geometric shift.
        y,x = (np.mgrid[:n:complex(0,min(n,96)),:n:complex(0,min(n,96))]+.5)*(n-1)/n
        target = normalize(map_coordinates(b,[y,x],order=1,mode='nearest'))

        def residual(rect):
            l,t,r,d = rect
            src = map_coordinates(a,[t*n+(y+.5)*(d-t)-.5,l*n+(x+.5)*(r-l)-.5],
                                  order=1,mode='nearest')
            return (normalize(src)-target).ravel()

        if n==48:
            starts = [[i,j,1-i,1-j] for i in (0,.02,.05,.1) for j in (0,.02,.05,.1)]
            box = min(starts,key=lambda z: np.mean(residual(z)**2))
        box = least_squares(residual,box,bounds=([-.02,-.02,.65,.65],[.35,.35,1.02,1.02]),
                            max_nfev=15,ftol=1e-5).x
    return box


def compare(original, query, codes=()):
    box = align(original,query)
    n = GRID*5
    a,b = gray(original,n),gray(query,n)
    y,x = np.mgrid[:n,:n]
    l,t,r,d = box
    u,v = l*n+(x+.5)*(r-l),t*n+(y+.5)*(d-t)
    src = map_coordinates(a,[v-.5,u-.5],order=1,mode='nearest')
    similarity = float((normalize(src)*normalize(b)).mean())
    mask = (u>0)&(v>0)&(u<n)&(v<n)&(src>4)&(src<251)
    # Robust exposure fit, ignoring edges and overlaid graphics with large errors.
    delta = b-src
    for _ in range(3):
        if mask.sum()<1000:
            break
        slope,offset = np.linalg.lstsq(np.stack([src[mask],np.ones(mask.sum())],1),b[mask],rcond=None)[0]
        delta = b-(slope*src+offset)
        mask &= np.abs(delta)<max(5,2*np.median(np.abs(delta[mask])))
    mask &= (u%5>1)&(u%5<4)&(v%5>1)&(v%5<4)
    scores = {}
    if mask.sum()>=2000:
        sy,sx = (v[mask]//5).astype(int),(u[mask]//5).astype(int)
        diff = delta[mask].clip(-4,4)
        for code in codes:
            scores[str(code)] = round(float((diff*pattern(code)[sy,sx]).mean()),4)
    return dict(similarity=round(similarity,4),
                original_box=np.rint(box*np.array(original.size*2)).astype(int).tolist(),
                scores=scores, matches=[k for k,s in scores.items() if s>=THRESHOLD and similarity>.8])


def thumbnail(im):
    return gray(ImageOps.exif_transpose(im),64).astype('uint8')
