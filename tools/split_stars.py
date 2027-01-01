"""Split a galaxy photo into a starless base + a sheet of its real stars, for the rocket-ship flight.
usage: split_stars.py photo.jpg outdir cx cy zoom_at_3s zoom_at_end [galaxy_radius_px=620] [x,y,r ...] (spots to leave alone: other galaxies, the core)"""
import sys, json, numpy as np, cv2
from scipy import ndimage as ni
src, out, cx, cy = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
mid, end = float(sys.argv[5]), float(sys.argv[6]); GR = float(sys.argv[7]) if len(sys.argv) > 7 else 620.
im = cv2.imread(src).astype(np.float32); H, W = im.shape[:2]
lum = im.mean(2)
rng = np.random.default_rng(33)
keep = [(cx, cy, 10)] + [tuple(map(float, a.split(','))) for a in sys.argv[8:]]
# --- find stars: compact peaks well above their surroundings
bg, bgw = (cv2.medianBlur(lum.clip(0,255).astype(np.uint8), n).astype(np.float32) for n in (21, 71))
sm = cv2.GaussianBlur(lum, (0,0), 0.9)
dog = sm - cv2.GaussianBlur(lum, (0,0), 3.2)
s3 = cv2.GaussianBlur(lum,(0,0),3); big = (s3 == ni.maximum_filter(s3,9)) & (s3-cv2.GaussianBlur(lum,(0,0),11) > 25) & (lum > 185)
pk = ((sm == ni.maximum_filter(sm, 5)) | big) & ((dog > 7) | big) & (sm - bg > 14)
ys, xs = np.nonzero(pk); order = np.argsort(-sm[ys,xs]); stars=[]
taken = np.zeros((H,W),bool); yy,xx = np.mgrid[-42:43,-42:43]; rr = np.hypot(xx,yy)
for i in order:
    y,x = ys[i],xs[i]
    if taken[y,x] or (GR<620 and any(np.hypot(x-a,y-b)<r for a,b,r in keep)): continue
    y0,x0 = max(0,y-42),max(0,x-42); y1,x1=min(H,y+43),min(W,x+43)
    R = rr[y0-y+42:y1-y+42, x0-x+42:x1-x+42]; P = lum[y0:y1,x0:x1]
    lb = bgw[y,x] if big[y,x] else bg[y,x]; a = sm[y,x]-lb; r=2
    prof=[]
    for r in range(1,38):
        m=np.median(P[(R>=r-.5)&(R<r+.5)])-lb; prof.append(m)
        if m < (1.2 if big[y,x] else max(2.5,0.03*a)) or (big[y,x] and len(prof)>5 and prof[-2]-m < .25): break
    # clumpy knots are not round points of light: they are wide for their brightness, keep them in the galaxy
    half = next((k+1 for k,v in enumerate(prof) if v < a*.5), 99)
    if big[y,x] and half>14-0*a or (big[y,x] and a<=140 and half>2+a/45): print('big',x,y,a,half)
    if half > (14 if a > 130 else 2 + a/45): continue
    stars.append((x,y,min(int(r*1.3)+1,40),a)); taken[y0:y1,x0:x1] |= R < max(2.5,r*.6)
print(len(stars),'stars')
# --- starless base: fill star spots from the surrounding glow, with the photo's own grain
mask = np.zeros((H,W),np.uint8)
for x,y,r,a in stars: cv2.circle(mask,(int(x),int(y)),int(r),255,-1)
k = mask==0
def fill(a, s):
    w = cv2.GaussianBlur(k.astype(np.float32),(0,0),s); return cv2.GaussianBlur(a*k[...,None],(0,0),s), w
acc=None
for s in (40,16,7,3.5):            # coarse to fine, fine wins wherever it has real pixels near
    n,w = fill(im,s); v = n/np.maximum(w,1e-4)[...,None]; c=np.clip(w/0.25,0,1)[...,None]
    acc = v if acc is None else acc*(1-c)+v*c
