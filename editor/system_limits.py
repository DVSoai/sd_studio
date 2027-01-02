"""Local CPU and free-space rules shared by the editor and Qt host."""
import errno
import os
from pathlib import Path
import shutil


def cpu_budget():
    logical = os.cpu_count() or 2
    mask = 0
    if os.name == "nt" and logical <= 64:
        import ctypes as ct
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        current = ct.c_size_t()
        system = ct.c_size_t()
        kernel.GetCurrentProcess.restype = ct.c_void_p
        if kernel.GetProcessAffinityMask(ct.c_void_p(kernel.GetCurrentProcess()), ct.byref(current), ct.byref(system)):
            mask = current.value
            logical = mask.bit_count() or logical
    reserved = 0 if logical <= 4 else min(2, max(1, logical//10))
    for _ in range(reserved):
        if mask:
            mask ^= 1 << (mask.bit_length()-1)
    return logical, logical-reserved, mask


def configure_encoder(process):
    if os.name != "nt":
        return
    import ctypes as ct
    try:
        logical, _, mask = cpu_budget()
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        handle = ct.c_void_p(int(process._handle))
        kernel.SetPriorityClass(handle, 0x4000 if logical>=8 else 0x20)
        if mask:
            kernel.SetProcessAffinityMask(handle,ct.c_size_t(mask))
    except (OSError, AttributeError, ValueError, TypeError):
        # Scheduling is best effort. The worker may already have finished.
        return


def full_disk(error):
    seen=set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        if isinstance(error,OSError) and (error.errno in (errno.ENOSPC,getattr(errno,"EDQUOT",122))
                                         or getattr(error,"winerror",None) in (112,39)):
            return True
        message=str(error).casefold()
        if any(t in message for t in ("no space left on device","disk full","not enough space",
               "not enough disk space","disk quota exceeded","winerror 112","winerror 39","không đủ dung lượng")):
            return True
        error=getattr(error,"__cause__",None) or getattr(error,"__context__",None)
    return False


def storage_folders(*paths):
    import tempfile
    folders=[]
    for name in (*paths,tempfile.gettempdir()):
        if not name:continue
        path=Path(name).absolute()
        while not path.is_dir() and path.parent!=path:
            path=path.parent
        if path.is_dir() and path not in folders:
            folders.append(path)
    return folders


def ffmpeg_environment():
    # Use an application-owned, writable CUDA cache without changing the
    # global environment or overriding driver options set by the user.
    import tempfile
    env=os.environ.copy()
    if "CUDA_CACHE_PATH" not in env:
        roots=[Path(env.get("LOCALAPPDATA") or Path.home())/"SD Studio"/"cache"/"cuda",
               Path(tempfile.gettempdir())/"SDStudio"/"cuda-cache"]
        for root in roots:
            try:
                root.mkdir(parents=True,exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=root):
                    pass
            except OSError:
                continue
            env["CUDA_CACHE_PATH"]=str(root)
            break
    env.setdefault("CUDA_CACHE_DISABLE","0")
    env.setdefault("CUDA_CACHE_MAXSIZE",str(256*1024**2))
    return env


def space_gate(parent):
    """Marshal a worker's space request to the owning Qt thread."""
    from PySide6.QtCore import QObject, Signal, Qt
    from threading import Event, Lock

    class SpaceGate(QObject):
        requested=Signal(object)

        def __init__(self):
            super().__init__(parent)
            self.requested.connect(self.show,Qt.QueuedConnection)
            self.pending=[]
            self.open=False
            self.lock=Lock()
            self.requests={}

        def ask(self, directory, error, stop):
            # Sibling workers sharing a cancellation token belong to one job.
            # Register before queuing to Qt, including during the nested dialog loop.
            if stop.is_set():
                return False
            key=id(stop)
            with self.lock:
                request=self.requests.get(key)
                first=request is None
                if first:
                    request=(directory,error,stop,Event(),[])
                    self.requests[key]=request
                done,answer=request[-2:]
            if first:
                try:
                    self.requested.emit(request)
                except RuntimeError:
                    self.complete(request)
                    return False
            while not done.wait(.1):
                if stop.is_set():
                    return False
            return bool(answer and answer[0] and not stop.is_set())

        def complete(self, request):
            with self.lock:
                self.requests.pop(id(request[2]),None)
                request[3].set()

        def show(self, request):
            self.pending.append(request)
            if self.open:
                return
            self.open=True
            try:
                while self.pending:
                    current=self.pending.pop(0)
                    directory,error,stop,_,answer=current
                    try:
                        if not stop.is_set():
                            answer.append(prompt_space(parent,directory,error=error,stop=stop))
                    finally:
                        self.complete(current)
            finally:
                self.open=False

    return SpaceGate()


def prompt_space(parent, directory, minimum=0, *, error=None, checkpoint=None, stop=None):
    from PySide6.QtWidgets import QDialog,QDialogButtonBox,QLabel,QVBoxLayout
    from PySide6.QtCore import Qt
    dialog=QDialog(parent)
    dialog.setWindowTitle("Tạm dừng · Hết dung lượng")
    dialog.setWindowModality(Qt.ApplicationModal)
    dialog.resize(540,240)
    layout=QVBoxLayout(dialog)
    title=QLabel("Hãy dọn dung lượng rồi tiếp tục")
    title.setStyleSheet("font-size:18px;font-weight:600")
    layout.addWidget(title)
    note=QLabel(("Ứng dụng giữ các đoạn đã hoàn tất. " if checkpoint else "")+
                "Xóa hoặc chuyển bớt tệp ở ổ chứa thư mục bên dưới, sau đó bấm Tiếp tục. "
                "Nếu vẫn thiếu chỗ, ứng dụng sẽ yêu cầu dọn thêm.")
    note.setWordWrap(True)
    layout.addWidget(note)
    info=QLabel()
    info.setWordWrap(True)
    info.setTextFormat(Qt.PlainText)
    info.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(info)
    buttons=QDialogButtonBox()
    resume=buttons.addButton("Tiếp tục",QDialogButtonBox.AcceptRole)
    buttons.addButton("Dừng tác vụ",QDialogButtonBox.RejectRole)
    layout.addWidget(buttons)
    minimum=max(64*1024**2,minimum)
    def check(*_,proceed=True):
        folders=storage_folders(getattr(error,"filename",None), directory, checkpoint)
        target=storage_folders(directory)[0]
        lines=[]
        enough=bool(folders)
        for folder in folders:
            try:
                free=shutil.disk_usage(folder).free
            except OSError as exc:
                info.setText(str(exc))
                return
            need=minimum if folder==target else 64*1024**2
            lines.append(f"{folder} · còn {free/1024**3:.2f} GB")
            if free<need:
                warning=f"Cần dọn thêm dung lượng (ít nhất {(need+1048575)//1048576} MB trống)."
                info.setText("\n".join([warning, *lines]))
                return
        info.setText("\n".join(lines))
        if enough and proceed:
            dialog.accept()
    check(proceed=False)
    if stop is not None:
        from PySide6.QtCore import QTimer
        timer=QTimer(dialog)
        timer.timeout.connect(lambda: dialog.reject() if stop.is_set() else None)
        timer.start(100)
        note.setText(note.text()+" Bước đang làm có thể phải gọi lại dịch vụ trực tuyến.")
    resume.clicked.connect(check)
    buttons.rejected.connect(dialog.reject)
    try:
        return dialog.exec()==QDialog.Accepted
    finally:
        dialog.deleteLater()
