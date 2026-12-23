import os,sys,tempfile,time
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='windows'
from video_page import QApplication,VideoPage,QPushButton,Qt
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as folder:
    os.environ['SD_STUDIO_QT_VIDEO_TEST_STATE']=folder
    page=VideoPage(root/'bin/Release/SD Studio.exe')
    page.loaded_once=True
    page.setAttribute(Qt.WA_DontShowOnScreen)
    page.resize(1360,800)
    page.show()
    app.processEvents()
    button=next(w for w in page.findChildren(QPushButton) if w.text()=='Mạn kịch')
    button.grab().save(str(root/'bin/manju-button.png'))
    print(button.width(),button.fontMetrics().horizontalAdvance(button.text()),button.icon().isNull())
    assert not button.icon().isNull()
    assert button.width()>=button.fontMetrics().horizontalAdvance(button.text())+48
    real=page.request
    pending=[]
    def request(payload,callback,progress=None):
        if payload['action']=='manju-link':
            pending.append((payload,callback,progress))
        else:
            return real(payload,callback,progress)
    page.request=request
    urls=['https://share.hainanyuyue.com/test1','https://share.hainanyuyue.com/test2']
    def wait(check):
        end=time.monotonic()+15
        while not check():
            app.processEvents()
            time.sleep(.01)
            assert time.monotonic()<end
    def begin():
        body='\n'.join(urls)
        real(dict(action='links-validate',text=body),lambda result:page.links_validated(body,result))
        wait(lambda:pending)
        assert len(pending)==1
        q=page.queue_dialog
        assert q.transfer.isVisible() and q.transfer.parallel_label.text()=='1 tải đồng thời'
        assert q.transfer.table.item(0,0).text()=='Video 1'
        return q
    q=begin()
    payload,callback,progress=pending.pop()
    assert payload['url']==urls[0]
    progress(dict(url=urls[0],progress="50% 1MiB/s"))
    app.processEvents()
    q.transfer.grab().save(str(root/'bin/manju-progress.png'))
    callback(dict(ok=True,path='sample.mp4'))
    assert len(pending)==1 and pending[0][0]['url']==urls[1]
    pending.pop()[1](dict(ok=False,error='Thử lỗi'))
    wait(lambda:not page.workers)
    assert not q.running and not q.result_dialog and '1 video vào Kho video · 1 lỗi' in page.status.text(),page.status.text()
    assert not (Path(folder)/'film-queue.json').exists()
    q=begin()
    q.request_stop()
    pending.pop()[1](dict(ok=True,path='sample.mp4'))
    wait(lambda:not page.workers)
    assert not pending and 'Đã dừng' in page.status.text()
    assert page.open_direct_search('http://share.hainanyuyue.com/test')
    wait(lambda:not page.workers)
    assert 'HTTPS' in page.status.text()
    print('PASS Manju sequential, partial failure, stop, HTTPS and button')
