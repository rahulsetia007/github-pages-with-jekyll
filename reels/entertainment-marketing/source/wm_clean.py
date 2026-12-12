# Removes the clip's Instagram icon + handle from the hook frames.
# Icon area holds no person: cleared. Handle text: inpainted (colour and alpha), so hair behind it is filled, green behind it stays clear.
import glob,numpy as np,cv2
from PIL import Image
for f in sorted(glob.glob('hookfr/*.png')):
    a=np.array(Image.open(f))
    a[452:562,912:1024,3]=0
    x0,y0,x1,y1=706,552,1016,618; r=a[y0:y1,x0:x1].copy()
    R,G,B=[r[...,i].astype(int) for i in range(3)]
    m=((np.minimum(np.minimum(R,G),B)>150)&(r[...,3]>0)).astype(np.uint8)
    m=cv2.dilate(m,np.ones((3,3),np.uint8),iterations=2)
    big=np.zeros(a.shape[:2],np.uint8); big[y0:y1,x0:x1]=m
    rgb=cv2.inpaint(np.ascontiguousarray(a[...,:3]),big,5,cv2.INPAINT_TELEA)
    al=cv2.inpaint(np.ascontiguousarray(a[...,3]),big,5,cv2.INPAINT_TELEA)
    al=np.where(al>140,255,np.where(al<60,0,al)).astype(np.uint8)
    a[...,:3]=np.where(big[...,None]>0,rgb,a[...,:3]); a[...,3]=np.where(big>0,al,a[...,3])
    Image.fromarray(a).save(f)
print('ok')
