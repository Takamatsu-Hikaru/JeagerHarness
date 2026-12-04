import cv2, numpy as np, sys
frames = [int(x) for x in sys.argv[1].split(',')]
ims=[cv2.imread(f'shots/x07_topdown/ref/{f:04d}.jpg') for f in frames]
for im,f in zip(ims,frames):
    cv2.putText(im,str(f),(20,40),cv2.FONT_HERSHEY_SIMPLEX,1.2,(0,0,255),3)
tiles=[]
for i in range(0,len(ims),2):
    row = ims[i:i+2]
    if len(row)==1: row.append(np.zeros_like(ims[0]))
    tiles.append(np.hstack(row))
out = np.vstack(tiles)
cv2.imwrite('shots/x07_topdown/tools/tile.jpg', out, [cv2.IMWRITE_JPEG_QUALITY,88])
print(out.shape)
