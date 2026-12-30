"""Validate streams before merging. Conversion requires an explicit Qt confirmation."""
import json
import os
import time
from contextlib import ExitStack
from uuid import uuid4
import subprocess
import tempfile
import threading
from fractions import Fraction
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Qt, QTimer
from PySide6.QtGui import QIcon,QPixmap,QPainter,QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QPlainTextEdit
from PySide6.QtWidgets import (QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar,
                               QTreeWidget, QTreeWidgetItem, QPushButton, QFrame)


def version(path):
    st = path.stat()
    return st.st_size, st.st_mtime_ns


def difference(a, b):
    reasons = []
    for key, label in [('suffix','định dạng tệp'), ('codec','codec hình'), ('size','kích thước hình'),
                       ('fps','tốc độ khung hình'), ('rotation','hướng xoay hình'), ('audio','luồng âm thanh')]:
        if a[key] != b[key]:
            reasons.append('khác ' + label)
    if not reasons and a['signature'] != b['signature']:
        reasons.append('khác cấu hình luồng hình, âm thanh hoặc thời gian')
    return ', '.join(reasons).capitalize()


class EncoderFailure(RuntimeError):
    pass


class AudioPipe:
    def __init__(self):
        import _winapi
        import msvcrt
        self.name = r'\\.\pipe\sd-merge-' + uuid4().hex
        # Outbound, byte-oriented, local clients only. Poll connection so a
        # failed encoder or user cancellation never blocks ConnectNamedPipe.
        self.handle = _winapi.CreateNamedPipe(self.name,2 | _winapi.FILE_FLAG_FIRST_PIPE_INSTANCE,
                                               1 | 8,1,1024*1024,0,0,0)
        self.writer = os.fdopen(msvcrt.open_osfhandle(self.handle,os.O_WRONLY|os.O_BINARY),'wb',0)

    def connected(self):
        import _winapi
        try:
            _winapi.ConnectNamedPipe(self.handle)
        except OSError as exc:
            if exc.winerror==536:  # ERROR_PIPE_LISTENING
                return False
            if exc.winerror!=_winapi.ERROR_PIPE_CONNECTED:
                raise
        _winapi.SetNamedPipeHandleState(self.handle,_winapi.PIPE_WAIT,None,None)
        return True

    def close(self):
        self.writer.close()


