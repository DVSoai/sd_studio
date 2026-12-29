"""Per-Windows-user project key, restricted to the Edit Video importer."""
import os
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QMessageBox
from profile_store import atomic, protect
from ai_api import unprotect
from rnv import project_key


def location():
    return Path(os.environ["LOCALAPPDATA"]) / "SD Studio" / "edit-project.dpapi"


def load_key():
    try:
        with location().open("rb") as stream:
            blob = stream.read(8193)
    except FileNotFoundError:
        return None
    except OSError:
        raise ValueError("Không đọc được khóa .rnc đã lưu. Kiểm tra quyền truy cập.") from None
    try:
        if len(blob) <= 8192:
            key = bytes.fromhex(unprotect(blob))
            if len(key) == 32:
                return key
    except ValueError:
        pass
    raise ValueError("Không mở được khóa .rnc đã lưu. Hãy chọn lại khóa trong Edit Video → Khóa .rnc.")


def save_key(filename):
    if not filename:
        raise ValueError("Chưa chọn tệp khóa.")
    key = project_key(filename)
    blob = protect(key.hex())
    if not blob or unprotect(blob) != key.hex():
        raise ValueError("Windows không thể bảo vệ khóa. Chưa lưu thay đổi.")
    path = location()
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic(path, blob.encode("ascii"))


def forget_key():
    location().unlink(missing_ok=True)


def configure(parent):
    dialog = QMessageBox(parent)
    dialog.setWindowTitle("Khóa .rnc · SD Studio")
    exists = location().is_file()
    dialog.setText("Đã lưu khóa dự án .rnc" if exists else "Chưa lưu khóa dự án .rnc")
    dialog.setInformativeText(
        "Chọn tệp khóa 32 byte hoặc 64 ký tự hex. Windows bảo vệ khóa theo tài khoản hiện tại trên máy này. "
        "Edit Video tự dùng khóa khi mở dự án mã hóa. Hãy giữ tệp khóa gốc để dùng trên máy khác.")
    choose = dialog.addButton("Thay khóa…" if exists else "Chọn tệp khóa…", QMessageBox.ActionRole)
    remove = dialog.addButton("Quên khóa", QMessageBox.DestructiveRole) if exists else None
    dialog.addButton("Đóng", QMessageBox.RejectRole)
    dialog.exec()
    try:
        if dialog.clickedButton() == choose:
            file, _ = QFileDialog.getOpenFileName(parent, "Chọn khóa dự án .rnc", "",
                "Tệp khóa (*.key *.bin *.hex *.txt);;Tất cả (*)")
            if not file:
                return
            save_key(file)
            message = "Đã lưu khóa. SD Studio sẽ kiểm tra khóa khi bạn mở dự án mã hóa."
        elif remove is not None and dialog.clickedButton() == remove:
            if QMessageBox.question(parent, "Quên khóa .rnc", "Xóa khóa đã lưu trên máy này? Tệp khóa gốc vẫn được giữ nguyên.",
                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
            forget_key()
            message = "Đã xóa khóa đã lưu của SD Studio."
        else:
            return
    except (OSError, ValueError) as error:
        QMessageBox.warning(parent, "Khóa .rnc", str(error))
        return
    QMessageBox.information(parent, "Khóa .rnc", message)
