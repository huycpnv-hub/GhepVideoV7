import sys, os, re, json, tempfile, threading, subprocess
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import Qt, QTimer, QUrl, QSize, QSettings
from PySide6.QtGui import QDesktopServices, QPixmap, QIcon, QColor
from PySide6.QtWidgets import *
import core, extra, ui, fx, dlg, rename, icons
from PySide6.QtGui import QPalette
from extra import button, spin

EXT=(".mp4",".mov",".mkv",".webm"); HOME=os.path.expanduser("~")
PRESETS=os.path.join(HOME,".ghepvideo_presets.json"); QUEUE=os.path.join(HOME,".ghepvideo_queue.json")
GATE=threading.Event(); GATE.set()
def work(job,fn,*a):
    GATE.wait()
    try:
        d=sum(core.info(x)["dur"] for x in (a[0] if isinstance(a[0],list) else [a[0]]))
        job.update(done=0,total=max(1,d*(2 if isinstance(a[0],list) else 2.5)/a[-1]["speed"]),pct=0); core.PROG.job=job
        return fn(*a)
    finally: core.PROG.job=None
def natural(x): return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)",x)]
def row(*ws):
    h=QHBoxLayout()
    for w in ws: h.addStretch() if w is None else h.addWidget(w)
    return h
def combo(items):
    c=QComboBox()
    for t,v in items: c.addItem(t,v)
    return c

class Delay(QProxyStyle):
    def styleHint(s,h,*a): return 2000 if h==QStyle.SH_ToolTip_WakeUpDelay else super().styleHint(h,*a)
class Files(QTreeWidget):
    def __init__(s,app):
        super().__init__(); s.app=app; s.setHeaderLabels(["Video","Nhóm / Kết quả"]); s.itemChanged.connect(lambda *_:app.regroup()); s.setIconSize(QSize(36,54))
        s.setRootIsDecorated(False); s.setDragDropMode(QAbstractItemView.InternalMove); s.setSelectionMode(QAbstractItemView.ExtendedSelection); s.setAcceptDrops(True)
        s.header().setSectionResizeMode(0,QHeaderView.Stretch); s.header().setStretchLastSection(False); s.header().setSectionResizeMode(1,QHeaderView.ResizeToContents)
    def dragEnterEvent(s,e): e.accept() if e.mimeData().hasUrls() else super().dragEnterEvent(e)
    def dragMoveEvent(s,e): e.accept() if e.mimeData().hasUrls() else super().dragMoveEvent(e)
    def dropEvent(s,e):
        if e.mimeData().hasUrls(): s.app.add_paths([u.toLocalFile() for u in e.mimeData().urls()])
        else: super().dropEvent(e); s.app.regroup()

class Section(QWidget):
    def __init__(s,title,switch=False,open_=False):
        super().__init__(); L=QVBoxLayout(s); L.setContentsMargins(0,0,0,0)
        s.head=QPushButton(); s.head.setObjectName("head"); s.on=QCheckBox("Bật"); s.on.setVisible(switch)
        s.body=QWidget(); s.form=QFormLayout(s.body); L.addLayout(row(s.head,s.on)); L.addWidget(s.body)
        def show(v): s.body.setVisible(v); s.head.setText(("▾  " if v else "▸  ")+title)
        s.head.clicked.connect(lambda:show(s.body.isHidden())); s.on.toggled.connect(show); show(open_)

