import math
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QImage, QPainter, QPainterPath, QPainterPathStroker, QColor, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import *
from extra import button, spin, Color

def shape(t,S):
    """Hinh chi XUONG trong o vuong S."""
    p=QPainterPath()
    if t["type"]=="arrow":
        c=t.get("curve",0)/100*S*.6; a=QPointF(S*.5,S*.06); m=QPointF(S*.5+c,S*.38); e=QPointF(S*.5,S*.66)
        line=QPainterPath(a); line.quadTo(m,e); st=QPainterPathStroker(); st.setWidth(S*.17); st.setCapStyle(Qt.RoundCap); p=st.createStroke(line)
        dx,dy=e.x()-m.x(),e.y()-m.y(); n=math.hypot(dx,dy); dx,dy=dx/n,dy/n
        base=QPointF(e.x()-dx*S*.04,e.y()-dy*S*.04); tip=QPointF(base.x()+dx*S*.34,base.y()+dy*S*.34)
        head=QPainterPath(); head.addPolygon(QPolygonF([QPointF(base.x()-dy*S*.24,base.y()+dx*S*.24),tip,QPointF(base.x()+dy*S*.24,base.y()-dx*S*.24)])); head.closeSubpath(); p=p.united(head)
    else:  # ban tay chi
        for x,y,w,h,r in ((.30,.04,.46,.16,.05),(.24,.16,.56,.36,.14),(.31,.38,.17,.58,.085),(.47,.40,.12,.24,.06),(.58,.38,.12,.22,.06),(.69,.34,.11,.20,.055),(.14,.24,.16,.30,.08)):
            q=QPainterPath(); q.addRoundedRect(QRectF(x*S,y*S,w*S,h*S),r*S,r*S); p=p.united(q)
    return p.simplified()

def render(t,W):
    S=max(16,W*t["size"]//100); img=QImage(int(S*1.5),int(S*1.5),QImage.Format_ARGB32_Premultiplied); img.fill(Qt.transparent)
    q=QPainter(img); q.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform); q.setOpacity(t["alpha"]/100)
    q.translate(img.width()/2,img.height()/2); q.rotate(t["angle"]); q.translate(-S/2,-S/2)
    if t["type"]=="png":
        src=QImage(t.get("path",""))
        if not src.isNull():
            src=src.scaled(S,S,Qt.KeepAspectRatio,Qt.SmoothTransformation); q.drawImage((S-src.width())//2,(S-src.height())//2,src)
    else:
        p=shape(t,S); bw=t.get("bdw",0)*S/200
        if bw: q.setPen(QPen(QColor(t["bd"]),bw*2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin)); q.setBrush(Qt.NoBrush); q.drawPath(p)
        q.fillPath(p,QColor(t["color"]))
    q.end(); return img

def overlay(t,W,H,xy):
    """Tra ve (anh, loc them truoc overlay, x, y, enable) cho ffmpeg."""
    img=render(t,W); x,y=xy or (.1,.55); cx=int(x*W)+img.width()//2; cy=int(y*H)+img.height()//2
    pre="format=rgba"; X=f"{cx}-w/2"; Y=f"{cy}-h/2"; en=[]
    if t["anim"]=="bounce":
        r=math.radians(t["angle"]); amp=W*.035
        X+=f"+({-math.sin(r)*amp:.2f})*abs(sin(2*PI*t*1.2))"; Y+=f"+({math.cos(r)*amp:.2f})*abs(sin(2*PI*t*1.2))"
    if t["anim"]=="pulse": pre+=",scale=w='trunc(iw*(1+0.12*sin(2*PI*t*1.5))/2)*2':h=-2:eval=frame"
    if t["anim"]=="blink": en.append("lt(mod(t,0.8),0.55)")
    if not t["full"]: en.append(f"between(t,{t['from']},{t['from']+t['dur']})")
    return img,pre,X,Y,(f":enable='{'*'.join(en)}'" if en else "")

def combo(items,val):
    c=QComboBox()
    for n,v in items: c.addItem(n,v)
    c.setCurrentIndex(max(0,c.findData(val))); return c

class Panel(QWidget):
    dropped=None
    def __init__(s):
        super().__init__(); s.V=QVBoxLayout(s); s.V.setContentsMargins(0,0,0,0); s.items=[]; s.V.addWidget(button("+ Thêm biểu tượng (tối đa 3)",s.add))
    def add(s,d=None):
        if len(s.items)>=3: return
        d=d or {}; g=QGroupBox(f"Biểu tượng {len(s.items)+1}"); f=QFormLayout(g)
        typ=combo([("Mũi tên chỉ xuống","arrow"),("Bàn tay chỉ","hand"),("Ảnh PNG của tôi","png")],d.get("type","arrow"))
        path=QLineEdit(d.get("path",""))
        pick=button("Chọn ảnh PNG",lambda:path.setText(QFileDialog.getOpenFileName(s,"Ảnh","","PNG (*.png)")[0] or path.text()))
        color=Color(d.get("color","#e53935")); bd=Color(d.get("bd","#ffffff")); bdw=spin(0,20,d.get("bdw",6))
        curve=QSlider(Qt.Horizontal); curve.setRange(-100,100); curve.setValue(d.get("curve",0))
        angle=QSlider(Qt.Horizontal); angle.setRange(-180,180); angle.setValue(d.get("angle",0))
        size=spin(5,60,d.get("size",16)); alpha=spin(10,100,d.get("alpha",100))
        anim=combo([("Nhún theo hướng chỉ","bounce"),("Đứng yên","none"),("Phóng to thu nhỏ","pulse"),("Nhấp nháy","blink")],d.get("anim","bounce"))
        full=QCheckBox("Hiện suốt video"); full.setChecked(d.get("full",True)); a=spin(0,3600,d.get("from",0)); du=spin(1,3600,d.get("dur",3))
        for n,w in (("Loại",typ),("Ảnh",path),("",pick),("Màu",color),("Màu viền",bd),("Độ dày viền",bdw),("Cong ↔ thẳng",curve),("Hướng (xoay)",angle),("Cỡ %",size),("Độ đậm %",alpha),("Hiệu ứng động",anim),("Hiện từ giây",a),("Hiện trong (giây)",du)): f.addRow(n,w)
        f.addRow(full); f.addRow(button("Xóa biểu tượng này",lambda:s.drop(g))); s.V.addWidget(g)
        def vis(*_):
            v=typ.currentData()
            for w,on in ((path,v=="png"),(pick,v=="png"),(color,v!="png"),(bd,v!="png"),(bdw,v!="png"),(curve,v=="arrow")): f.setRowVisible(w,on)
        typ.currentIndexChanged.connect(vis); vis()
        s.items.append((g,size,alpha,lambda:dict(type=typ.currentData(),path=path.text(),color=color.currentData(),bd=bd.currentData(),bdw=bdw.value(),curve=curve.value(),angle=angle.value(),size=size.value(),alpha=alpha.value(),anim=anim.currentData(),full=full.isChecked(),dur=du.value(),**{"from":a.value()})))
    def drop(s,g):
        k=[i[0] for i in s.items].index(g); s.items.pop(k); g.hide(); g.deleteLater()
        for n,i in enumerate(s.items): i[0].setTitle(f"Biểu tượng {n+1}")
        if s.dropped: s.dropped(k)
    def get(s): return [dict(i[3](),k=n) for n,i in enumerate(s.items)]
    def put(s,data):
        for i in list(s.items): i[0].hide(); i[0].deleteLater()
        s.items=[]
        for d in data: s.add(d)
