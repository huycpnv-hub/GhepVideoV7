import subprocess, re, core
ZO=("custom:expr='st(0,max(P,0.01));st(1,(X-W/2)/ld(0)+W/2);st(2,(Y-H/2)/ld(0)+H/2);"
    "if(between(ld(1),0,W-1)*between(ld(2),0,H-1),if(eq(PLANE,0),a0(ld(1),ld(2)),if(eq(PLANE,1),a1(ld(1),ld(2)),a2(ld(1),ld(2)))),B)'")
# thu tu: lam tot nhat dung truoc.  (ten, xfade, loc them trong luc chuyen)
TRANS=[("Không",""),("Cross Dissolve","fade"),("Mờ đen","black"),("Dip to White","white"),("Smooth Slide / Push","smoothleft")]
D=0.3
def merge(parts,out,kinds,D=0.3):
    """Mo den / trang: mo ra roi mo vao, khong dung hinh. Dissolve / Slide: giu khung cuoi trong luc chuyen. Tieng luon noi tiep."""
    a=["ffmpeg","-y","-v","error"]; fc=[]; lens=[core.info(p)["dur"] for p in parts]; n_=len(parts)
    ks=[(kinds[i] or 0) if i<len(kinds) else 0 for i in range(n_-1)]+[0]; ks=[k if k<len(TRANS) else 0 for k in ks]
    for n,p in enumerate(parts):
        a+=["-i",p]; f="settb=AVTB,setpts=PTS-STARTPTS"
        if n and ks[n-1] in (2,3): f+=f",fade=t=in:d={D/2}:color={TRANS[ks[n-1]][1]}"
        if ks[n] in (2,3): f+=f",fade=t=out:st={max(0,lens[n]-D/2)}:d={D/2}:color={TRANS[ks[n]][1]}"
        if ks[n] in (1,4): f+=f",tpad=stop_mode=clone:stop_duration={min(D,lens[n+1]/2)}"
        fc.append(f"[{n}:v]{f},fps={core.info(parts[0])['fps']},settb=AVTB[v{n}]")
    v="v0"; au="0:a"; total=lens[0]; fps=core.info(parts[0])["fps"]
    for i in range(1,n_):
        k=ks[i-1]
        if k in (1,4): fc.append(f"[{v}][v{i}]xfade=transition={TRANS[k][1]}:duration={min(D,lens[i]/2)}:offset={total:.3f},settb=AVTB[x{i}]")
        else: fc.append(f"[{v}][v{i}]concat=n=2:v=1:a=0,fps={fps},settb=AVTB[x{i}]")
        fc.append(f"[{au}][{i}:a]concat=n=2:v=0:a=1[a{i}]"); v=f"x{i}"; au=f"a{i}"; total+=lens[i]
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