class App(QWidget):
    def __init__(s):
        super().__init__(); s.setWindowTitle("Huy Cap Studio"); s.resize(1280,780)
        s.ends={}; s.cuts={}; s.jobs=[]; s.pool=None; s.saved=None; s.busy=False; s.cfg=QSettings("GhepVideo","GhepVideo")
        s.nav=QListWidget(); s.nav.setObjectName("nav"); s.nav.setFixedWidth(190)
        s.nav.addItems(["XỬ LÝ","⧉   Ghép video","❐   Tạo cảnh","✎   Đổi tên","QUẢN LÝ","☰   Hàng đợi","⚙   Cài đặt"])
        for n in (0,4): s.nav.item(n).setFlags(Qt.NoItemFlags)
        s.stack=QStackedWidget(); L=QHBoxLayout(s); L.addWidget(s.nav); L.addWidget(s.stack,1)
        s.work_page(); s.queue_page(); s.settings_page(); s.ren=rename.Page(); s.stack.addWidget(s.ren)
        s.nav.currentRowChanged.connect(s.go_page); s.nav.setCurrentRow(1)
        s.tray=QSystemTrayIcon(s.style().standardIcon(QStyle.SP_MediaPlay),s); s.tray.show()
        t=QTimer(s); t.timeout.connect(s.refresh); t.start(500)
        s.default=json.dumps(s.state())
        s.add_paths(sys.argv[1:])
        if "--test" not in sys.argv:
            QTimer.singleShot(300,s.restore)
            if s.auto.isChecked(): QTimer.singleShot(2000,lambda:ui.update(s))
    def work_page(s):
        page=QWidget(); V=QVBoxLayout(page)
        s.title=QLabel(); s.title.setObjectName("title"); s.preset=QComboBox(); s.preset.setEditable(True); s.preset.setMinimumWidth(220)
        s.preset.lineEdit().setPlaceholderText("Tên preset")
        s.par=spin(1,12,min(4,max(1,(os.cpu_count() or 4)//3))); s.par.setToolTip("Số video xử lý cùng lúc. Máy yếu nên để 1-2.")
        V.addLayout(row(s.title,None,s.preset,button("Lưu preset",s.save_new),button("Xóa",s.delete)))
        s.note_=QLabel(); s.note_.setObjectName("hint"); V.addLayout(row(s.note_,None,QLabel("Chạy song song"),s.par,button("Khôi phục",s.reset)))
        mid=QHBoxLayout(); V.addLayout(mid,1); left=QVBoxLayout(); mid.addLayout(left,3); s.xy={}; s.loops={}; s.snap=None; s.stage=dlg.Stage(s); mid.addWidget(s.stage)
        left.addLayout(row(button("+ Thêm video",s.add),button("+ Thêm thư mục",s.add_dir),None,button("Chọn / bỏ chọn hết",s.toggle),button("Bỏ khỏi danh sách",s.remove),button("Xóa hết",lambda:(s.files.clear(),s.regroup()))))
        s.files=Files(s); left.addWidget(s.files,1); s.files.itemDoubleClicked.connect(lambda it,c:s.cut(it))
        s.hint=QLabel("Kéo thả video hoặc thư mục vào bảng · Nhấp đúp để cắt đầu/đuôi"); s.hint.setObjectName("hint"); left.addWidget(s.hint)
        panel=QWidget(); P=QVBoxLayout(panel); sc=QScrollArea(); sc.setWidget(panel); sc.setWidgetResizable(True); sc.setFixedWidth(390); mid.addWidget(sc)
        def sec(*a,**k): x=Section(*a,**k); P.addWidget(x); return x
        s.g_join=sec("Cách ghép",open_=True); s.n=spin(1,50,3); s.n.valueChanged.connect(s.regroup); s.n.valueChanged.connect(s.junctions); s.count.valueChanged.connect(s.junctions) if hasattr(s,"count") else None
        s.cutmode=combo([("Không cắt",0),("AI tự động",1),("AI cắt, tôi duyệt trước",2)])
        s.prefix=QLineEdit("Video_"); s.prefix.textChanged.connect(s.regroup)
        s.g_join.form.addRow("Số clip / 1 video",s.n); s.g_join.form.addRow("Đặt tên",s.prefix)
        z=sec("Cắt khoảng lặng (đầu/đuôi)"); s.s_sil=z; s.minsil=QDoubleSpinBox(); s.minsil.setValue(0.4); s.pad=QDoubleSpinBox(); s.pad.setValue(0.15); bar=QLabel(); bar.setWordWrap(True)
        for w_ in (s.minsil,s.pad): w_.setSingleStep(0.05); w_.setSuffix(" s")
        z.form.addRow("Chế độ",s.cutmode); z.form.addRow("Lặng tối thiểu",s.minsil); z.form.addRow("Chừa quanh lời",s.pad)
        def test():
            it=s.files.currentItem()
            if not it: return bar.setText("Chọn một video trong bảng trước.")
            core.PAD,core.MINSIL=s.pad.value(),s.minsil.value(); x=it.data(0,Qt.UserRole); d_=core.info(x)["dur"]; (a_,b_),_u=core.speech_cut(x)
            cells="".join(f"<td width='{max(1,int(v/d_*100))}%' bgcolor='{c}'>&nbsp;</td>" for v,c in ((a_,'#e0605a'),(b_-a_,'#6fcf97'),(d_-b_,'#e0605a')) if v>0.01)
            bar.setText(f"<table width='100%'><tr>{cells}</tr></table>Xanh = giữ {b_-a_:.1f}s / {d_:.1f}s")
        z.form.addRow(button("Phân tích thử video đang chọn",test)); z.form.addRow(bar)
        s.g_scene=sec("Cảnh",open_=True); s.count=spin(2,6,3); s.start=QDoubleSpinBox(); s.start.setRange(0,600); s.start.setValue(5); s.start.setSuffix(" s")
        s.autoloop=QCheckBox("AI gợi ý điểm loop"); s.autoloop.setChecked(True)
        s.lo=spin(1,30,3); s.hi=spin(2,60,7)
        s.sprefix=QLineEdit("Video_"); s.g_scene.form.addRow("Số cảnh",s.count); s.g_scene.form.addRow("Đặt tên",s.sprefix); s.g_scene.form.addRow("Khi tắt AI: giây",s.start)
        s.lspeed=QDoubleSpinBox(); s.lspeed.setRange(0.8,1.5); s.lspeed.setSingleStep(0.05); s.lspeed.setValue(1); s.g_scene.form.addRow("Tốc độ cảnh loop",s.lspeed); s.g_scene.form.addRow(s.autoloop); s.g_scene.form.addRow(QLabel("Tích vào cảnh muốn ĐẢO NGƯỢC,\nbỏ tích để LẶP XUÔI.\nLời gốc phát một lần, cảnh loop không có lời."))
        s.checks=[]; s.rev=QGridLayout(); s.g_scene.form.addRow(s.rev); s.count.valueChanged.connect(s.boxes); s.count.valueChanged.connect(s.junctions); s.boxes(3); s.g_scene.form.addRow(button("Kiểm tra điểm loop (video đang chọn)",s.check_loop))
        a=sec("Khung hình 9:16"); s.res=combo([("Theo nguồn",0),("720p",720),("1080p",1080),("2K",1440)]); a.form.addRow("Độ phân giải",s.res)
        a=sec("Âm thanh"); s.mute=QCheckBox("Tắt tiếng (xuất không tiếng)"); s.norm=QCheckBox("Đưa các video về cùng độ to"); s.norm.setChecked(True); s.lufs=spin(-24,-8,-12)
        a.form.addRow(s.mute); a.form.addRow(s.norm); a.form.addRow("Độ to (LUFS)",s.lufs); s.mute.toggled.connect(lambda v:(s.norm.setDisabled(v),s.lufs.setDisabled(v)))
        a=sec("Tốc độ"); s.speed=QDoubleSpinBox(); s.speed.setRange(0.8,2); s.speed.setSingleStep(0.05); s.speed.setValue(1)
        a.form.addRow("Tốc độ",s.speed)
        s.s_logo=sec("Logo",True); s.s_text=sec("Chữ",True); s.s_icon=sec("Biểu tượng",True); s.icons=icons.Panel(); s.s_icon.form.addRow(s.icons); s.s_music=sec("Nhạc nền",True); inter=sec("Intro / Outro"); tr=sec("Chuyển cảnh"); s.trform=tr.form; s.tc=[]; s.tdur=QDoubleSpinBox(); s.tdur.setRange(0.2,2); s.tdur.setSingleStep(0.1); s.tdur.setValue(0.3); s.tdur.setSuffix(" s"); tr.form.addRow("Thời lượng",s.tdur)
        d=s.deco=extra.Deco(); d.setParent(s); d.hide()
        for sect,n in ((s.s_logo,4),(s.s_music,3),(inter,2),(s.s_text,1)):
            for _ in range(n):
                r=d.F.takeRow(0); f=r.fieldItem; x=f.widget() or f.layout()
                if f.layout(): x.setParent(None)
                if r.labelItem: sect.form.addRow(r.labelItem.widget(),x)
                else: sect.form.addRow(x)
        d.fade.hide(); s.s_text.form.insertRow(0,d.plus)
        def dropped(k):
            old=dict(s.xy)
            for n in range(k,3): s.xy.pop(str(n),None)
            for n in range(k+1,3):
                if str(n) in old: s.xy[str(n-1)]=old[str(n)]
        d.dropped=dropped
        def icon_dropped(k):
            old=dict(s.xy)
            for n in range(k,3): s.xy.pop(f"i{n}",None)
            for n in range(k+1,3):
                if f"i{n}" in old: s.xy[f"i{n-1}"]=old[f"i{n}"]
        s.icons.dropped=icon_dropped; d.F=s.s_text.form
        s.duck=QCheckBox("Tự hạ nhạc khi có giọng nói"); s.duck.setChecked(True); s.mvol=spin(0,100,35); s.s_music.form.addRow(s.duck); s.s_music.form.addRow("Âm lượng nhạc %",s.mvol)
        a=sec("Xuất file"); s.fps=combo([("Theo nguồn",""),("24","24"),("30","30"),("60","60")]); s.q=combo([("Cân bằng",20),("Cao",17),("Nhẹ",25)])
        s.fast=QCheckBox("Ghép siêu nhanh khi không chỉnh gì")
        for n,w in (("FPS",s.fps),("Chất lượng",s.q)): a.form.addRow(n,w)
        a.form.addRow(s.fast); P.addStretch()
        s.out=QLineEdit(); s.out.setPlaceholderText("Mặc định: thư mục _output cạnh video")
        V.addLayout(row(QLabel("Thư mục xuất"),s.out,button("Chọn…",lambda:s.out.setText(QFileDialog.getExistingDirectory(s) or s.out.text())),button("Mở",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(s.out.text())))))
        for w_,tip in ((s.n,"Cứ bấy nhiêu clip ngắn ghép thành 1 video dài"),(s.cutmode,"Bỏ đoạn im lặng ở đầu và cuối clip để mối nối không khựng"),(s.lufs,"Càng gần 0 càng to"),(s.speed,"1 = giữ nguyên"),(s.fast,"Ghép thẳng, không nén lại"),(s.fps,"Số khung hình mỗi giây"),(s.count,"Tổng số cảnh, gồm cả video gốc"),(s.preset,"Bộ cài đặt đã lưu")): w_.setToolTip(tip)
        s.sum=QLabel(); s.run=button("Ghép && xuất",s.go); s.run.setObjectName("primary")
        V.addLayout(row(s.sum,None,button("Xem trước",s.preview),s.run)); s.stack.addWidget(page)
        try: s.data=json.load(open(PRESETS,encoding="utf-8"))
        except Exception: s.data={}
        s.preset.addItems(s.data); s.preset.setCurrentText(""); s.preset.textActivated.connect(s.load)
    def queue_page(s):
        p=QWidget(); V=QVBoxLayout(p); t=QLabel("Hàng đợi"); t.setObjectName("title"); V.addWidget(t)
        s.table=QTableWidget(0,5); s.table.setHorizontalHeaderLabels(["Tên","Loại","Trạng thái","Tiến độ","Chi tiết"]); s.table.setShowGrid(False); s.table.verticalHeader().hide(); s.table.setAlternatingRowColors(True)
        s.table.setEditTriggers(QAbstractItemView.NoEditTriggers); s.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        hd=s.table.horizontalHeader(); hd.setDefaultAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        for c_,w_ in enumerate((260,110,100,190)): s.table.setColumnWidth(c_,w_)
        hd.setStretchLastSection(True); V.addWidget(s.table)
        V.addLayout(row(button("Tiếp tục",GATE.set),button("Dừng",GATE.clear),button("Hủy việc chờ",lambda:[j["f"].cancel() for j in s.jobs]),button("Chạy lại việc lỗi",s.retry),button("Xóa việc đã xong",s.clear),None,button("Mở thư mục xuất",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(s.out.text() or (os.path.dirname(s.jobs[-1]["out"]) if s.jobs else HOME)))))); s.stack.addWidget(p)
    def settings_page(s):
        p=QWidget(); V=QVBoxLayout(p); t=QLabel("Cài đặt"); t.setObjectName("title"); V.addWidget(t)
        s.enc=combo([("Tự động (khuyên dùng)","auto"),("NVIDIA NVENC","h264_nvenc"),("AMD AMF","h264_amf"),("Intel QuickSync","h264_qsv"),("Chỉ CPU","libx264")])
        def card(title):
            g=QGroupBox(title); v=QVBoxLayout(g); V.addWidget(g); return v
        c1=card("Chung"); c1.addLayout(row(QLabel("Bộ nén video"),s.enc,None))
        s.note=QCheckBox("Thông báo Windows khi xử lý xong"); s.auto=QCheckBox("Tự động cập nhật khi mở app (khi có bản mới)")
        for c,k in ((s.note,"note"),(s.auto,"auto")): c.setChecked(s.cfg.value(k,"true")=="true"); c1.addWidget(c)
        s.enc.setCurrentIndex(max(0,s.enc.findData(s.cfg.value("enc","auto"))))
        def keep():
            for k,v in (("note",s.note.isChecked()),("auto",s.auto.isChecked())): s.cfg.setValue(k,"true" if v else "false")
            s.cfg.setValue("enc",s.enc.currentData())
        b=button("Lưu cài đặt",keep); b.setObjectName("primary"); c1.addLayout(row(b,None))
        c2=card("Chẩn đoán máy"); s.report=QPlainTextEdit(); s.report.setReadOnly(True); c2.addWidget(s.report)
        c2.addLayout(row(button("Dò lại máy",s.diag),button("Sao chép báo cáo",lambda:QApplication.clipboard().setText(s.report.toPlainText())),None))
        def shortcut():
            if os.name=="nt": subprocess.run(["powershell","-NoProfile","-Command",f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\\Huy Cap Studio.lnk');$s.TargetPath='{sys.executable}';$s.Save()"],creationflags=core.NOWIN)
        c3=card("Tích hợp Windows"); c3.addLayout(row(button("Thêm menu chuột phải",lambda:ui.menu(True)),button("Gỡ menu chuột phải",lambda:ui.menu(False)),button("Tạo shortcut Desktop",shortcut),button("Mở thư mục dữ liệu",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(HOME))),None)); s.stack.addWidget(p)
    def go_page(s,row_):
        if row_ in (0,4): return
        i={1:0,2:1,3:4,5:2,6:3}[row_]
        s.stack.setCurrentIndex(3 if i==4 else 0 if i<2 else i-1)
        if i<2:
            s.scene=i==1; s.title.setText("Tạo cảnh" if i else "Ghép video"); s.run.setText("Tạo cảnh && xuất" if i else "Ghép && xuất"); s.s_sil.setVisible(i==0); s.junctions()
            s.note_.setText("Từ 1 video, cắt đoạn sau hook để lặp thành video dài hơn." if i else "Từ nhiều video ngắn, ghép thành 1 video dài.")
            s.g_scene.setVisible(i==1); s.g_join.setVisible(i==0); s.regroup()
    def items(s): return [s.files.topLevelItem(i) for i in range(s.files.topLevelItemCount())]
    def paths(s): return [i.data(0,Qt.UserRole) for i in s.items() if i.checkState(0)==Qt.Checked]
    def toggle(s):
        v=Qt.Unchecked if len(s.paths())==len(s.items()) else Qt.Checked
        for i in s.items(): i.setCheckState(0,v)
    def add_paths(s,ps):
        for p in ps:
            if os.path.isdir(p): s.add_paths([os.path.join(p,f) for f in sorted(os.listdir(p),key=natural) if f.lower().endswith(EXT)]); continue
            if not p.lower().endswith(EXT): continue
            it=QTreeWidgetItem(); it.setText(0,os.path.basename(p)+"\nKhông đọc được"); it.setCheckState(0,Qt.Checked); it.setData(0,Qt.UserRole,p); it.setFlags(it.flags()&~Qt.ItemIsDropEnabled)
            try:
                i=core.info(p); it.setText(0,os.path.basename(p)+f"\n{i['w']}×{i['h']} · {i['dur']:.1f}s · {'có tiếng' if i['audio'] else 'không tiếng'}")
                raw=subprocess.run(["ffmpeg","-v","error","-ss","0.5","-i",p,"-frames:v","1","-vf","scale=72:-1","-f","image2pipe","-c:v","png","-"],capture_output=True,creationflags=core.NOWIN).stdout
                pm=QPixmap(); pm.loadFromData(raw); it.setIcon(0,QIcon(pm))
            except Exception: pass
            s.files.addTopLevelItem(it); s.out.setText(os.path.join(os.path.dirname(p),"_output")); QApplication.processEvents()
        s.regroup()
    def regroup(s,*_):
        if not hasattr(s,"sum"): return
        n=s.n.value(); k=0; s.files.blockSignals(True)
        for it in s.items():
            on=it.checkState(0)==Qt.Checked
            it.setText(1,"—" if not on else "Video riêng" if s.scene else f"{s.prefix.text()}{k//n+1:02d}"); k+=on
        s.files.blockSignals(False); s.sum.setText(f"Đã chọn {k} clip · sẽ xuất {k if s.scene else -(-k//n)} video" if k else "")
    def add(s): s.add_paths(QFileDialog.getOpenFileNames(s,"Chọn video","","Video (*.mp4 *.mov *.mkv *.webm)")[0])
    def add_dir(s):
        d=QFileDialog.getExistingDirectory(s)
        if d: s.add_paths([d])
    def remove(s):
        for it in s.files.selectedItems(): s.files.takeTopLevelItem(s.files.indexOfTopLevelItem(it))
        s.regroup()
    def cut(s,it): extra.Cut(s,it.data(0,Qt.UserRole)).exec()
    def junctions(s,*_):
        if not hasattr(s,"tc") or not hasattr(s,"scene"): return
        need=(s.count.value() if s.scene else s.n.value())-1
        while len(s.tc)>need: s.trform.removeRow(s.tc.pop())
        while len(s.tc)<need:
            c=combo([(t[0],k) for k,t in enumerate(fx.TRANS)]); s.tc.append(c); s.trform.addRow(f"Mối nối {len(s.tc)}",c)
    def boxes(s,n):
        for c in s.checks: c.deleteLater()
        s.checks=[QCheckBox(f"Cảnh {k}") for k in range(2,n+1)]
        if not hasattr(s,"c1"): s.c1=QCheckBox("Cảnh 1"); s.c1.setEnabled(False); s.c1.setToolTip("Video gốc, luôn giữ nguyên"); s.rev.addWidget(s.c1,0,0)
        for k,c in enumerate(s.checks,1): s.rev.addWidget(c,k//4,k%4)
        s.checks[0].setChecked(True)
    def opts(s):
        core.ENC=s.enc.currentData(); core.CQ=s.q.currentData(); d=s.deco.get()
        if not s.s_logo.on.isChecked(): d["logo"]=""
        if not s.s_text.on.isChecked(): d["texts"]=[]
        if not s.s_music.on.isChecked(): d["music"]=""
        core.PAD,core.MINSIL=s.pad.value(),s.minsil.value()
        d["fade"]=False
        d["icons"]=s.icons.get() if s.s_icon.on.isChecked() else []
        return dict(d,ends=dict(s.ends),lspeed=s.lspeed.value(),xy=dict(s.xy),trans=[c.currentData() for c in s.tc],tdur=s.tdur.value(),mute=s.mute.isChecked(),norm=s.norm.isChecked(),duck=s.duck.isChecked(),mvol=s.mvol.value(),width=s.res.currentData(),speed=s.speed.value(),lufs=s.lufs.value(),fps=s.fps.currentData(),fast=s.fast.isChecked(),enc=core.ENC,cq=core.CQ,cuts=dict(s.cuts))
    def fields(s): return [s.n,s.count,s.start,s.speed,s.lufs,s.par,s.lo,s.hi,s.mvol,s.minsil,s.pad,s.lspeed,s.tdur],[s.cutmode,s.res,s.fps,s.q,s.enc],[s.fast,s.autoloop,s.s_logo.on,s.s_text.on,s.s_music.on,s.mute,s.norm,s.duck,s.s_icon.on]
    def save(s):
        k=s.preset.currentText().replace(" (đã sửa)","").strip()
        if not k: return QMessageBox.information(s,"Preset","Gõ tên preset vào ô trước đã.")
        a,b,c=s.fields()
        s.data[k]=dict(**s.state())
        s.write(); s.preset.setCurrentText(k); s.snap=(k,json.dumps(s.state()))
        if s.preset.findText(k)<0: s.preset.addItem(k)
    def state(s):
        a,b,c=s.fields()
        return dict(v=[w.value() for w in a],i=[w.currentIndex() for w in b],c=[w.isChecked() for w in c],rev=[w.isChecked() for w in s.checks],out=s.out.text(),deco=s.deco.get(),icons=s.icons.get(),xy=s.xy,prefix=s.prefix.text(),sprefix=s.sprefix.text(),trans=[c.currentData() for c in s.tc])
    def save_new(s):
        k,ok=QInputDialog.getText(s,"Lưu preset mới","Tên preset")
        if ok and k.strip() in s.data: QMessageBox.warning(s,"Preset","Tên này đã có, hãy đặt tên khác."); return
        if ok and k.strip(): s.preset.setCurrentText(k.strip()); s.save()
    def check_loop(s):
        it=s.files.currentItem() or (s.items() or [None])[0]
        if not it: return
        x=it.data(0,Qt.UserRole); c=fx.candidates(x,3,12)
        d=dlg.Loop(s,x,c,s.checks[0].isChecked(),s.loops.get(x,c[0]),s.ends.get(x))
        if d.exec(): s.loops[x]=d.sl.value()/30; s.ends[x]=d.ends()
    def write(s): json.dump(s.data,open(PRESETS,"w",encoding="utf-8"),ensure_ascii=False)
    def delete(s):
        if s.data.pop(s.preset.currentText(),None) is not None: s.preset.removeItem(s.preset.findText(s.preset.currentText())); s.write()
    def load(s,k):
        p=s.data.get(k)
        if not p or "v" not in p: return
        s.apply(p); s.snap=(k,json.dumps(s.state()))
    def apply(s,p):
        a,b,c=s.fields()
        for w,v in zip(a,p["v"]): w.setValue(v)
        for w,v in zip(b,p["i"]): w.setCurrentIndex(v)
        for w,v in zip(c,p["c"]): w.setChecked(v)
        for w,v in zip(s.checks,p["rev"]): w.setChecked(v)
        s.out.setText(s.out.text() if s.files.topLevelItemCount() else p["out"]); s.deco.put(p["deco"]); s.icons.put(p.get("icons",[])); s.xy=dict(p.get("xy",{})); s.prefix.setText(p.get("prefix","Video_")); s.sprefix.setText(p.get("sprefix","Video_")); s.junctions()
        for c,v in zip(s.tc,p.get("trans",[])): c.setCurrentIndex(v if v<c.count() else 0)
    def reset(s):
        if QMessageBox.question(s,"Khôi phục","Đưa mọi cài đặt về mặc định? Preset đã lưu và danh sách video được giữ nguyên.")!=QMessageBox.Yes: return
        s.snap=None; s.apply(json.loads(s.default)); s.enc.setCurrentIndex(0); s.loops={}; s.ends={}; s.cuts={}; s.preset.setCurrentText("")
    def loop_start(s,x):
        if x in s.loops: return s.loops[x]
        return fx.candidates(x,3,12)[0] if s.autoloop.isChecked() else s.start.value()
    def preview(s):
        f=s.paths()
        if not f: return
        out=os.path.join(tempfile.mkdtemp(),"xem_truoc.mp4"); o=s.opts(); QApplication.setOverrideCursor(Qt.WaitCursor); err=None
        try:
            if s.scene:
                it=s.files.currentItem(); x=it.data(0,Qt.UserRole) if it else f[0]
                core.scenes(x,out,s.loop_start(x),[c.isChecked() for c in s.checks],o)
            else: core.join(f[:s.n.value()],out,o)
        except Exception as e: err=str(e)
        finally: QApplication.restoreOverrideCursor()
        if err: QMessageBox.warning(s,"Lỗi",err)
        else: QDesktopServices.openUrl(QUrl.fromLocalFile(out))
    def go(s):
        f=s.paths()
        if not f: return QMessageBox.information(s,"Chưa có video","Bấm “+ Thêm video” trước.")
        try:
            out=s.out.text() or os.path.join(os.path.dirname(f[0]),"_output"); os.makedirs(out,exist_ok=True); s.out.setText(out)
            o=s.opts(); taken={j["out"] for j in s.jobs}
            def name(n):
                p=core.free_name(os.path.join(out,n+".mp4")); k=1
                while p in taken: p=os.path.join(out,f"{n}_{k}.mp4"); k+=1
                taken.add(p); return p
            if s.scene:
                o=s.opts(); flags=[c.isChecked() for c in s.checks]
                for k,x in enumerate(f,1):
                    p=name(re.sub(r'[\\/:*?"<>|]','',s.sprefix.text())+f"{k:02d}"); s.submit(p,core.scenes,x,p,s.loop_start(x),flags,o)
            else:
                n=s.n.value()
                if len(f)%n and QMessageBox.question(s,"Nhóm lẻ","Video cuối thiếu clip. Vẫn chạy?")!=QMessageBox.Yes: return
                if s.cutmode.currentData() and not s.autocut(f,n,o): return
                for k in range(0,len(f),n):
                    p=name(f"{re.sub(r'[\\/:*?<>|]','',s.prefix.text())}{k//n+1:02d}"); s.submit(p,core.join,f[k:k+n],p,o)
            s.nav.setCurrentRow(5)
        except Exception as e: QMessageBox.warning(s,"Lỗi",str(e))
    def autocut(s,f,n,o):
        unsure=set(); QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for k,x in enumerate(f):
                if x in s.cuts: continue
                (a,b),u=core.speech_cut(x)
                o["cuts"][x]=(0 if k%n==0 else a, core.info(x)["dur"] if k%n==n-1 or k==len(f)-1 else b)
                if u: unsure.add(x)
                QApplication.processEvents()
        finally: QApplication.restoreOverrideCursor()
        if s.cutmode.currentData()==1: return True
        d=QDialog(s); d.setWindowTitle("Duyệt trước: nhấp đúp để sửa"); d.resize(600,500); V=QVBoxLayout(d); w=QListWidget(); V.addWidget(w)
        def fill():
            w.clear()
            for x in f: a,b=o["cuts"][x]; w.addItem(f"{'✎ ' if x in s.cuts else '⚠ ' if x in unsure else ''}{os.path.basename(x)}:  {a:.2f}s → {b:.2f}s")
        def edit(it):
            x=f[w.row(it)]; s.cuts.setdefault(x,o["cuts"][x]); extra.Cut(s,x).exec(); o["cuts"][x]=s.cuts[x]; fill()
        fill(); w.itemDoubleClicked.connect(edit); V.addWidget(button("Xuất",d.accept))
        return d.exec()==QDialog.Accepted
    def submit(s,out,fn,*a):
        if not s.pool or all(j["f"].done() for j in s.jobs): s.pool=ThreadPoolExecutor(s.par.value())
        k=s.table.rowCount(); s.table.insertRow(k)
        for c_,v in enumerate((os.path.splitext(os.path.basename(out))[0],"Tạo cảnh" if fn is core.scenes else "Ghép video","Chờ","","")): s.table.setItem(k,c_,QTableWidgetItem(v))
        bar=QProgressBar(); bar.setTextVisible(False); s.table.setCellWidget(k,3,bar)
        prog={}; s.jobs.append(dict(out=out,call=(fn,a),prog=prog,f=s.pool.submit(work,prog,fn,*a)))
    def retry(s):
        for j in s.jobs:
            f=j["f"]
            if f.done() and (f.cancelled() or f.exception()): j["f"]=s.pool.submit(work,j["prog"],j["call"][0],*j["call"][1])
    def clear(s):
        for k in reversed(range(len(s.jobs))):
            f=s.jobs[k]["f"]
            if f.done() and not f.cancelled() and not f.exception(): s.jobs.pop(k); s.table.removeRow(k)
    def refresh(s):
        on=s.s_logo.on.isChecked() and bool(s.deco.logo.text()) or s.s_text.on.isChecked() and bool(s.deco.texts) or s.s_icon.on.isChecked()
        s.stage.setVisible(bool(on))
        if on:
            x=(s.paths() or [None])[0]
            if x!=getattr(s,"bgx",None): s.bgx=x; s.stage.bg=dlg.frame(x,1,270) if x else QPixmap()
            s.stage.update()
        if s.snap and s.preset.currentText()==s.snap[0] and json.dumps(s.state())!=s.snap[1]: s.preset.setCurrentText(s.snap[0]+" (đã sửa)")
        for k,j in enumerate(s.jobs):
            f=j["f"]; err=f.done() and not f.cancelled() and f.exception()
            t,c=("Đang chạy","#e0b95c") if f.running() else ("Chờ","#999999") if not f.done() else ("Đã hủy","#999999") if f.cancelled() else ("Lỗi","#e0605a") if err else ("Xong","#6fcf97")
            it=s.table.item(k,2); it.setText(t); it.setForeground(QColor(c))
            pct=j["prog"].get("pct",0); fn,a_=j["call"]; clips=f" ({len(a_[0])} clip)" if fn is core.join else ""
            d=s.table.item(k,4); d.setText(f"Xong -> {os.path.basename(j['out'])}{clips}" if t=="Xong" else f"Đang xử lý… {pct}%" if t=="Đang chạy" else str(err).strip()[-200:] if err else ""); d.setToolTip(str(err or ""))
            s.table.cellWidget(k,3).setValue(100 if t=="Xong" else pct if t=="Đang chạy" else 0)
        q=[(j["out"],j["call"][0].__name__,j["call"][1]) for j in s.jobs if not j["f"].done()]
        t=json.dumps(q)
        if s.jobs and t!=s.saved: s.saved=t; open(QUEUE,"w",encoding="utf-8").write(t)
        if s.busy and not q and s.note.isChecked(): s.tray.showMessage("Huy Cap Studio","Đã xử lý xong")
        s.busy=bool(q)
    def restore(s):
        try:
            q=json.load(open(QUEUE,encoding="utf-8"))
            if q and QMessageBox.question(s,"Hàng đợi",f"Chạy tiếp {len(q)} việc dở dang?")==QMessageBox.Yes:
                for out,fn,a in q: core.ENC,core.CQ=a[-1]["enc"],a[-1]["cq"]; s.submit(out,getattr(core,fn),*a)
        except Exception: pass
    def diag(s):
        s.opts(); L=[f"== Huy Cap Studio - chẩn đoán máy ==",f"CPU: {os.cpu_count()} luồng"]
        try:
            if os.name=="nt": L+=["Card đồ họa: "+x.strip() for x in subprocess.run(["powershell","-NoProfile","-Command","(Get-CimInstance Win32_VideoController).Name"],capture_output=True,text=True,creationflags=core.NOWIN).stdout.splitlines() if x.strip()]
            L+=[core.run(['ffmpeg','-version']).splitlines()[0],f"Bộ nén video: {core.encoder()[1]}"]
        except Exception as e: L.append(str(e))
        s.report.setPlainText("\n".join(L))

STYLE="""QWidget{background:#0d0e11;color:#e8e8e8;font-size:13px}
#title{font-size:26px;font-weight:bold;color:#f3e3bd} #hint{color:#888}
QPushButton{background:#1d2027;border:1px solid #2c3039;border-radius:8px;padding:8px 14px} QPushButton:hover{border-color:#d9b15c}
#primary{background:#e0b95c;color:#111;font-weight:bold;font-size:15px;padding:12px 36px} #head{text-align:left;border:0;font-weight:bold}
#nav{border:0;background:#111318;font-size:15px} #nav::item{padding:14px 8px;border-radius:8px} #nav::item:selected{background:#2b2517;color:#f0d28a}
QTreeWidget::item:selected{background:#2b2517;color:#fff}
QGroupBox{border:1px solid #2c3039;border-radius:10px;margin-top:16px;padding:12px;font-weight:bold} QGroupBox::title{subcontrol-origin:margin;left:12px}
QTreeWidget,QTableWidget,QLineEdit,QComboBox,QPlainTextEdit{background:#15171c;border:1px solid #2c3039;border-radius:6px;padding:4px}
QCheckBox::indicator{width:16px;height:16px;border:2px solid #8a8f99;border-radius:4px;background:#15171c} QCheckBox::indicator:checked{background:#e0b95c;border-color:#f3e3bd}
QTreeWidget::indicator{width:16px;height:16px;border:2px solid #8a8f99;border-radius:4px} QTreeWidget::indicator:checked{background:#e0b95c}
QToolTip{background:#2b2517;color:#fff;border:1px solid #d9b15c}
QTableWidget{alternate-background-color:#14161b} QTableWidget::item{padding:4px 8px;border:0}
QProgressBar{background:#262931;border:0;border-radius:3px;min-height:6px;max-height:6px;margin:0 8px}
QProgressBar::chunk{border-radius:3px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #c99b45,stop:1 #f3d999)}
QHeaderView::section{background:#15171c;color:#999;border:0;padding:8px}"""
if __name__=="__main__":
    a=QApplication(sys.argv); a.setStyle(Delay("Fusion")); a.setPalette(QPalette(QColor("#2c3039"),QColor("#0d0e11"))); a.setStyleSheet(STYLE); a.setWindowIcon(QIcon(os.path.join(getattr(sys,"_MEIPASS",os.path.dirname(os.path.abspath(__file__))),"icon.ico"))); a.aboutToQuit.connect(GATE.set)
    w=App(); w.show(); sys.exit(a.exec())
