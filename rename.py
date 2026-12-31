import os, re, uuid
from PySide6.QtWidgets import *
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from extra import button, spin
EXT=(".mp4",".mov",".mkv",".webm")
def natural(x): return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)",x)]
def move(pairs):
    srcs={os.path.normcase(a) for a,_ in pairs}
    for _,b in pairs:
        if os.path.exists(b) and os.path.normcase(b) not in srcs: raise RuntimeError("Đã có file "+os.path.basename(b))
    tmp=[(a,a+"."+uuid.uuid4().hex,b) for a,b in pairs]
    for a,t,_ in tmp: os.rename(a,t)
    for _,t,b in tmp: os.rename(t,b)
class Page(QWidget):
    def __init__(s):
        super().__init__(); s.files=[]; s.last=[]; V=QVBoxLayout(s); t=QLabel("Đổi tên"); t.setObjectName("title"); V.addWidget(t)
        V.addWidget(QLabel("Đổi tên hàng loạt trực tiếp trên file gốc, theo thứ tự 1, 2 … 10."))
        h=QHBoxLayout(); V.addLayout(h)
        s.prefix=QLineEdit("clip_"); s.start=spin(0,99999,1); s.digits=spin(1,6,2)
        for w in (button("Thêm video",s.add),button("Thêm thư mục",s.add_dir),button("Xóa danh sách",lambda:(s.files.clear(),s.show_())),QLabel("Tiền tố"),s.prefix,QLabel("Bắt đầu từ"),s.start,QLabel("Số chữ số"),s.digits): h.addWidget(w)
        s.table=QTableWidget(0,2); s.table.setHorizontalHeaderLabels(["Tên cũ","Tên mới"]); s.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); V.addWidget(s.table)
        h=QHBoxLayout(); V.addLayout(h); h.addWidget(button("Mở thư mục xuất",s.open_dir)); h.addStretch(); h.addWidget(button("Hoàn tác",s.undo)); b=button("Đổi tên ngay",s.go); b.setObjectName("primary"); h.addWidget(b)
        s.prefix.textChanged.connect(s.show_); s.start.valueChanged.connect(s.show_); s.digits.valueChanged.connect(s.show_)
    def add(s,paths=None):
        paths=paths or QFileDialog.getOpenFileNames(s,"Chọn video","","Video (*.mp4 *.mov *.mkv *.webm)")[0]
        s.files+=[p for p in paths if p not in s.files]; s.show_()
    def add_dir(s):
        d=QFileDialog.getExistingDirectory(s)
        if d: s.add([os.path.join(d,f) for f in sorted(os.listdir(d),key=natural) if f.lower().endswith(EXT)] or [])
    def open_dir(s):
        if not s.files: return QMessageBox.information(s,"Chưa có video","Thêm video trước đã.")
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(s.files[0])))
    def pairs(s):
        pre=re.sub(r'[\\/:*?"<>|]','',s.prefix.text())
        return [(p,os.path.join(os.path.dirname(p),f"{pre}{s.start.value()+k:0{s.digits.value()}d}{os.path.splitext(p)[1]}")) for k,p in enumerate(s.files)]
    def show_(s,*_):
        s.table.setRowCount(len(s.files))
        for k,(a,b) in enumerate(s.pairs()):
            s.table.setItem(k,0,QTableWidgetItem(os.path.basename(a))); s.table.setItem(k,1,QTableWidgetItem(os.path.basename(b)))
    def go(s):
        p=s.pairs()
        if not p or QMessageBox.question(s,"Đổi tên",f"Đổi tên {len(p)} file gốc?")!=QMessageBox.Yes: return
        try: move(p); s.last=p; s.files=[b for _,b in p]; s.show_()
        except Exception as e: QMessageBox.warning(s,"Lỗi",str(e))
    def undo(s):
        if not s.last: return
        try: move([(b,a) for a,b in s.last]); s.files=[a for a,_ in s.last]; s.last=[]; s.show_()
        except Exception as e: QMessageBox.warning(s,"Lỗi",str(e))