class MergeJob(QThread):
    update = Signal(int, int, str)
    confirm = Signal(str)
    stats = Signal(float,float,int,str)

    def __init__(self, parent, tools, files, target):
        super().__init__(parent)
        self.tools, self.files, self.target = tools, files, target
        self.cancel = threading.Event()
        self.decision = threading.Event()
        self.error = ''
        self.success = False
        self.issues = {}
        self.encoder = 'copy'
        self.source_bytes = 0

    def check(self):
        if self.cancel.is_set():
            raise InterruptedError('Đã dừng ghép.')

    def command(self, *args, probe=False, remux=False):
        self.check()
        exe = self.tools / ('ffprobe.exe' if probe else 'ffmpeg.exe')
        common = ['-v','error'] if probe else ['-v','error','-nostdin'] + ([] if remux else ['-xerror'])
        with subprocess.Popen([exe,*common,*args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW) as proc:
            while True:
                try:
                    out, err = proc.communicate(timeout=.25)
                    break
                except subprocess.TimeoutExpired:
                    if self.cancel.is_set():
                        proc.kill()
                        proc.communicate()
                        self.check()
            if proc.returncode:
                raise ValueError(err.decode('utf8','replace')[-500:] or 'Không thể đọc hoặc ghi video.')
        return out

    def probe(self, path):
        data = json.loads(self.command('-show_streams','-show_format','-show_data_hash','sha256',
                                       '-of','json',path,probe=True))
        streams = data['streams']
        v = next((s for s in streams if s['codec_type']=='video' and
                  not s.get('disposition',{}).get('attached_pic')),None)
        if not v:
            raise ValueError('Thiếu hình ảnh trong '+path.name)
        rot = next((x['rotation'] for x in v.get('side_data_list',[]) if 'rotation' in x),0)
        size = (v['width'],v['height'])
        duration = float(data['format'].get('duration') or v.get('duration') or 0)
        if duration <= 0:
            raise ValueError('Không đọc được thời lượng '+path.name)
        rate = v.get('avg_frame_rate')
        if rate in (None,'0/0','0/1'):
            rate = v.get('r_frame_rate')
        fps = Fraction(rate) if rate and rate!='0/0' else Fraction(25)
        keys = ('codec_type','codec_name','profile','pix_fmt','time_base','sample_rate',
                'sample_aspect_ratio','channels','channel_layout','extradata_hash')
        return dict(suffix=path.suffix.lower(), codec=v['codec_name'], size=size, rotation=rot,
                    fps=max(Fraction(1),min(fps,Fraction(240))), duration=duration,
                    audio=any(s['codec_type']=='audio' for s in streams),
                    signature=[tuple(s.get(k) for k in keys) for s in streams])

    def encoders(self, suffix):
        if suffix=='.webm':
            return [('libvpx-vp9',['-crf','18','-b:v','0'])]
        if suffix=='.avi':
            return [('mpeg4',['-q:v','2'])]
        choices = []
        if suffix in ('.mp4','.mov','.mkv','.m4v','.ts','.m2ts','.flv'):
            choices = [
                ('h264_nvenc',['-preset','p4','-rc','vbr','-cq','18','-b:v','0','-pix_fmt','yuv420p','-bf','0']),
                ('h264_qsv',['-preset','faster','-global_quality','18','-look_ahead','0','-pix_fmt','nv12','-bf','0']),
                ('h264_amf',['-quality','balanced','-rc','cqp','-qp_i','18','-qp_p','18','-pix_fmt','yuv420p','-bf','0'])]
        return choices + [('libx264',['-preset','veryfast','-crf','18','-pix_fmt','yuv420p'])]

    def convert(self, out, infos, w, h, fps, audio):
        choices = self.encoders(out.suffix.lower())
        for name,flags in choices:
            self.check()
            options = ['-c:v',name,*flags]
            hardware = name != choices[-1][0]
            if hardware:
                try:
                    # Listing encoders is not enough: e.g. MX350 has no NVENC.
                    self.command('-f','lavfi','-i',f'color=s={w}x{h}:r={fps}',
                                 '-frames:v','3',*options,'-f','null','-')
                except ValueError:
                    continue
            self.encoder = name
            self.update.emit(1,10,'Chuyển mã · '+name)
            try:
                self.stream(out, infos, w, h, fps, audio, options)
                return
            except EncoderFailure:
                self.check()
                if not hardware:
                    raise
                # Only the unfinished file inside our private staging directory.
                out.unlink(missing_ok=True)
                self.update.emit(1,10,f'{name} gặp lỗi, đang đổi bộ mã hóa…')

    def stream(self, out, infos, w, h, fps, audio, options):
        # Video enters stdin, audio enters a local Windows pipe. Each pair of
        # readers inherits just its own write handle. No per-episode media files.
        exe = self.tools/'ffmpeg.exe'
        base = [exe,'-hide_banner','-nostdin','-v','error','-xerror']
        active = []
        with ExitStack() as stack:
            log = stack.enter_context(tempfile.TemporaryFile(dir=out.parent))
            def launch(args, **kw):
                proc = subprocess.Popen([*base,*args],stderr=log,
                    creationflags=subprocess.CREATE_NO_WINDOW,**kw)
                active.append(proc)
                return proc

            def failure(error):
                log.seek(max(0,log.tell()-600))
                return error(log.read().decode('utf8','replace') or 'Lỗi chuyển mã video.')

            raw = ['-thread_queue_size','4','-probesize','32','-analyzeduration','0']
            args = [*raw,'-f','rawvideo','-pixel_format','yuv420p','-video_size',f'{w}x{h}',
                    '-framerate',str(fps),'-i','pipe:0']
            if audio:
                pipe = AudioPipe()
                stack.callback(pipe.close)
                args += [*raw,'-f','s16le','-ar','48000','-ac','2','-i',pipe.name]
                codec = {'.webm':'libopus','.avi':'libmp3lame'}.get(out.suffix.lower(),'aac')
                args += ['-c:a',codec,'-b:a','192k']
            encoder = launch([*args,*options,'-progress','pipe:1','-nostats',out],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            def read_progress():
                total=sum(info['duration'] for info in infos)
                fields={}
                for line in encoder.stdout:
                    key,_,value=line.decode('ascii','ignore').strip().partition('=')
                    fields[key]=value
                    if key=='progress':
                        try:
                            self.stats.emit(max(0,int(fields['out_time_us']))/1e6,total,
                                            int(fields['total_size']),fields.get('speed','').strip())
                        except (KeyError,ValueError):
                            continue
            monitor=threading.Thread(target=read_progress,daemon=True)
            monitor.start()
            completed = 0
            try:
                for i,(path,info) in enumerate(zip(self.files,infos)):
                    self.check()
                    self.update.emit(1,10+int(78*i/len(infos)),
                        f'Chuyển mã tập {i+1}/{len(infos)} · {self.encoder}')
                    frames = max(1,round(info['duration']*float(fps)))
                    vf = (f'setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease:'
                          f'force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,'
                          f'fps={fps},format=yuv420p,tpad=stop_mode=clone:stop=-1')
                    video = launch(['-threads','3','-filter_threads','2','-i',path,'-map','0:V:0',
                                    '-vf',vf,'-frames:v',str(frames),'-threads:v','1',
                                    '-f','rawvideo','pipe:1'],stdout=encoder.stdin)
                    if audio:
                        if i==0:
                            deadline = time.monotonic()+30
                            while not pipe.connected():
                                self.check()
                                if encoder.poll() is not None:
                                    raise failure(EncoderFailure)
                                if video.poll() not in (None,0) or time.monotonic()>deadline:
                                    raise failure(ValueError)
                                time.sleep(.02)
                        samples = round((completed+frames)*48000/fps)-round(completed*48000/fps)
                        src = ['-i',path] if info['audio'] else ['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
                        launch([*src,'-map','0:a:0','-af',
                                f'asetpts=PTS-STARTPTS,aresample=48000,apad,atrim=end_sample={samples}',
                                '-ac','2','-f','s16le','pipe:1'],stdout=pipe.writer)
                    while len(active)>1:
                        self.check()
                        if encoder.poll() is not None:
                            raise failure(EncoderFailure)
                        for reader in active[1:]:
                            if reader.poll() is not None:
                                if reader.returncode:
                                    raise failure(ValueError)
                                active.remove(reader)
                        self.cancel.wait(.03)
                    completed += frames
                encoder.stdin.close()
                if audio:
                    pipe.close()
                while encoder.poll() is None:
                    self.check()
                    self.cancel.wait(.05)
                if encoder.returncode:
                    raise failure(EncoderFailure)
            finally:
                for proc in active:
                    if proc.poll() is None:
                        proc.kill()
                    proc.wait()
                encoder.stdin.close()
                monitor.join()
                encoder.stdout.close()

    def run(self):
        try:
            self.merge()
            self.success = True
        except Exception as exc:
            self.error = str(exc) or 'Không ghép được video.'

    def merge(self):
        paths, target = self.files, self.target
        versions = [version(p) for p in paths]
        self.source_bytes = sum(size for size,_ in versions)
        infos = []
        for i,path in enumerate(paths):
            info = self.probe(path)
            infos.append(info)
            reason = difference(infos[0],info)
            if reason:
                self.issues[i] = reason
            self.update.emit(0,i,reason or 'Sẵn sàng')
        first = infos[0]
        w,h = first['size']
        if first['rotation'] % 180:
            w,h = h,w
        w,h = w+w%2,h+h%2
        fps = first['fps']
        audio = any(x['audio'] for x in infos)
        suffix = target.suffix.lower()
        if self.issues:
            self.confirm.emit(f'{len(self.issues)} tập cần chuyển mã để ghép tiếp\n'
                              f'Đầu ra {suffix[1:].upper()} · {w} × {h} · {round(float(fps),2):g} fps. '
                              'Hình và âm thanh chính sẽ được mã hóa lại. Chất lượng và dung lượng có thể thay đổi. Các tập gốc được giữ nguyên.')
            self.decision.wait()
            self.check()
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            stage = Path(temp)
            out = stage/('merged'+suffix)
            if self.issues:
                self.convert(out,infos,w,h,fps,audio)
            else:
                self.update.emit(1,76,'Ghép nguyên bản…')
                manifest = stage/'list.txt'
                manifest.write_text(''.join("file '"+p.as_posix().replace("'","'\\''")+"'\n" for p in paths),encoding='utf8')
                self.command('-f','concat','-safe','0','-i',manifest,'-map','0','-c','copy',out,remux=True)
            self.update.emit(2,90,'Đang kiểm tra hình ảnh và âm thanh…')
            result = self.probe(out)
            expected = sum(i['duration'] for i in infos)
            if (result['audio'] != audio or abs(result['duration']-expected)>max(.5,len(paths)*.05)
                    or (self.issues and result['size']!=(w,h))):
                raise ValueError('Hình, âm thanh hoặc thời lượng tệp ghép không khớp với nguồn.')
            # Stream-copy jobs retain the video bitstream. Check packet integrity
            # and decode audio there, and fully decode newly encoded jobs.
            verify = [] if self.issues else ['-c:v','copy']
            self.command('-i',out,'-map','0:V:0','-map','0:a?',*verify,'-f','null','-')
            if versions != [version(p) for p in paths]:
                raise ValueError('Tập nguồn đang thay đổi. Hãy chờ tải xong rồi ghép lại.')
            self.check()
            if target.exists():
                raise FileExistsError('Tên tệp ghép đã tồn tại.')
            out.rename(target)


# Shelf symbols from the supplied library_icons assets.
SHAPES = {'merge': '<path d="m9 14 6-6M7 16l-1 1a4 4 0 0 1-6-6l5-5a4 4 0 0 1 6 0m2 2 1-1a4 4 0 0 1 6 6l-5 5a4 4 0 0 1-6 0" transform="translate(2 0)"/>', 'layers': '<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>', 'folder': '<path d="M3 7V5a2 2 0 0 1 2-2h5l3 3h6a2 2 0 0 1 2 2v11H3z"/>', 'video': '<path d="m7 3 15 9-15 9z"/>', 'list': '<path d="M8 5h13M8 12h13M8 19h13M3 5h1M3 12h1M3 19h1"/>', 'check': '<circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/>', 'arrow_up': '<path d="M12 19V5m-6 6 6-6 6 6"/>', 'arrow_down': '<path d="M12 5v14m-6-6 6 6 6-6"/>'}

SHAPES.update({
    'grid':'<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>',
    'clock':'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
    'camera':'<rect x="2" y="5" width="14" height="14" rx="2"/><path d="m16 10 6-4v12l-6-4"/>',
    'cc':'<rect x="1" y="4" width="22" height="16" rx="2"/><path d="M10 9H6v6h4m8-6h-4v6h4"/>',
    'left':'<path d="m15 5-7 7 7 7"/>','right':'<path d="m9 5 7 7-7 7"/>',
    'upload':'<path d="M12 16V3m-6 6 6-6 6 6M3 15v6h18v-6"/>',
    'close':'<path d="m5 5 14 14M5 19 19 5"/>',
    'file':'<path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8M8 17h5"/>',
})

def shelf_icon(name, size=16, color='#cbd5e1'):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{SHAPES[name]}</svg>'
    pm = QPixmap(size*2,size*2)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


def clock(seconds):
    h,s=divmod(int(seconds),3600)
    return f'{h:02}:{s//60:02}:{s%60:02}'


def amount(n):
    return f'{n/1048576:.1f} MB' if n>=1048576 else f'{n/1024:.1f} KB'


class MergeProgress(QDialog):
    def __init__(self, parent, files, dest):
        super().__init__(parent)
        self.setWindowTitle('Ghép tập · SD Studio')
        self.setWindowModality(Qt.WindowModal)
        self.resize(740,700)
        self.setStyleSheet("""
            QDialog{background:#0e131d}
            QLabel,QPushButton,QTreeWidget{color:#e4edff;font:12px 'Segoe UI'}
            QFrame#card{background:#141c2b;border:1px solid #273348;border-radius:12px}
            QTreeWidget,QPlainTextEdit{background:#121a27;color:#e3edff;border:1px solid #263348;border-radius:9px}
            QTreeWidget::item{height:28px;border-bottom:1px solid #212b39;padding-left:6px}
            QHeaderView::section{background:#172030;color:#b3c1d8;padding:0 9px;border:0;font:600 11px 'Segoe UI'}
            QPlainTextEdit{background:#0a1019;color:#9baac3;padding:7px;font:11px 'Segoe UI'}
            QPushButton{background:#223047;border:1px solid #40506b;border-radius:8px;padding:0 14px;height:34px}
            QPushButton:hover{border-color:#898cff}
            QPushButton#primary{background:#5754ec;color:white;font-weight:bold;border-color:#8684ff}
            QPushButton#play{background:#09a580;font-weight:bold;border-color:#48ddba}
            QProgressBar{border:0;background:#202b3d;border-radius:5px}
            QProgressBar::chunk{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #6366ed,stop:1 #38bdf8);border-radius:5px}
        """)
        self.job = MergeJob(self,parent.release/'HongguoBridge',files,dest)
        self.prefix=f'{len(files)} tập  ·  {dest.suffix[1:].upper()}  ·  '
        root=QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(0)
        layout=QVBoxLayout()
        root.addLayout(layout,1)
        layout.setContentsMargins(22,20,22,12)
        layout.setSpacing(11)

        def panel(container, cls, margins, stretch=0):
            frame=QFrame(objectName='card')
            container.addWidget(frame,stretch)
            box=cls(frame)
            box.setContentsMargins(*margins)
            box.setSpacing(5)
            return frame,box

        def label(box,text='',style='',stretch=0):
            l=QLabel(text)
            l.setTextFormat(Qt.PlainText)
            if style:
                l.setStyleSheet(style)
            box.addWidget(l,stretch)
            return l

        small='font:700 10px "Segoe UI";letter-spacing:1px'
        self.header,top=panel(layout,QHBoxLayout,(16,12,16,12),1)
        self.header.setMinimumHeight(95)
        logo=label(top,style='border:1px solid #485078;border-radius:12px')
        logo.setAlignment(Qt.AlignCenter)
        logo.setFixedSize(46,46)
        logo.setPixmap(shelf_icon('merge',22,'#a5b4fc').pixmap(22,22))
        top.setSpacing(12)
        copy=QVBoxLayout()
        top.addLayout(copy,1)
        label(copy,'SD STUDIO  /  GHÉP TẬP',small)
        self.title=label(copy,style='font:700 20px "Segoe UI"')
        self.subtitle=label(copy)
        self.percent=label(top)
        steps=QHBoxLayout()
        steps.setSpacing(8)
        layout.addLayout(steps,1)
        self.steps=[]
        for name in ('Kiểm tra nguồn','Ghép video','Kiểm tra kết quả'):
            frame,box=panel(steps,QHBoxLayout,(11,6,15,6),1)
            frame.setMinimumHeight(54)
            marker=label(box,style='font:bold 14px "Segoe UI"',stretch=1)
            label(box,name,'font-weight:600')
            self.steps.append((frame,marker))
        self.bar=QProgressBar(textVisible=False)
        self.bar.setFixedHeight(10)
        self.bar.setValue(0)
        layout.addWidget(self.bar)
        row=QHBoxLayout()
        layout.addLayout(row)
        self.detail=label(row,stretch=1)
        self.detail.setMinimumHeight(24)
        self.elapsed=label(row,'00:00:00')
        self.size=label(layout,self.prefix+'Nguồn '+amount(self.job.source_bytes))
        self.size.setMinimumHeight(24)
        self.table=QTreeWidget()
        self.table.setHeaderLabels(['Tập nguồn','Trạng thái'])
        self.table.setRootIsDecorated(False)
        self.table.setColumnWidth(0,345)
        self.table.header().setFixedHeight(34)
        self.table.setUniformRowHeights(True)
        self.table.setFixedHeight(min(187,37+30*len(files)))
        for i,p in enumerate(files,1):
            item=QTreeWidgetItem(self.table,[f'{i:02}  {p.name}','Chờ kiểm tra'])
            item.setToolTip(0,str(p))
        layout.addWidget(self.table)
        self.box,box=panel(layout,QVBoxLayout,(12,10,12,10))
        self.box.setStyleSheet('QFrame#card{background:#282218;border:1px solid #806527} QLabel{color:#ffe29c}')
        self.warning=label(box,style='font-weight:bold;font-size:13px')
        self.message=label(box)
        self.message.setWordWrap(True)
        self.go=QPushButton('Chuyển mã và ghép tiếp',objectName='primary')
        box.addWidget(self.go,0,Qt.AlignRight)
        self.box.setMinimumHeight(126)
        self.box.hide()
        frame,path=panel(layout,QVBoxLayout,(12,8,12,8),1)
        frame.setMinimumHeight(58)
        label(path,'TỆP KẾT QUẢ',small)
        label(path,str(dest)).setWordWrap(True)
        self.toggle=QPushButton(shelf_icon('list'),'Chi tiết')
        self.toggle.setStyleSheet('border:none;background:transparent;padding:0;height:25px')
        self.toggle.setCheckable(True)
        layout.addWidget(self.toggle,0,Qt.AlignLeft)
        self.log=QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(500)
        self.log.setFixedHeight(104)
        self.log.hide()
        layout.addWidget(self.log)
        self.toggle.toggled.connect(self.details)
        footer,buttons=panel(root,QHBoxLayout,(20,12,20,12))
        footer.setStyleSheet('QFrame#card{border-radius:0;border:none;border-top:1px solid #273348}')
        buttons.setSpacing(8)
        buttons.addStretch()
        self.results=[]
        for icon,name,style,action in [
            ('folder','Mở thư mục','',lambda:parent.open_path(dest.parent)),
            ('video','Phát video','play',lambda:parent.open_path(dest)),
            ('layers','Tạo dự án','primary',self.create_project)]:
            b=QPushButton(shelf_icon(icon,15,'#ffffff'),name,objectName=style)
            b.clicked.connect(action)
            buttons.addWidget(b)
            b.hide()
            self.results.append(b)
        self.stop=QPushButton('Dừng ghép')
        self.stop.setStyleSheet('background:#30202b;color:#ffa4ab;border-color:#894653')
        buttons.addWidget(self.stop)
        self.job.update.connect(self.show_step)
        self.job.stats.connect(self.stats)
        self.job.confirm.connect(self.ask)
        self.job.finished.connect(self.complete)
        self.stop.clicked.connect(self.reject)
        self.go.clicked.connect(self.resume)
        self.start_time=time.monotonic()
        self.timer=QTimer(self,interval=500)
        self.timer.timeout.connect(lambda:self.elapsed.setText(clock(time.monotonic()-self.start_time)))
        self.timer.start()
        self.show_step(0,-1,f'Đang kiểm tra {len(files)} tập nguồn…')
        self.finished.connect(self.deleteLater)
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def create_project(self):
        parent=self.parent()
        dest=self.job.target
        self.accept()
        parent.create([dest])

    def details(self,checked):
        self.log.setVisible(checked)
        self.toggle.setText('Ẩn chi tiết' if checked else 'Chi tiết')
        if not checked:
            self.resize(self.width(),700)

    def shutdown(self):
        self.job.cancel.set()
        self.job.decision.set()
        self.job.wait()

    def phase(self,n,title,hint,percent):
        self.title.setText(title)
        self.subtitle.setText(hint)
        self.percent.setStyleSheet('font:700 28px "Segoe UI";color:'+('#34d399' if n==3 else '#e3edff'))
        self.percent.setText(percent)
        for i,(frame,marker) in enumerate(self.steps):
            if i<n:
                marker.setPixmap(shelf_icon('check',18,'#34d399').pixmap(18,18))
                frame.setStyleSheet('QFrame#card{border-color:#34d399;background:#0e2627}')
            else:
                marker.setText(f'{i+1:02}')
                frame.setStyleSheet('QFrame#card{border-color:#898cff;background:#1d2140}' if i==n else '')

    def show_step(self,phase,value,text):
        self.log.appendPlainText(f'Đã kiểm tra tập {value+1} · {self.job.files[value].name} · {text}'
                                 if phase==0 and value>=0 else text)
        if phase==0:
            self.phase(0,'Đang kiểm tra nguồn','Kiểm tra định dạng hình và âm thanh.','0%')
            if value>=0:
                self.size.setText(self.prefix+'Nguồn '+amount(self.job.source_bytes))
                item=self.table.topLevelItem(value)
                item.setText(1,text)
                item.setToolTip(1,text)
                item.setForeground(1,QColor('#efbb63' if value in self.job.issues else '#6cd4bc'))
                self.table.scrollToItem(item)
            self.detail.setText(f'Đã kiểm tra {value+1}/{self.table.topLevelItemCount()} tập')
        elif phase==1:
            self.phase(1,'Đang chuyển mã và ghép' if self.job.issues else 'Đang ghép video',
                       'Ghi trực tiếp ra một tệp kết quả.',self.percent.text() if self.bar.value()>0 else '0%')
            if self.bar.value()<=0:
                self.detail.setText(text)
        else:
            self.phase(2,'Đang kiểm tra kết quả',text,'99%')
            self.bar.setValue(99)
            self.detail.setText(text)

    def stats(self,secs,total,size,speed):
        value=min(99,round(100*secs/total))
        self.bar.setValue(value)
        self.percent.setText(f'{value}%')
        self.size.setText(self.prefix+'Đã ghi '+amount(size))
        self.detail.setText(f'{clock(secs)} / {clock(total)}  ·  Chuyển mã và ghép  ·  {speed}')

    def ask(self,text):
        if self.job.cancel.is_set():
            return
        self.phase(0,'Có tập không tương thích','Cần bạn xác nhận trước khi chuyển mã.','Chờ')
        warning,_,message=text.partition('\n')
        self.warning.setText(warning)
        self.message.setText(message)
        self.detail.setText('Chờ xác nhận chuyển mã · chưa ghi tệp kết quả')
        self.log.appendPlainText(self.detail.text())
        self.box.show()
        if len(self.job.files)<=5:
            self.table.scrollToTop()
        else:
            self.table.scrollToItem(self.table.topLevelItem(next(iter(self.job.issues))))

    def resume(self):
        self.box.hide()
        self.job.decision.set()

    def reject(self):
        if self.job.isRunning():
            self.job.cancel.set()
            self.job.decision.set()
            self.box.hide()
            self.stop.setEnabled(False)
            self.detail.setText('Đang dừng ghép…')
        else:
            super().reject()

    def complete(self):
        self.timer.stop()
        self.elapsed.setText(clock(time.monotonic()-self.start_time))
        if self.job.success:
            self.bar.setValue(100)
            self.phase(3,'Ghép video hoàn tất','Tệp kết quả đã được kiểm tra và sẵn sàng sử dụng.','100%')
            self.detail.setText('Đã ghép %d tập · '%len(self.job.files)+('Chuyển mã và ghép' if self.job.issues else 'Ghép nguyên bản'))
            if self.job.target.is_file():
                self.size.setText(self.prefix+'Đã ghi '+amount(self.job.target.stat().st_size))
            for i in range(self.table.topLevelItemCount()):
                item=self.table.topLevelItem(i)
                item.setText(1,'Hoàn tất')
                item.setForeground(1,QColor('#34d399'))
            for b in self.results:
                b.show()
            self.log.appendPlainText('Video đã ghép sẵn sàng.')
        else:
            self.title.setText('Đã dừng ghép')
            self.detail.setWordWrap(True)
            self.detail.setText(self.job.error)
            self.log.appendPlainText(self.job.error)
        self.stop.setStyleSheet('')
        self.stop.setEnabled(True)
        self.stop.setText('Đóng')
        if self.job.cancel.is_set() and not self.job.success:
            self.reject()
