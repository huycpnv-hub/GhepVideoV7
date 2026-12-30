import subprocess, re, core
ZO=("custom:expr='st(0,max(P,0.01));st(1,(X-W/2)/ld(0)+W/2);st(2,(Y-H/2)/ld(0)+H/2);"
    "if(between(ld(1),0,W-1)*between(ld(2),0,H-1),if(eq(PLANE,0),a0(ld(1),ld(2)),if(eq(PLANE,1),a1(ld(1),ld(2)),a2(ld(1),ld(2)))),B)'")
# thu tu: lam tot nhat dung truoc.  (ten, xfade, loc them trong luc chuyen)
TRANS=[("Không","",""),("Cross Dissolve","fade",""),("Mờ đen","fadeblack",""),("Dip to White","fadewhite",""),("Smooth Slide / Push","smoothleft",""),
 ("Blur Dissolve","fade","gblur=sigma=8"),("Cross Zoom","zoomin",""),("Zoom Out",ZO,""),("Whip Pan","slideleft","avgblur=sizeX=30:sizeY=1"),
 ("Zoom Blur","zoomin","gblur=sigma=12"),("Light Leak","fade","colorbalance=rm=.5:gm=.2:bm=-.3,eq=brightness=0.18")]
D=0.3
def merge(parts,out,k):
    _,name,extra=TRANS[k]; a=["ffmpeg","-y","-v","error"]; fc=[]; v="0:v"; au="0:a"; off=0
    for p in parts: a+=["-i",p]
    for i in range(1,len(parts)):
        off+=core.info(parts[i-1])["dur"]-D
        fc.append(f"[{v}][{i}:v]xfade=transition={name}:duration={D}:offset={off:.3f}[x{i}]"); v=f"x{i}"
        if extra:
            e=extra.replace(",",f":enable='between(t,{off:.3f},{off+D:.3f})',")+f":enable='between(t,{off:.3f},{off+D:.3f})'"
            fc.append(f"[{v}]{e}[y{i}]"); v=f"y{i}"
        fc.append(f"[{au}][{i}:a]acrossfade=d={D}[a{i}]"); au=f"a{i}"
    core.run(a+["-filter_complex",";".join(fc),"-map",f"[{v}]","-map",f"[{au}]",*core.encoder(),"-pix_fmt","yuv420p","-c:a","aac",out])

def candidates(f,lo,hi):
    """Uu tien: chuyen canh, roi het cau noi, roi khung giong khung cuoi."""
    r=subprocess.run(["ffmpeg","-t",str(hi),"-i",f,"-vf","select='gt(scene,0.25)',showinfo","-an","-f","null","-"],capture_output=True,text=True,errors="ignore",creationflags=core.NOWIN)
    found=[float(x) for x in re.findall(r"pts_time:([\d.]+)",r.stderr)]
    try: found+=core.speech_ends(f)
    except Exception: pass
    found+=core.loop_points(f)
    out=[]
    for t in found:
        if lo<=t<=hi and all(abs(t-u)>=0.4 for u in out): out.append(round(t,2))
    return out[:3] or [lo]
