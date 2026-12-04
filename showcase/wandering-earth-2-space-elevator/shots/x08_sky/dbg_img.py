import bpy, sys
p=r"D:\Craft\projects\shot-replica\shots\x08_sky\tex\spr5.png"
im=bpy.data.images.load(p)
print("size",tuple(im.size),"channels",im.channels,"alpha_mode",im.alpha_mode,"colorspace",im.colorspace_settings.name,"depth",im.depth)
w,h=im.size
px=list(im.pixels)
def at(x,y):
    i=(y*w+x)*4
    return [round(v,3) for v in px[i:i+4]]
print("corners",at(0,0),at(w-1,h-1),"mid",at(w//2,h//2))
import numpy as np
arr=np.array(px).reshape(h,w,4)
print("alpha min/max/mean",arr[:,:,3].min(),arr[:,:,3].max(),arr[:,:,3].mean())
