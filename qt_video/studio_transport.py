"""Verified Python/Qt transport and bounded, non-sensitive error labels."""
import os
import socket
import ssl
import certifi


def verified_context():
    context=ssl.create_default_context()
    context.load_verify_locations(cafile=certifi.where())
    return context


def configure_tls():
    if os.name=="nt":
        from PySide6.QtNetwork import QSslSocket
        if "schannel" in QSslSocket.availableBackends() and QSslSocket.activeBackend()!="schannel":
            QSslSocket.setActiveBackend("schannel")


def verified_qt_configuration():
    from PySide6.QtNetwork import QSslConfiguration, QSslCertificate, QSslSocket
    config=QSslConfiguration.defaultConfiguration()
    config.setCaCertificates(config.caCertificates()+QSslCertificate.fromPath(certifi.where()))
    config.setPeerVerifyMode(QSslSocket.VerifyPeer)
    return config


def network_diagnostic(error):
    seen=set()
    labels=[]
    while error is not None and id(error) not in seen and len(labels)<4:
        seen.add(id(error))
        name=type(error).__name__
        status=getattr(error,"status_code",None) or getattr(error,"code",None)
        if isinstance(error,ssl.SSLCertVerificationError): label="TLS_VERIFY_FAILED"
        elif isinstance(error,ssl.SSLError): label="TLS_HANDSHAKE_FAILED"
        elif isinstance(error,socket.gaierror): label="DNS_LOOKUP_FAILED"
        elif isinstance(error,TimeoutError) or "Timeout" in name: label="NETWORK_TIMEOUT"
        elif "Proxy" in name: label="PROXY_CONNECTION_FAILED"
        elif isinstance(error,ImportError): label="DEPENDENCY_MISSING"
        elif status in (401,403,408,429,500,502,503,504): label=f"HTTP_{status}"
        else: label=name
        if getattr(error,"winerror",None):
            label+=f":WinError-{error.winerror}"
        if label not in labels:
            labels.append(label)
        cause=error.__cause__ or error.__context__ or getattr(error,"reason",None)
        error=cause if isinstance(cause,BaseException) else None
    return " / ".join(labels) or "UNKNOWN_NETWORK_ERROR"


def qt_diagnostic(reply,status):
    if status in (401,403,408,429,500,502,503,504):
        return f"HTTP_{status}"
    name=reply.error().name
    if name.startswith("Proxy"):
        return "PROXY_CONNECTION_FAILED"
    return {"HostNotFoundError":"DNS_LOOKUP_FAILED","TimeoutError":"NETWORK_TIMEOUT",
            "SslHandshakeFailedError":"TLS_HANDSHAKE_FAILED"}.get(name,name)
