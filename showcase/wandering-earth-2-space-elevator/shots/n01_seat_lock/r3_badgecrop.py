from PIL import Image
import os
S=r"D:/Craft/projects/shot-replica/shots/n01_seat_lock"
for tag,p in (("ref","ref/0254.jpg"),("ours","out/final/0254.png")):
    im=Image.open(os.path.join(S,p)).convert("RGB")
    box=(int(.62*1280),int(.02*564),int(.70*1280),int(.22*564))
    im.crop(box).resize((512,1024),Image.LANCZOS).save(os.path.join(S,"analysis",f"r3_badge_{tag}.jpg"),quality=92)
# combined
a=Image.open(os.path.join(S,"analysis","r3_badge_ref.jpg")); b=Image.open(os.path.join(S,"analysis","r3_badge_ours.jpg"))
c=Image.new("RGB",(1040,1024),(40,0,0)); c.paste(a,(0,0)); c.paste(b,(528,0)); c.save(os.path.join(S,"analysis","r3_badge_cmp.jpg"),quality=92)
print("ok")
