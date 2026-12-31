import os, subprocess, tempfile
from PySide6.QtCore import Qt, QUrl, QRectF
from PySide6.QtGui import QPainter, QColor, QPixmap, QFont, QDesktopServices, QImage, QFontMetrics, QPen
from PySide6.QtWidgets import *
import core
from extra import button

def frame(f,t,w=216):
    raw=subprocess.run(["ffmpeg","-v","error","-ss",str(max(0,t)),"-i",f,"-frames:v","1","-vf",f"scale={w}:-1","-f","image2pipe","-c:v","png","-"],capture_output=True,creationflags=core.NOWIN).stdout
    p=QPixmap(); p.loadFromData(raw); return p

def text_layer(t,W,H,xy):
    """Tra ve (anh chu co nen/vien, x, y)."""
    f=QFont(t.get("font","Arial")); f.setPixelSize(max(6,W*t["size"]//100)); text=t["text"] or " "
    r=QFontMetrics(f).boundingRect(0,0,W*3,H*3,Qt.AlignHCenter,text)
    pad=max(4,f.pixelSize()//4); bw=max(1,round(t.get("bdw",4)*W/1080)) if t.get("bd") else 0
    img=QImage(r.width()+2*(pad+bw),r.height()+2*(pad+bw),QImage.Format_ARGB32_Premultiplied); img.fill(Qt.transparent)
    q=QPainter(img); q.setRenderHint(QPainter.Antialiasing); box=QRectF(img.rect()).adjusted(bw/2,bw/2,-bw/2,-bw/2)
    if t.get("bg"):
        c=QColor(t["bg"]); c.setAlphaF(t.get("bga",70)/100); q.setPen(Qt.NoPen); q.setBrush(c); q.drawRoundedRect(box,pad,pad)
    if bw: q.setPen(QPen(QColor(t["bd"]),bw)); q.setBrush(Qt.NoBrush); q.drawRoundedRect(box,pad,pad)
    q.setFont(f); q.setOpacity(t["alpha"]/100); q.setPen(QColor(t["color"].replace("0x","#")))
    q.drawText(img.rect(),Qt.AlignCenter,text); q.end()
    x,y=(int(xy[0]*W),int(xy[1]*H)) if xy else ((W-img.width())//2,int(H*.1))
    return img,x,y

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
                t=get(); t["text"]=t["text"] or f"Chữ {k+1}"
                img,x,y=text_layer(t,W,H,a.xy.get(str(k)))
                q.setOpacity(1); q.drawImage(x,y,img); s.rects[str(k)]=QRectF(x,y,img.width(),img.height())
        if a.s_icon.on.isChecked():
            import icons
            q.setOpacity(1); q.setPen(QColor(255,210,80,200)); cart=QRectF(8,H*.70,W*.62,26); q.drawRect(cart)
            q.setFont(QFont("Arial",8)); q.drawText(cart,Qt.AlignCenter,"vị trí giỏ hàng (ước lượng)")
            for k,t in enumerate(a.icons.get()):
                img=icons.render(t,W); x,y=a.xy.get(f"i{k}",[.1+.25*k,.55]); q.drawImage(int(x*W),int(y*H),img)
                m=img.width()//6; s.rects[f"i{k}"]=QRectF(int(x*W),int(y*H),img.width(),img.height()).adjusted(m,m,-m,-m)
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
        size,alpha=(d.lsize,d.lalpha) if k=="logo" else s.app.icons.items[int(k[1:])][1:3] if k[0]=="i" else d.texts[int(k)][0].findChildren(QSpinBox)[:2]
        w=alpha if e.modifiers()&Qt.ControlModifier else size
        w.setValue(w.value()+step*(5 if w is alpha else 1)); s.update()

class Loop(QDialog):
    def __init__(s,app,f,cands,rev,start,ends):
        super().__init__(app); s.setWindowTitle("Kiểm tra điểm loop: "+os.path.basename(f)); dur=core.info(f)["dur"]; N=int(dur*30)
        L=QVBoxLayout(s); h=QHBoxLayout(); L.addLayout(h); pics=[QLabel() for _ in range(3)]
        for p,n in zip(pics,("Trước điểm cắt","Đầu đoạn loop","Đuôi đoạn loop")):
            v=QVBoxLayout(); v.addWidget(QLabel(n)); v.addWidget(p); h.addLayout(v)
        def slider(text,val):
            lab=QLabel(); w=QSlider(Qt.Horizontal); w.setRange(1,N); w.setValue(round(val*30)); L.addWidget(lab); L.addWidget(w)
            w.show_=lambda:lab.setText(f"{text}: {w.value()/30:.2f}s"); return w,lab
        end,end1=ends or (dur,None)
        s.sl,_=slider("Điểm ĐẦU loop",start); s.el,_=slider("Điểm CUỐI loop",end)
        s.link=QCheckBox("Khớp đuôi Cảnh 1 theo đuôi loop"); s.link.setChecked(end1 is None); L.addWidget(s.link)
        s.e1,lab1=slider("Điểm CUỐI Cảnh 1",end1 or end); warn=QLabel(); warn.setStyleSheet("color:#e0b95c"); L.addWidget(warn)
        def show(*_):
            if s.el.value()<s.sl.value()+15: s.el.setValue(s.sl.value()+15)
            if s.link.isChecked(): s.e1.setValue(s.el.value())
            for w in (s.sl,s.el,s.e1): w.show_()
            s.e1.setVisible(not s.link.isChecked()); lab1.setVisible(not s.link.isChecked())
            warn.setText("Đuôi hai bên lệch nhau: mối nối Cảnh 1 → 2 có thể giật hình." if s.e1.value()!=s.el.value() else "")
            for p,t in zip(pics,(s.sl.value()/30-0.07,s.sl.value()/30+0.03,s.el.value()/30-0.1)): p.setPixmap(frame(f,t,180))
        for w in (s.sl,s.el,s.e1): w.valueChanged.connect(show)
        s.link.toggled.connect(show); show()
        h=QHBoxLayout(); L.addLayout(h)
        for k,t in enumerate(cands): h.addWidget(button(f"Gợi ý {k+1}: {t}s",lambda t=t:s.sl.setValue(round(t*30))))
        def play(join):
            a,b,c=s.sl.value()/30,s.el.value()/30,s.e1.value()/30; out=os.path.join(tempfile.mkdtemp(),"thu.mp4")
            if join:
                seg=b-1.5 if rev else a
                core.run(["ffmpeg","-y","-v","error","-ss",str(max(0,c-1.5)),"-t","1.5","-i",f,"-ss",str(max(a,seg)),"-t","1.5","-i",f,"-ss",str(max(0,c-1.5)),"-t","3","-i",f,
                    "-filter_complex",("[1:v]reverse[b]" if rev else "[1:v]null[b]")+";[0:v][b]concat=n=2:v=1[v]","-map","[v]","-map","2:a?",out])
            else: core.run(["ffmpeg","-y","-v","error","-t",str(a),"-i",f,out])
            QDesktopServices.openUrl(QUrl.fromLocalFile(out))
        h=QHBoxLayout(); L.addLayout(h)
        for n,fn in (("Phát hook",lambda:play(False)),("Phát mối nối Cảnh 1 → 2",lambda:play(True)),("Dùng các điểm này",s.accept)): h.addWidget(button(n,fn))
    def ends(s): return (s.el.value()/30, None if s.link.isChecked() else s.e1.value()/30)
