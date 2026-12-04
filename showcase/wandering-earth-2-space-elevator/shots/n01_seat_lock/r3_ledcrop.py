from PIL import Image
import os
S=r"D:/Craft/projects/shot-replica/shots/n01_seat_lock"
boxes={"L":(int(.25*1280),int(.55*564),int(.36*1280),int(.70*564)),
       "R":(int(.73*1280),int(.52*564),int(.84*1280),int(.68*564))}
for tag in ("L","R"):
    ims=[]
    for name,p in (("ref","ref/0254.jpg"),("ours","out/final/0254.png")):
        im=Image.open(os.path.join(S,p)).convert("RGB").crop(boxes[tag]).resize((352,384),Image.LANCZOS)
        ims.append(im)
    c=Image.new("RGB",(720,384),(40,0,0)); c.paste(ims[0],(0,0)); c.paste(ims[1],(368,0))
    c.save(os.path.join(S,"analysis",f"r3_led_{tag}.jpg"),quality=92)
print("ok")
