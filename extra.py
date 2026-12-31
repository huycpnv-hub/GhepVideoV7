import subprocess, array, core
from PySide6.QtGui import QPainter, QColor
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import *

def spin(a,b,v):
    w=QSpinBox(); w.setRange(a,b); w.setValue(v); return w
def button(t,fn):
    b=QPushButton(t); b.setAutoDefault(False); b.clicked.connect(lambda _=False:fn()); return b

class Wave(QWidget):
    """Song am + 2 tay nam keo bang chuot."""
    def __init__(s,d,path):
        super().__init__(); s.d=d; s.setFixedHeight(64)
        raw=subprocess.run(["ffmpeg","-v","error","-i",path,"-ac","1","-ar","4000","-f","s16le","-"],capture_output=True,creationflags=core.NOWIN).stdout
        v=array.array("h",raw[:len(raw)//2*2]); n=max(1,len(v)//400)
        s.peaks=[max(map(abs,v[i:i+n]))/32768 for i in range(0,len(v),n)]; s.hit=None
    def total(s): return s.d.p.duration()/1000 or 1
    def paintEvent(s,e):
        q=QPainter(s); W,H=s.width(),s.height(); T=s.total()
        a=int(s.d.a/T*W); b=int((s.d.b or T)/T*W); q.fillRect(a,0,b-a,H,QColor("#2c2a20"))
        for i,p in enumerate(s.peaks):
            x=int(i*W/len(s.peaks)); h=int(p*H/2); q.fillRect(x,H//2-h,1,2*h+1,QColor("#d9b15c"))
        q.fillRect(a,0,4,H,QColor("white")); q.fillRect(b-4,0,4,H,QColor("#e0605a"))
    def mousePressEvent(s,e):
        t=e.position().x()/s.width()*s.total(); s.hit="a" if abs(t-s.d.a)<abs(t-(s.d.b or s.total())) else "b"; s.mouseMoveEvent(e)
    def mouseMoveEvent(s,e):
        T=s.total(); t=max(0,min(T,e.position().x()/s.width()*T)); d=s.d
        if s.hit=="a": d.a=min(t,(d.b or T)-0.2)
        else: d.b=max(t,d.a+0.2)
        d.p.setPosition(int(t*1000)); d.show_()

class Cut(QDialog):
    def __init__(s,app,path):
        super().__init__(app); s.setWindowTitle("Cắt đầu / đuôi"); s.resize(420,720)
        L=QVBoxLayout(s); v=QVideoWidget(); L.addWidget(v,1)
        s.p=QMediaPlayer(s); s.au=QAudioOutput(s); s.p.setAudioOutput(s.au); s.p.setVideoOutput(v)
        s.a,s.b=app.cuts.get(path,(0,None))
        s.wave=Wave(s,path); L.addWidget(s.wave)
        s.sl=QSlider(Qt.Horizontal); s.sl.sliderMoved.connect(s.p.setPosition); L.addWidget(s.sl)
        s.lab=QLabel(); L.addWidget(s.lab)
        def dur(d):
            s.sl.setRange(0,d); s.b=s.b or d/1000; s.show_()
        def pos(x):
            s.sl.setValue(x)
            if s.b and x>=s.b*1000 and s.p.isPlaying(): s.p.pause()
        def set_a(): s.a=min(s.p.position()/1000,s.b-0.2); s.show_()
        def set_b(): s.b=max(s.p.position()/1000,s.a+0.2); s.show_()
        def play(): s.p.setPosition(int(s.a*1000)); s.p.play()
        def reset(): s.a,s.b=0,s.p.duration()/1000; s.show_()
        def suggest():
            (s.a,s.b),_=core.speech_cut(path); s.show_()
        def ok():
            if s.b: app.cuts[path]=(s.a,s.b)
            s.accept()
        s.p.durationChanged.connect(dur); s.p.positionChanged.connect(pos)
        for t,f in (("Đặt điểm ĐẦU tại đây",set_a),("Đặt điểm CUỐI tại đây",set_b),("Phát thử đoạn giữ lại",play),("Không cắt",reset),("Gợi ý AI",lambda:suggest()),("Lưu",ok)): L.addWidget(button(t,f))
        def step(ms): s.p.pause(); s.p.setPosition(max(0,min(s.p.duration(),s.p.position()+ms)))
        for k,f in (("Left",lambda:step(-33)),("Right",lambda:step(33)),("Shift+Left",lambda:step(-1000)),("Shift+Right",lambda:step(1000)),("I",set_a),("O",set_b),("Space",play)):
            QShortcut(QKeySequence(k),s).activated.connect(f)
        s.sl.setFocusPolicy(Qt.NoFocus)
        L.addWidget(QLabel("←/→: 1 khung · Shift+←/→: 1 giây · I: đầu · O: cuối · Space: phát"))
        s.finished.connect(s.p.stop); s.p.setSource(QUrl.fromLocalFile(path)); s.p.pause()
    def show_(s): s.wave.update(); s.lab.setText(f"Giữ từ {s.a:.2f}s đến {s.b or 0:.2f}s")

class Color(QWidget):
    def __init__(s,val,none=False):
        super().__init__(); h=QHBoxLayout(s); h.setContentsMargins(0,0,0,0); s.b=button("",s.pick); h.addWidget(s.b,1)
        if none: h.addWidget(button("Không",lambda:s.put("")))
        s.put(val)
    def put(s,v):
        s.v=v; s.b.setText("Bấm chọn màu" if not v else v); s.b.setStyleSheet(f"background:{v};color:{'#000' if QColor(v).lightness()>128 else '#fff'}" if v else "")
    def pick(s):
        c=QColorDialog.getColor(QColor(s.v or "#ffffff"),s,"Chọn màu")
        if c.isValid(): s.put(c.name())
    def currentData(s): return s.v

class Deco(QScrollArea):
    def __init__(s):
        super().__init__(); w=QWidget(); F=QFormLayout(w)
        s.logo=s.file(F,"Logo","Ảnh (*.png *.jpg)")
        F.addRow(button("Xóa logo",s.logo.clear)); s.lpos=QComboBox(); s.lpos.addItems(["Trên trái","Trên phải","Dưới trái","Dưới phải"]); s.lpos.setCurrentIndex(3)
        s.lsize=spin(5,60,18); s.lalpha=spin(10,100,90)
        s.lpos.setParent(s); s.lpos.hide(); F.addRow("Cỡ logo %",s.lsize); F.addRow("Độ đậm logo %",s.lalpha)
        s.music=s.file(F,"Nhạc nền","Âm thanh (*.mp3 *.wav *.m4a)")
        s.loop=QCheckBox("Lặp lại nếu ngắn hơn video"); s.loop.setChecked(True); F.addRow(s.loop)
        h=QHBoxLayout(); s.mdir=button("Dùng cả thư mục nhạc",lambda:s.music.setText(QFileDialog.getExistingDirectory(s) or s.music.text())); F.addRow(s.mdir)
        s.intro=s.file(F,"Intro cố định","Video (*.mp4 *.mov)"); s.outro=s.file(F,"Outro cố định","Video (*.mp4 *.mov)")
        s.fade=QCheckBox("Chuyển cảnh mờ dần giữa các clip"); F.addRow(s.fade)
        s.texts=[]; s.F=F; s.plus=button("+ Thêm chữ (tối đa 3)",s.add); F.addRow(s.plus)
        s.setWidget(w); s.setWidgetResizable(True); s.setMinimumHeight(220)
    def file(s,F,label,flt):
        e=QLineEdit(); h=QHBoxLayout(); h.addWidget(e)
        h.addWidget(button("Chọn",lambda:e.setText(QFileDialog.getOpenFileName(s,label,"",flt)[0] or e.text()))); F.addRow(label,h); return e
    def add(s,d=None):
        if len(s.texts)>=3: return
        d=d or {}; g=QGroupBox(f"Chữ {len(s.texts)+1}"); f=QFormLayout(g)
        t=QPlainTextEdit(d.get("text","")); t.setMaximumHeight(60)
        color=Color(d.get("color","#ffffff")); bg=Color(d.get("bg",""),True); bga=spin(10,100,d.get("bga",70)); bd=Color(d.get("bd",""),True); bdw=spin(1,30,d.get("bdw",4))
        font=QComboBox(); font.addItems(["Arial","Segoe UI","Tahoma","Verdana","Times New Roman","Georgia","Calibri","Impact","Consolas","Comic Sans MS"]); font.setCurrentText(d.get("font","Arial"))
        size=spin(2,20,d.get("size",6)); alpha=spin(10,100,d.get("alpha",100)); a=spin(0,3600,d.get("from",0)); du=spin(1,3600,d.get("dur",3))
        full=QCheckBox("Hiện suốt video"); full.setChecked(d.get("full",False))
        for n,x in (("Nội dung",t),("Font",font),("Màu chữ",color),("Cỡ chữ %",size),("Độ đậm %",alpha),("Nền",bg),("Độ đậm nền %",bga),("Viền nền",bd),("Độ dày viền",bdw),("Hiện từ giây",a),("Hiện trong (giây)",du)): f.addRow(n,x)
        f.addRow(full); f.addRow(button("Xóa chữ này",lambda:s.drop(g))); s.F.addRow(g)
        s.texts.append((g,lambda:dict(text=t.toPlainText(),font=font.currentText(),bg=bg.currentData(),bga=bga.value(),bd=bd.currentData(),bdw=bdw.value(),color=color.currentData(),size=size.value(),alpha=alpha.value(),dur=du.value(),full=full.isChecked(),**{"from":a.value()})))
    def drop(s,g):
        k=[x for x,_ in s.texts].index(g); s.texts.pop(k); s.F.removeRow(g)
        for n,(x,_) in enumerate(s.texts): x.setTitle(f"Chữ {n+1}")
        if s.dropped: s.dropped(k)
    dropped=None
    def get(s):
        return dict(intro=s.intro.text(),outro=s.outro.text(),fade=s.fade.isChecked(),logo=s.logo.text(),logo_pos=s.lpos.currentIndex(),logo_size=s.lsize.value(),logo_alpha=s.lalpha.value(),music=s.music.text(),music_loop=s.loop.isChecked(),texts=[dict(g(),k=k) for k,(_,g) in enumerate(s.texts)])
    def put(s,d):
        for g,_ in s.texts: s.F.removeRow(g)
        s.texts=[]
        s.intro.setText(d.get("intro","")); s.outro.setText(d.get("outro","")); s.fade.setChecked(d.get("fade",False)); s.logo.setText(d.get("logo","")); s.music.setText(d.get("music","")); s.loop.setChecked(d.get("music_loop",True))
        s.lpos.setCurrentIndex(d.get("logo_pos",3)); s.lsize.setValue(d.get("logo_size",18)); s.lalpha.setValue(d.get("logo_alpha",90))
        for x in d.get("texts",[]): s.add(x)
