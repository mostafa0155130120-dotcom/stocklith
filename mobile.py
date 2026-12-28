"""A temporary, user-started Wi-Fi session for a single paired browser."""
import ipaddress
import socket
import secrets
import time
import threading
import uvicorn
from fastapi.responses import Response,JSONResponse

class Pairing:
    def __init__(self):
        self.server=None
        self.lock=threading.Lock()
        self.expires=0
        self.origin=''
        self.session=''
        self.ticket=''

    def stop(self):
        with self.lock:
            self.expires=0
            self.session=''
            self.ticket=''
            if self.server:self.server.should_exit=True
            self.server=None

    def status(self):
        left=max(0,int(self.expires-time.monotonic()))
        return dict(active=bool(left),connected=bool(left and self.session),seconds=left)

    def start(self,app,test=False):
        self.stop()
        host=next((ip for ip in socket.gethostbyname_ex(socket.gethostname())[2]
                   if ipaddress.ip_address(ip).is_private and not ip.startswith(('127.','169.254.'))),None)
        if test:host='127.0.0.1'
        else:
            try:
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
                    # Ask Windows which adapter owns the default route. No datagram is sent.
                    probe.connect(('192.0.2.1',80))
                    ip=probe.getsockname()[0]
                    if ipaddress.ip_address(ip).is_private and not ip.startswith(('127.','169.254.')):host=ip
            except OSError:pass
        if not host:return JSONResponse({'detail':'وصّل الكمبيوتر بالواي فاي الأول'},400)
        sock=socket.socket()
        try:sock.bind((host,0))
        except OSError:
            sock.close()
            return JSONResponse({'detail':'تعذر فتح الربط، راجع اتصال الشبكة'},400)
        self.origin='http://'+host+':'+str(sock.getsockname()[1])
        self.ticket=secrets.token_urlsafe(32)
        self.expires=time.monotonic()+1800
        self.server=uvicorn.Server(uvicorn.Config(app,log_level='warning',access_log=False,lifespan='off'))
        server=self.server
        threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True).start()
        def expire():
            if server is self.server:self.stop()
        timer=threading.Timer(1800,expire)
        timer.daemon=True
        timer.start()
        return {'link':self.origin+'/#pair='+self.ticket}

    async def handle(self,req,call):
        if time.monotonic()>self.expires or 'http://'+req.headers.get('host','')!=self.origin:
            return Response(status_code=403)
        if req.method=='POST' and req.headers.get('origin')!=self.origin:return Response(status_code=403)
        if req.url.path=='/api/pair' and req.method=='POST':
            data=await req.json()
            with self.lock:
                if not self.ticket or not secrets.compare_digest(self.ticket,str(data.get('ticket',''))):
                    return JSONResponse({'detail':'اعمل كود جديد من الكمبيوتر'},403)
                self.ticket=''
                self.session=secrets.token_urlsafe(32)
                response=JSONResponse(True)
                response.set_cookie('mobile',self.session,httponly=True,samesite='strict',max_age=1800)
                return response
        if req.url.path.startswith('/api/'):
            if not self.session or req.cookies.get('mobile')!=self.session:
                return JSONResponse({'detail':'امسح كود الربط من الكمبيوتر'},403)
            if not req.url.path.startswith('/api/document/') and req.url.path not in ('/api/info','/api/search','/api/change','/api/chat','/api/scan','/api/voice','/api/version','/api/related','/api/pages','/api/archive','/api/visual','/api/invoice','/api/prepare','/api/commit','/api/revert'):
                return JSONResponse({'detail':'الإعدادات من الكمبيوتر بس'},403)
        return await call(req)

