import os, sys, json, tempfile, threading, urllib.request
from PySide6.QtCore import Qt, QTimer, QSettings
from PySide6.QtWidgets import *
import core
from extra import button
try: from version import VER, REPO
except ImportError: VER, REPO = 0, ""

def menu(on):
    if os.name!="nt": return
    import winreg as r
    exe=sys.executable
    for k in ["Directory"]+[f"SystemFileAssociations\\{x}" for x in (".mp4",".mov",".mkv",".webm")]:
        p=f"Software\\Classes\\{k}\\shell\\GhepVideo"
        if on:
            r.SetValue(r.HKEY_CURRENT_USER,p,r.REG_SZ,"Mở bằng Huy Cap Studio")
            r.SetValue(r.HKEY_CURRENT_USER,p+"\\command",r.REG_SZ,f'"{exe}" "%1"')
        else:
            for q in (p+"\\command",p):
                try: r.DeleteKey(r.HKEY_CURRENT_USER,q)
                except OSError: pass

def update(w):
    if not REPO: return
    try:
        j=json.load(urllib.request.urlopen(f"https://api.github.com/repos/{REPO}/releases/latest",timeout=4))
        if int(j["tag_name"].lstrip("v"))<=VER or QMessageBox.question(w,"Cập nhật","Có bản mới. Tải và cài?")!=QMessageBox.Yes: return
        p=os.path.join(tempfile.gettempdir(),"GhepVideo-Setup.exe")
        urllib.request.urlretrieve(j["assets"][0]["browser_download_url"],p); os.startfile(p); QApplication.quit()
    except Exception: pass

def skin(w):
    L=w.layout(); items=[L.takeAt(0) for _ in range(L.count())]
    def page(parts):
        p=QWidget(); v=QVBoxLayout(p)
        for it in parts:
            if it.widget(): v.addWidget(it.widget())
            else: v.addLayout(it.layout())
        return p,v
    work,wv=page(items[:5]); q,_=page(items[5:]); st=QWidget(); sv=QVBoxLayout(st)
    bar=QLabel(); wv.addWidget(bar)
    def paint():
        cells=["#d9b15c|Cảnh 1: gốc"]+[("#c0605a|" if c.isChecked() else "#4f8f6b|")+f"Cảnh {k+2}: {'đảo' if c.isChecked() else 'xuôi'}" for k,c in enumerate(w.checks)]
        bar.setVisible(w.tabs.currentIndex()==1)
        bar.setText("<table width='100%'><tr>"+"".join(f"<td bgcolor='{c.split('|')[0]}' align='center'>{c.split('|')[1]}</td>" for c in cells)+"</tr></table>")
    def preview():
        f=[w.files.item(i).text() for i in range(w.files.count())]
        if not f: return
        out=os.path.join(tempfile.mkdtemp(),"xem_truoc.mp4"); o=w.opts(); QApplication.setOverrideCursor(Qt.WaitCursor); err=None
        try:
            if w.tabs.currentIndex()==1:
                x=(w.files.currentItem() or w.files.item(0)).text()
                start=w.cuts[x][0] if x in w.cuts else core.loop_point(x) if w.autoloop.isChecked() else w.start.value()
                core.scenes(x,out,start,[c.isChecked() for c in w.checks],o)
            else: core.join(f[:w.n.value()],out,o)
        except Exception as e: err=str(e)
        finally: QApplication.restoreOverrideCursor()
        if err: QMessageBox.warning(w,"Lỗi",err)
        elif os.name=="nt": os.startfile(out)
    h=QHBoxLayout(); h.addWidget(button("Xem trước (video đầu)",preview)); h.addWidget(button("XỬ LÝ",w.go)); wv.addLayout(h)
    cfg=QSettings("GhepVideo","GhepVideo")
    note=QCheckBox("Thông báo Windows khi xử lý xong"); auto=QCheckBox("Tự kiểm tra cập nhật khi mở app")
    for c,k in ((note,"note"),(auto,"auto")):
        c.setChecked(cfg.value(k,"true")=="true"); c.toggled.connect(lambda v,k=k:cfg.setValue(k,"true" if v else "false")); sv.addWidget(c)
    for t,fn in (("Thêm menu chuột phải",lambda:menu(True)),("Gỡ menu chuột phải",lambda:menu(False)),("Chẩn đoán máy",w.diag),("Kiểm tra cập nhật",lambda:update(w))): sv.addWidget(button(t,fn))
    sv.addWidget(QLabel(f"Phiên bản {VER}")); sv.addStretch()
    stack=QStackedWidget()
    for p in (work,q,st): stack.addWidget(p)
    nav=QListWidget(); nav.addItems(["Ghép video","Tạo cảnh","Logo / Chữ / Nhạc","Hàng đợi","Cài đặt"]); nav.setFixedWidth(170)
    def go(i):
        stack.setCurrentIndex(0 if i<3 else i-2)
        if i<3: w.tabs.setCurrentIndex(i); paint()
    nav.currentRowChanged.connect(go); w.tabs.tabBar().hide()
    h=QHBoxLayout(); h.addWidget(nav); h.addWidget(stack,1); L.addLayout(h)
    w.count.valueChanged.connect(lambda _:(paint(),[c.toggled.connect(paint) for c in w.checks]))
    for c in w.checks: c.toggled.connect(paint)
    nav.setCurrentRow(0); w.resize(1100,760)
    tray=QSystemTrayIcon(w.style().standardIcon(QStyle.SP_MediaPlay),w); tray.show(); busy=[False]
    def watch():
        b=any(not j["f"].done() for j in w.jobs)
        if busy[0] and not b and note.isChecked(): tray.showMessage("GhepVideo","Đã xử lý xong")
        busy[0]=b
    t=QTimer(w); t.timeout.connect(watch); t.start(700)
    for a in sys.argv[1:]:
        if os.path.isfile(a): w.files.addItem(a)
        elif os.path.isdir(a): w.files.addItems([os.path.join(a,x) for x in sorted(os.listdir(a)) if x.lower().endswith((".mp4",".mov",".mkv",".webm"))])
    if auto.isChecked() and "--test" not in sys.argv: QTimer.singleShot(1500,lambda:update(w))
