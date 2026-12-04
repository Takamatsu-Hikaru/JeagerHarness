"""Make the sampled motion comparison, reference/before/final detail sheet and hard-cut check."""
from pathlib import Path
import cv2
import numpy as np

SHOT = Path(__file__).resolve().parents[1]
ROOT = SHOT.parents[1]
CMP = SHOT/'cmp'
FPS = 30
FIRST, LAST = 587,659


def tile(p):
    im = cv2.imread(str(p))
    if im is None:
        raise FileNotFoundError(p)
    return cv2.resize(im,(640,282),interpolation=cv2.INTER_AREA)


def caption(im,label):
    label_strip = np.full((23,im.shape[1],3),25,np.uint8)
    cv2.putText(label_strip,label,(7,17),cv2.FONT_HERSHEY_SIMPLEX,.48,(230,230,230),1,cv2.LINE_AA)
    return np.vstack((im,label_strip))


def sample_movie():
    out = CMP/'motion_r2.mp4'
    writer = cv2.VideoWriter(str(out),cv2.VideoWriter_fourcc(*'mp4v'),FPS,(1280,306))
    if not writer.isOpened():
        raise RuntimeError('Could not open motion comparison encoder')
    for f in range(FIRST,LAST+1,6):
        ref = tile(SHOT/'ref'/f'{f:04}.jpg')
        ours = tile(SHOT/'out/preview'/f'{f:04}.png')
        pair = caption(np.hstack((ref,ours)),f'{f:04}     Reference (left)     Reconstruction (right)     Every sixth frame, at shot speed')
        pair = cv2.copyMakeBorder(pair,0,1,0,0,cv2.BORDER_CONSTANT)
        for _ in range(min(6,LAST-f+1)):
            writer.write(pair)
    writer.release()
    video = cv2.VideoCapture(str(out))
    assert int(video.get(cv2.CAP_PROP_FRAME_COUNT)) == LAST-FIRST+1
    video.release()


def before_after():
    old = cv2.imread(str(CMP/'before_r2.jpg'))
    columns=[]
    for f,index in ((587,0),(617,3),(659,7)):
        r,c = divmod(index,4)
        y,x = r*590+282,c*644
        old_tile = old[y:y+282,x:x+640]
        ref = tile(SHOT/'ref'/f'{f:04}.jpg')
        ours = tile(SHOT/'out/final'/f'{f:04}.png')
        columns.append(np.vstack((caption(ref,f'{f:04}  reference'),caption(old_tile,'Before'),caption(ours,'Round 2  final'))))
    cv2.imwrite(str(CMP/'before_after_r2.jpg'),np.hstack(columns),[cv2.IMWRITE_JPEG_QUALITY,94])


def hard_cut():
    next_shot = ROOT/'shots/x06_liftoff'
    cols=[]
    for f,folder in ((659,SHOT),(660,next_shot)):
        ref=tile(folder/'ref'/f'{f:04}.jpg')
        ren=tile(folder/'out/final'/f'{f:04}.png')
        cols.append(np.vstack((caption(ref,f'{f:04}  reference'),caption(ren,folder.name+'  final sample'))))
    cv2.imwrite(str(CMP/'cut_r2.jpg'),np.hstack(cols),[cv2.IMWRITE_JPEG_QUALITY,92])


if __name__ == '__main__':
    sample_movie()
    before_after()
    hard_cut()
