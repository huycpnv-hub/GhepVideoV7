import os, subprocess, tempfile
from PySide6.QtCore import Qt, QUrl, QRectF
from PySide6.QtGui import QPainter, QColor, QPixmap, QFont, QDesktopServices
from PySide6.QtWidgets import *
import core
from extra import button

def frame(f,t,w=216):
    raw=subprocess.run(["ffmpeg","-v","error","-ss",str(max(0,t)),"-i",f,"-frames:v","1","-vf",f"scale={w}:-1","-f","image2pipe","-c:v","png","-"],capture_output=True,creationflags=core.NOWIN).stdout
    p=QPixmap(); p.loadFromData(raw); return p

class Stage(QWidget):
    """Khung 9:16: keo de di chuyen, lan chuot = co, Ctrl+lan = dam nhat."""
    def __init__(s,app):
        super().__init__(); s.app=app; s.setFixedSize(270,480); s.bg=QPixmap(); s.rects={}; s.hit=None
        s.setToolTip("Kéo để di chuyển · Lăn chuột: phóng to/thu nhỏ · Ctrl + lăn: đậm nhạt")
    def paintEvent(s,e):
        a=s.app; d=a.deco; q=QPainter(s); W,H=270,480; q.fillRect(s.rect(),QColor("#222"))
        if not s.bg.isNull(): q.drawPixmap(0,(H-s.bg.height()*W//s.bg.width())//2,s.bg.scaledToWidth(W))
        q.setPen(QColor(255,255,255,70)); q.drawRect(14,50,W-64,H-150); q.drawText(18,64,"vùng an toàn TikTok")
        s.rects={}; pm=QPixmap(d.logo.text())
        if a.s_logo.on.isChecked() and not pm.isNull():
            pm=pm.scaledToWidth(max(1,W*d.lsize.value()//100)); x,y=a.xy.get("logo",[.72,.82])
            q.setOpacity(d.lalpha.value()/100); q.drawPixmap(int(x*W),int(y*H),pm); s.rects["logo"]=QRectF(int(x*W),int(y*H),pm.width(),pm.height())
        if a.s_text.on.isChecked():
            for k,(g,get) in enumerate(d.texts):
                t=get(); f=QFont("Arial"); f.setPixelSize(max(6,W*t["size"]//100)); q.setFont(f)
                q.setOpacity(t["alpha"]/100); q.setPen(QColor(t["color"].replace("0x","#")))
                x,y=a.xy.get(str(k),[.15,[.1,.46,.75][t["pos"]]])
                r=q.boundingRect(QRectF(x*W,y*H,W*2,H),0,t["text"] or f"Chữ {k+1}"); q.drawText(r,0,t["text"] or f"Chữ {k+1}"); s.rects[str(k)]=r
    def mousePressEvent(s,e):
        p=e.position(); s.hit=next((k for k,r in reversed(list(s.rects.items())) if r.contains(p)),None)
        if s.hit is not None: s.off=p-s.rects[s.hit].topLeft()
    def mouseMoveEvent(s,e):
        if s.hit is None: return
        p=e.position()-s.off; s.app.xy[s.hit]=[min(.95,max(0,p.x()/270)),min(.95,max(0,p.y()/480))]; s.update()
    def wheelEvent(s,e):
        p=e.position(); k=next((k for k,r in s.rects.items() if r.contains(p)),None)
        if k is None: return
        d=s.app.deco; step=1 if e.angleDelta().y()>0 else -1
        size,alpha=(d.lsize,d.lalpha) if k=="logo" else d.texts[int(k)][0].findChildren(QSpinBox)[:2]
        w=alpha if e.modifiers()&Qt.ControlModifier else size
        w.setValue(w.value()+step*(5 if w is alpha else 1)); s.update()

class Loop(QDialog):
    def __init__(s,app,f,cands,rev,start):
        super().__init__(app); s.setWindowTitle("Kiểm tra điểm loop: "+os.path.basename(f)); dur=core.info(f)["dur"]
        L=QVBoxLayout(s); L.addWidget(QLabel("Trái: ngay TRƯỚC điểm cắt (còn trong hook). Phải: ngay SAU điểm cắt (đầu đoạn loop)."))
        a,b=QLabel(),QLabel(); h=QHBoxLayout(); h.addWidget(a); h.addWidget(b); L.addLayout(h); lab=QLabel(); L.addWidget(lab)
        s.sl=QSlider(Qt.Horizontal); s.sl.setRange(1,int(dur*30)-2); L.addWidget(s.sl)
        def show():
            t=s.sl.value()/30; a.setPixmap(frame(f,t-0.07)); b.setPixmap(frame(f,t+0.03)); lab.setText(f"Điểm cắt: {t:.2f} giây   (←/→ nhích 1 khung)")
        s.sl.valueChanged.connect(show); s.sl.setValue(int(start*30)); show()
        h=QHBoxLayout(); L.addLayout(h)
        for k,t in enumerate(cands): h.addWidget(button(f"Gợi ý {k+1}: {t}s",lambda t=t:s.sl.setValue(int(t*30))))
        def play(join):
            t=s.sl.value()/30; out=os.path.join(tempfile.mkdtemp(),"thu.mp4")
            if join:
                tail=f"[1:v]reverse[b]" if rev else "[1:v]null[b]"
                core.run(["ffmpeg","-y","-v","error","-ss",str(dur-1.5),"-i",f,"-ss",str(dur-1.5 if rev else t),"-t","1.5","-i",f,"-filter_complex",tail+";[0:v][b]concat=n=2:v=1[v]","-map","[v]",out])
            else: core.run(["ffmpeg","-y","-v","error","-t",str(t),"-i",f,out])
            QDesktopServices.openUrl(QUrl.fromLocalFile(out))
        h=QHBoxLayout(); L.addLayout(h)
        for n,fn in (("Phát hook (nghe trọn câu?)",lambda:play(False)),("Phát mối nối Cảnh 1 → 2",lambda:play(True)),("Dùng điểm này",s.accept)): h.addWidget(button(n,fn))
