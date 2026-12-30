"""Local pairing. Only the desktop can enable the listener and issue one-time codes."""

import ipaddress, socket, secrets, time, threading, uvicorn, hashlib, datetime, json
from fastapi.responses import Response, JSONResponse
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.x509.oid import NameOID


def certificate(home, host):
    root = home / "mobile-root.cer"
    crt = home / "mobile.crt"
    key = home / "mobile.key"
    now = datetime.datetime.now(datetime.timezone.utc)
    address = ipaddress.ip_address(host)
    try:
        cert = x509.load_pem_x509_certificate(crt.read_bytes())
        if (
            not root.is_file()
            or not key.is_file()
            or address
            not in cert.extensions.get_extension_for_class(
                x509.SubjectAlternativeName
            ).value.get_values_for_type(x509.IPAddress)
            or cert.not_valid_after_utc < now + datetime.timedelta(days=1)
        ):
            raise ValueError()
    except (OSError, ValueError):
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Malek LAN")])
        private = ec.generate_private_key(ec.SECP256R1())
        # A dedicated, single-use issuer. Never persist the issuer private key.
        issuer = ec.generate_private_key(ec.SECP256R1())
        ca = x509.Name(
            [x509.NameAttribute(NameOID.COMMON_NAME, "Malek local " + secrets.token_hex(6))]
        )
        anchor = (
            x509.CertificateBuilder()
            .subject_name(ca)
            .issuer_name(ca)
            .public_key(issuer.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=181))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
            .add_extension(
                x509.KeyUsage(False, False, False, False, False, True, True, False, False), True
            )
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(issuer.public_key()), False)
            .sign(issuer, hashes.SHA256())
        )
        root.write_bytes(anchor.public_bytes(serialization.Encoding.DER))
        cert = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(ca)
            .public_key(private.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=2))
            .not_valid_after(now + datetime.timedelta(days=180))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(address)]), False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(issuer.public_key()), False
            )
            .sign(issuer, hashes.SHA256())
        )
        key.write_bytes(
            private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        crt.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return dict(ssl_certfile=str(crt), ssl_keyfile=str(key)), x509.load_der_x509_certificate(
        root.read_bytes()
    ).fingerprint(hashes.SHA256()).hex(":").upper()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Pairing:
    def __init__(self, home):
        self.home = home
        self.lock = threading.RLock()
        self.server = None
        self.expires = 0
        self.origin = ""
        self.fingerprint = ""
        self.devices = {}
        self.ticket = ""
        self.latest = None
        self.counter = 0
        self.pin = ""
        self.request = None
        self.failures = 0
        self.deadline = 0
        self.role = "viewer"
        self.remember = False
        self.path = home / "devices.json"
        if self.path.is_file():
            self.devices = {
                k: v
                for k, v in json.loads(self.path.read_text()).items()
                if v["until"] > time.time()
            }

    def persist(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({k: v for k, v in self.devices.items() if v["remember"]}))
        tmp.replace(self.path)

    def stop(self, forget=True):
        with self.lock:
            self.expires = 0
            self.origin = ""
            self.ticket = ""
            self.latest = None
            self.request = None
            self.pin = ""
            if forget:
                self.devices.clear()
                self.persist()
            if self.server:
                self.server.should_exit = True
            self.server = None

    def status(self):
        with self.lock:
            left = max(0, int(self.expires - time.time()))
            rows = [
                dict(id=v["id"], name=v["name"], role=v["role"], trusted=v["remember"])
                for v in self.devices.values()
                if v["until"] > time.time()
            ]
            ttl = max(0, int(self.deadline - time.time())) if self.ticket else 0
            pending = None
            if (
                self.request
                and not self.request["approved"]
                and self.request["until"] > time.time()
            ):
                pending = {k: self.request[k] for k in ("id", "name", "match")}
            return dict(
                code=self.pin if ttl and not self.request else "",
                ticketSeconds=ttl,
                requested=pending,
                role=self.role,
                active=bool(left),
                connected=bool(left and rows),
                seconds=left,
                devices=rows,
                fingerprint=self.fingerprint,
                origin=self.origin,
            )

    def revoke(self, id):
        with self.lock:
            self.devices = {k: v for k, v in self.devices.items() if v["id"] != id}
            self.persist()
        return self.status()

    def start(self, app, test=False, options=None):
        b = options or {}
        with self.lock:
            if b.get("renew"):
                self.devices.clear()
                self.persist()
                self.ticket = ""
                self.request = None
            if not self.server or time.time() >= self.expires:
                self.stop(False)
                host = "127.0.0.1" if test else None
                if not test:
                    try:
                        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                            probe.connect(("192.0.2.1", 80))
                            host = probe.getsockname()[0]
                    except OSError:
                        pass
                    try:
                        ips = socket.gethostbyname_ex(socket.gethostname())[2]
                    except OSError:
                        ips = []
                    host = next(
                        (
                            ip
                            for ip in [host] + ips
                            if ip
                            and ipaddress.ip_address(ip).is_private
                            and not ip.startswith(("127.", "169.254."))
                        ),
                        None,
                    )
                if not host:
                    return JSONResponse({"detail": "وصّل الكمبيوتر بشبكة محلية الأول"}, 400)
                tls = not test or b.get("tls")
                opts, self.fingerprint = certificate(self.home, host) if tls else ({}, "")
                sock = socket.socket()
                try:
                    sock.bind((host, 0 if test else 18655))
                    sock.listen(64)  # Queue first QR scan until the ASGI thread is ready.
                except OSError:
                    sock.close()
                    return JSONResponse({"detail": "منفذ الموبايل مش متاح. راجع الشبكة."}, 400)
                self.origin = (
                    ("https://" if tls else "http://") + host + ":" + str(sock.getsockname()[1])
                )
                self.server = uvicorn.Server(
                    uvicorn.Config(
                        app, log_level="warning", access_log=False, lifespan="off", **opts
                    )
                )
                server = self.server
                threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True).start()

                def expire():
                    with self.lock:
                        if self.server is not server:
                            return
                        wait = self.expires - time.time()
                        if wait <= 0:
                            self.stop(False)
                            return
                        timer = threading.Timer(wait + 0.1, expire)
                        timer.daemon = True
                        timer.start()

                self.expires = time.time() + 1800
                expire()
            self.ticket = secrets.token_urlsafe(32)
            self.pin = f"{secrets.randbelow(1000000):06d}"
            self.request = None
            self.failures = 0
            self.deadline = time.time() + 180
            self.role = b.get("role") if b.get("role") in ("manager", "seller") else "viewer"
            self.remember = bool(b.get("remember"))
            self.expires = max(self.expires, time.time() + (43200 if self.remember else 1800))
            return dict(link=self.origin + "/#pair=" + self.ticket, **self.status())

    def role_for(self, req):
        if time.time() > self.expires or req.headers.get("host") != self.origin.split("://")[-1]:
            return None
        row = self.devices.get(digest(req.cookies.get("mobile", "")))
        return row["role"] if row and row["until"] > time.time() else None

    def decision(self, b):
        with self.lock:
            if (
                not self.request
                or self.request["id"] != b.get("decision")
                or self.request["until"] <= time.time()
            ):
                return JSONResponse({"detail": "طلب الربط انتهى، اعمل كود جديد"}, 409)
            if b.get("allow") is True:
                self.request["approved"] = True
            else:
                self.request = None
            return self.status()

    def connect(self, data, req):
        now = time.time()

        def error(text):
            return JSONResponse({"detail": text}, 403)

        with self.lock:
            poll = data.get("poll")
            if poll:
                if (
                    not self.request
                    or self.request["until"] < now
                    or digest(str(poll)) != self.request["secret"]
                ):
                    return error("الطلب انتهى أو اترفض. اطلب كود جديد من الكمبيوتر.")
                if not self.request["approved"]:
                    return JSONResponse({"match": self.request["match"]})
                agent = self.request["agent"]
                self.request = None
                token = secrets.token_urlsafe(32)
                age = 30 * 86400 if self.remember else 1800
                name = self.device_name(agent)
                self.devices[digest(token)] = dict(
                    name=name,
                    role=self.role,
                    id=secrets.token_hex(8),
                    remember=self.remember,
                    until=now + age,
                )
                self.persist()
                response = JSONResponse({"paired": True, "role": self.role})
                response.set_cookie(
                    "mobile",
                    token,
                    httponly=True,
                    secure=self.origin.startswith("https:"),
                    samesite="strict",
                    max_age=age,
                    path="/",
                )
                return response
            if not self.ticket or now > self.deadline:
                if self.role_for(req):
                    return JSONResponse({"paired": True})
                return error("الكود اتستخدم أو انتهى. اختار كود جديد من الكمبيوتر.")
            provided = str(data.get("ticket") or data.get("code") or "").translate(
                str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
            )
            expected = self.ticket if data.get("ticket") else self.pin
            if not provided.isascii() or not secrets.compare_digest(expected, provided):
                self.failures += 1
                if self.failures >= 5:
                    self.ticket = ""
                return error(
                    "راجع الكود المكوّن من ٦ أرقام."
                    if self.ticket
                    else "محاولات كتير، اعمل كود جديد."
                )
            self.ticket = ""
            agent = req.headers.get("user-agent", "")
            secret = secrets.token_urlsafe(32)
            self.request = dict(
                id=secrets.token_hex(10),
                name=self.device_name(agent),
                agent=agent,
                secret=digest(secret),
                until=now + 120,
                approved=False,
                match=f"{secrets.randbelow(10000):04d}",
            )
            return JSONResponse({"poll": secret, "match": self.request["match"]})

    @staticmethod
    def device_name(agent):
        return next(
            (w for w in ("iPhone", "Android", "iPad", "Windows", "Linux") if w in agent), "متصفح"
        )

    async def handle(self, req, call):
        if time.time() > self.expires or req.headers.get("host") != self.origin.split("://")[-1]:
            return Response(status_code=403)
        if req.method == "POST" and req.headers.get("origin") != self.origin:
            return Response(status_code=403)
        path = req.url.path
        if path == "/api/pair" and req.method == "POST":
            return self.connect(await req.json(), req)
        if path.startswith("/api/"):
            role = self.role_for(req)
            if not role:
                return JSONResponse(
                    {"detail": "افتح الربط من الكمبيوتر واكتب الكود هنا.", "reason": "pair"}, 403
                )
            common = ("info", "search", "version", "related", "sync3", "field-scope")
            extended = (
                "change",
                "chat",
                "pages",
                "field-photo",
                "archive",
                "invoice",
                "prepare",
                "commit",
                "receipt",
                "history",
                "revert",
                "handoff",
            )
            if (
                path.removeprefix("/api/") not in common
                and not (
                    role == "manager"
                    and (
                        path.removeprefix("/api/") in extended or path.startswith("/api/document/")
                    )
                )
                and not (role == "seller" and path == "/api/change")
            ):
                return JSONResponse({"detail": "الصلاحية دي عند المدير بس"}, 403)
            if (
                role != "manager"
                and path == "/api/change"
                and (await req.json()).get("op") != "خصم"
            ):
                return JSONResponse({"detail": "مسموح بخصم كمية فقط"}, 403)
        return await call(req)
