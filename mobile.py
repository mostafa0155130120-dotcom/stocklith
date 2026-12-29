"""Local pairing. Only the desktop can enable the listener and issue one-time codes."""
import ipaddress,socket,secrets,time,threading,uvicorn,hashlib,datetime,json
from fastapi.responses import Response,JSONResponse
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.x509.oid import NameOID

def certificate(home,host):
    crt=home/'mobile.crt'
    key=home/'mobile.key'
    now=datetime.datetime.now(datetime.timezone.utc)
    address=ipaddress.ip_address(host)
    try:
        cert=x509.load_pem_x509_certificate(crt.read_bytes())
        if not key.is_file() or address not in cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress) or cert.not_valid_after_utc<now+datetime.timedelta(days=1):raise ValueError()
    except (OSError,ValueError):
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Malek LAN')])
        private=ec.generate_private_key(ec.SECP256R1())
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(private.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=2))
            .not_valid_after(now+datetime.timedelta(days=180))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(address)]),False)
            .add_extension(x509.BasicConstraints(ca=False,path_length=None),True).sign(private,hashes.SHA256()))
        key.write_bytes(private.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        crt.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return dict(ssl_certfile=str(crt),ssl_keyfile=str(key)),cert.fingerprint(hashes.SHA256()).hex(':').upper()

def digest(value):return hashlib.sha256(value.encode()).hexdigest()
class Pairing:
    def __init__(self,home):
        self.home=home
        self.lock=threading.RLock()
        self.server=None
        self.expires=0
        self.origin=''
        self.fingerprint=''
        self.devices={}
        self.ticket=''
        self.latest=None
        self.counter=0
        self.role='viewer'
        self.remember=False
        self.path=home/'devices.json'
        if self.path.is_file():
            self.devices={k:v for k,v in json.loads(self.path.read_text()).items() if v['until']>time.time()}
    def persist(self):
        self.path.write_text(json.dumps({k:v for k,v in self.devices.items() if v['remember']}))
    def stop(self,forget=True):
        with self.lock:
            self.expires=0
            self.origin=''
            self.ticket=''
            self.latest=None
            if forget:
                self.devices.clear()
                self.persist()
            if self.server:self.server.should_exit=True
            self.server=None
    def status(self):
        with self.lock:
            left=max(0,int(self.expires-time.time()))
            rows=[dict(id=v['id'],name=v['name'],role=v['role'],trusted=v['remember']) for v in self.devices.values() if v['until']>time.time()]
            return dict(active=bool(left),connected=bool(left and rows),seconds=left,devices=rows,fingerprint=self.fingerprint,origin=self.origin)
    def revoke(self,id):
        with self.lock:
            self.devices={k:v for k,v in self.devices.items() if v['id']!=id}
            self.persist()
        return self.status()
    def start(self,app,test=False,options=None):
        b=options or {}
        with self.lock:
            if b.get('renew'):self.stop()
            if not self.server or time.time()>=self.expires:
                self.stop(False)
                host='127.0.0.1' if test else None
                if not test:
                    try:
                        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
                            probe.connect(('192.0.2.1',80))
                            host=probe.getsockname()[0]
                    except OSError:pass
                    try:ips=socket.gethostbyname_ex(socket.gethostname())[2]
                    except OSError:ips=[]
                    host=next((ip for ip in [host]+ips if ip and ipaddress.ip_address(ip).is_private and not ip.startswith(('127.','169.254.'))),None)
                if not host:return JSONResponse({'detail':'وصّل الكمبيوتر بشبكة محلية الأول'},400)
                tls=not test or b.get('tls')
                opts,self.fingerprint=certificate(self.home,host) if tls else ({},'')
                sock=socket.socket()
                try:sock.bind((host,0 if test else 18645))
                except OSError:
                    sock.close()
                    return JSONResponse({'detail':'منفذ الموبايل مش متاح. راجع الشبكة.'},400)
                self.origin=('https://' if tls else 'http://')+host+':'+str(sock.getsockname()[1])
                self.server=uvicorn.Server(uvicorn.Config(app,log_level='warning',access_log=False,lifespan='off',**opts))
                server=self.server
                threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True).start()
                def expire():
                    with self.lock:
                        if self.server is not server:return
                        wait=self.expires-time.time()
                        if wait<=0:self.stop(False);return
                        timer=threading.Timer(wait+.1,expire);timer.daemon=True;timer.start()
                self.expires=time.time()+1800
                expire()
            self.ticket=secrets.token_urlsafe(32)
            self.deadline=time.time()+180
            self.role=b.get('role') if b.get('role') in ('manager','seller') else 'viewer'
            self.remember=bool(b.get('remember'))
            self.expires=max(self.expires,time.time()+(43200 if self.remember else 1800))
            return dict(link=self.origin+'/#pair='+self.ticket,**self.status())
    def role_for(self,req):
        if time.time()>self.expires or req.headers.get('host')!=self.origin.split('://')[-1]:return None
        row=self.devices.get(digest(req.cookies.get('mobile','')))
        return row['role'] if row and row['until']>time.time() else None
    async def handle(self,req,call):
        if time.time()>self.expires or req.headers.get('host')!=self.origin.split('://')[-1]:return Response(status_code=403)
        if req.method=='POST' and req.headers.get('origin')!=self.origin:return Response(status_code=403)
        path=req.url.path
        if path=='/api/pair' and req.method=='POST':
            data=await req.json()
            with self.lock:
                if not str(data.get("ticket","")).isascii() or not self.ticket or time.time()>self.deadline or not secrets.compare_digest(self.ticket,str(data.get('ticket',''))):
                    return JSONResponse({'detail':'الكود اتستخدم أو انتهى. افتح كود جديد.'},403)
                self.ticket=''
                token=secrets.token_urlsafe(32)
                age=30*86400 if self.remember else 1800
                agent=req.headers.get('user-agent','')
                name=next((w for w in ('iPhone','Android','iPad','Windows','Linux') if w in agent),'متصفح')
                self.devices[digest(token)]=dict(name=name,role=self.role,id=secrets.token_hex(8),remember=self.remember,until=time.time()+age)
                self.persist()
                response=JSONResponse(True)
                response.set_cookie('mobile',token,httponly=True,secure=self.origin.startswith('https:'),samesite='strict',max_age=age)
                return response
        if path.startswith('/api/'):
            role=self.role_for(req)
            if not role:return JSONResponse({'detail':'امسح كود الربط من الكمبيوتر'},403)
            common=('info','search','version','related','speak','voice','scan','visual')
            extended=('change','chat','pages','archive','invoice','prepare','commit','revert','handoff')
            if path.removeprefix('/api/') not in common and not (role=='manager' and (path.removeprefix('/api/') in extended or path.startswith('/api/document/'))) and not (role=='seller' and path=='/api/change'):
                return JSONResponse({'detail':'الصلاحية دي عند المدير بس'},403)
            if role!='manager' and path=='/api/change' and (await req.json()).get('op')!='خصم':
                return JSONResponse({'detail':'مسموح بخصم كمية فقط'},403)
        return await call(req)