hp = im - cv2.GaussianBlur(im,(0,0),2.0); far = ni.distance_transform_edt(k) > 5
sig = np.sqrt(cv2.GaussianBlur((np.clip(hp,-12,12)**2).mean(2)*far,(0,0),30)/np.maximum(cv2.GaussianBlur(far.astype(np.float32),(0,0),30),1e-3))
g = cv2.GaussianBlur(rng.normal(size=(H,W,3)).astype(np.float32),(0,0),.8); g/=g.std()
soft = cv2.GaussianBlur((mask>0).astype(np.float32),(0,0),1.0)[...,None]; soft=np.where(mask[...,None]>0,np.maximum(soft,.0),0)*1.0
base = im*(1-(mask[...,None]>0)) + (acc+g*sig[...,None]*.7)*(mask[...,None]>0)
cv2.imwrite(f'{out}/base.jpg', base.clip(0,255), [cv2.IMWRITE_JPEG_QUALITY,92])
# --- zones from the smoothed galaxy glow
glow = cv2.GaussianBlur(acc.mean(2),(0,0),22*GR/620+2); sky=np.percentile(glow,15); rel=(glow-sky)/(glow[int(cy)-9:int(cy)+9,int(cx)-9:int(cx)+9].mean()-sky)
far2 = np.hypot(*np.meshgrid(np.arange(W)-cx,np.arange(H)-cy))>GR; rel[far2]=0
# --- star sheet: each star is exactly photo minus base, overlapping neighbours shared by nearest centre
res = (im-base).clip(0,255); SW=1024; X=Y=rowh=0; recs=[]; cells=[]
cnt=np.zeros((H,W),np.int16)
for x,y,r,a in stars:
    y0,y1,x0,x1=max(0,y-r),min(H,y+r+1),max(0,x-r),min(W,x+r+1)
    cnt[y0:y1,x0:x1]+=np.hypot(*np.meshgrid(np.arange(x0,x1)-x,np.arange(y0,y1)-y))<=r+.5
idx=sorted(range(len(stars)),key=lambda i:-stars[i][2])
for i in idx:
    x,y,r,a=stars[i]; n=2*r+1
    if X+n+1>SW: X=0; Y+=rowh+1; rowh=0
    rowh=max(rowh,n); c=np.zeros((n,n,3),np.float32)
    y0,y1,x0,x1=max(0,y-r),min(H,y+r+1),max(0,x-r),min(W,x+r+1)
    q=res[y0:y1,x0:x1]; D=np.hypot(*np.meshgrid(np.arange(x0,x1)-x,np.arange(y0,y1)-y)); ql=q.mean(2); k2=np.arange(r+2)
    pr=np.array([np.median(ql[(D>=j-.5)&(D<j+.5)]) if ((D>=j-.5)&(D<j+.5)).any() else 0 for j in k2]); pr=np.minimum.accumulate(pr)
    lim=np.interp(D,k2,pr)*1.12+1; shared=cnt[y0:y1,x0:x1]>1     # where stars overlap, take only this star's own round share
    take=q*np.where(shared,np.minimum(1,lim/np.maximum(ql,1e-3)),1)[...,None]*(D<=r+.5)[...,None]
    res[y0:y1,x0:x1]-=take; c[y0-y+r:y1-y+r,x0-x+r:x1-x+r]=take
    cells.append((X,Y,c)); col=c.reshape(-1,3).sum(0)[::-1]; col=col/max(col.max(),1)
    zone=2 if rel[y,x]>.5 else 1 if rel[y,x]>.10 else 0
    stay = 1 if zone==2 else int(rng.random()<(.5 if zone==1 else .1))
    recs.append([int(x),int(y),int(r),X,Y,round(float(a)),zone,stay]+[round(float(v)*255) for v in col]); X+=n+1
sheet=np.zeros((Y+rowh+1,SW,3),np.float32)
for X,Y,c in cells: sheet[Y:Y+c.shape[0],X:X+c.shape[1]]=c
cv2.imwrite(f'{out}/stars.jpg',sheet.round().astype(np.uint8),[cv2.IMWRITE_JPEG_QUALITY,92,cv2.IMWRITE_JPEG_SAMPLING_FACTOR,cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
edge=np.concatenate([base[:90].reshape(-1,3),base[-90:].reshape(-1,3)]); sky=[round(float(v)) for v in np.median(edge,0)[::-1]]
json.dump(dict(mid=mid,end=end,sky=sky,w=W,h=H,cx=cx,cy=cy,sw=SW,sh=sheet.shape[0],stars=recs),open(f'{out}/stars.json','w'),separators=(',',':'))
R=np.array(recs)
for z,n in enumerate(('around','arms','body')): print(n,(R[:,6]==z).sum(),'stay',R[R[:,6]==z,7].sum())
