import subprocess, re, core
ZO=("custom:expr='st(0,max(P,0.01));st(1,(X-W/2)/ld(0)+W/2);st(2,(Y-H/2)/ld(0)+H/2);"
    "if(between(ld(1),0,W-1)*between(ld(2),0,H-1),if(eq(PLANE,0),a0(ld(1),ld(2)),if(eq(PLANE,1),a1(ld(1),ld(2)),a2(ld(1),ld(2)))),B)'")
# thu tu: lam tot nhat dung truoc.  (ten, xfade, loc them trong luc chuyen)
TRANS=[("Không","",""),("Cross Dissolve","fade",""),("Mờ đen","fadeblack",""),("Dip to White","fadewhite",""),("Smooth Slide / Push","smoothleft",""),
 ("Blur Dissolve","fade","gblur=sigma=8"),("Cross Zoom","zoomin",""),("Zoom Out",ZO,""),("Whip Pan","slideleft","avgblur=sizeX=30:sizeY=1"),
 ("Zoom Blur","zoomin","gblur=sigma=12"),("Light Leak","fade","colorbalance=rm=.5:gm=.2:bm=-.3,eq=brightness=0.18")]
D=0.3
def merge(parts,out,kinds,D=0.5):
    a=["ffmpeg","-y","-v","error"]; fc=[]; lens=[core.info(p)["dur"] for p in parts]
    for n,p in enumerate(parts):
        a+=["-i",p]; fc.append(f"[{n}:v]settb=AVTB,setpts=PTS-STARTPTS[v{n}]")
    v="v0"; au="0:a"; total=lens[0]
    for i in range(1,len(parts)):
        k=kinds[i-1] if i-1<len(kinds) else 0
        if not k:
            fc+=[f"[{v}][v{i}]concat=n=2:v=1:a=0,settb=AVTB,fps={core.info(parts[0])['fps']}[x{i}]",f"[{au}][{i}:a]concat=n=2:v=0:a=1[a{i}]"]
            v=f"x{i}"; total+=lens[i]
        else:
            _,name,extra=TRANS[k]; d=min(D,lens[i-1]/2,lens[i]/2); off=total-d
            fc.append(f"[{v}][v{i}]xfade=transition={name}:duration={d}:offset={off:.3f}[x{i}]"); v=f"x{i}"
            if extra:
                en=f":enable='between(t,{off:.3f},{off+d:.3f})'"
                fc.append(f"[{v}]{extra.replace(',',en+',')}{en}[y{i}]"); v=f"y{i}"
            fc.append(f"[{au}][{i}:a]acrossfade=d={d}[a{i}]"); total+=lens[i]-d
        au=f"a{i}"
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
