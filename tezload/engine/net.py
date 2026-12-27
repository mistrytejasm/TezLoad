"""HTTP requests: redirects, cookies, logins, proxy, and clear errors."""

import base64
import datetime as dt
import email.message
import email.utils
import functools
import logging
import mimetypes
import ssl
import urllib.request
from contextlib import asynccontextmanager
from http.cookiejar import Cookie, CookieJar, DefaultCookiePolicy
from urllib.parse import unquote, urlsplit, urlunsplit

import certifi
import httpx

from tezload.branding import APP_NAME, APP_VERSION
from tezload.core.models import Credentials, ErrorCode, RequestContext
from tezload.engine.config import EngineConfig
from tezload.engine.errors import DownloadError, LinkRefused, Temporary

# httpx logs full URLs at INFO level, and URLs can hold secret tokens.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

MAX_REDIRECTS = 10
_PORTS = {"http": 80, "https": 443, "ftp": 21, "ftps": 21, "socks5": 1080, "socks5h": 1080}


def origin(url: str) -> str:
    """scheme://host:port, with the port always written out."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    host = f"[{host}]" if ":" in host else host
    scheme = parts.scheme.lower()
    return f"{scheme}://{host}:{parts.port or _PORTS.get(scheme, 0)}"


def split_login(url: str) -> tuple[str, Credentials | None]:
    """Take "user:password@" out of a URL, so it is never saved or shown."""
    parts = urlsplit(url)
    if "@" not in parts.netloc:
        return url, None
    user, _, host = parts.netloc.rpartition("@")
    name, _, password = user.partition(":")
    clean = urlunsplit(parts._replace(netloc=host))
    return clean, Credentials(unquote(name), unquote(password)) if name else None


def _is_web_address(url: str) -> bool:
    try:
        parts = urlsplit(url)
        # Reading the port checks it. Without this, port 65616 would silently become port 80.
        return parts.scheme in ("http", "https") and bool(parts.hostname) and parts.port != 0
    except ValueError:
        return False


@functools.lru_cache(maxsize=1)
def tls_context() -> ssl.SSLContext:
    """Always verifies. Trusts the usual public list plus the Windows certificate store."""
    context = ssl.create_default_context(cafile=certifi.where())
    context.load_default_certs()
    return context


class _Cookies:
    """Sends each cookie only to the site it belongs to, also after redirects."""

    def __init__(self, cookies: list[dict], url: str):
        policy = DefaultCookiePolicy(strict_ns_domain=DefaultCookiePolicy.DomainStrictNonDomain)
        self.jar = CookieJar(policy)
        for item in cookies:
            domain = item.get("domain") or urlsplit(url).hostname or ""
            wide = domain.startswith(".")
            if "." not in domain and ":" not in domain:
                domain += ".local"  # how the standard library writes names such as "localhost"
            path = item.get("path") or "/"
            self.jar.set_cookie(
                Cookie(
                    version=0,
                    name=str(item["name"]),
                    value=str(item["value"]),
                    port=None,
                    port_specified=False,
                    domain=domain.lower(),
                    domain_specified=wide,
                    domain_initial_dot=wide,
                    path=path,
                    path_specified=True,
                    secure=bool(item.get("secure")),
                    expires=None,
                    discard=True,
                    comment=None,
                    comment_url=None,
                    rest={},
                )
            )

    def header(self, url: str) -> str | None:
        request = urllib.request.Request(url)
        self.jar.add_cookie_header(request)
        return request.get_header("Cookie")

    def learn(self, url: str, response: httpx.Response) -> None:
        message = email.message.Message()
        for value in response.headers.get_list("set-cookie"):
            message["Set-Cookie"] = value
        holder = type("Reply", (), {"info": lambda self: message})()
        self.jar.extract_cookies(holder, urllib.request.Request(url))


class HttpSession:
    """All requests of one download. Every open request has its own connection (HTTP/1.1)."""

    def __init__(
        self,
        url: str,
        context: RequestContext,
        config: EngineConfig,
        proxy_login: Credentials | None = None,
    ):
        self.context = context
        self.home = origin(url)
        self.cookies = _Cookies(context.cookies, url)
        proxy = None
        if config.proxy:
            address, inline = split_login(config.proxy)
            login = inline or proxy_login
            proxy = httpx.Proxy(address, auth=(login.username, login.password) if login else None)
        self.client = httpx.AsyncClient(
            http2=False,
            verify=tls_context(),
            proxy=proxy,
            follow_redirects=False,
            timeout=httpx.Timeout(config.read_timeout, connect=config.connect_timeout, pool=None),
            limits=httpx.Limits(max_connections=None, max_keepalive_connections=32),
        )
        # Our own cookie code above is stricter, so httpx must not add any cookies.
        self.client.cookies.jar.set_policy(DefaultCookiePolicy(allowed_domains=[]))

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.client.aclose()

    def _headers(self, url: str, extra: dict[str, str]) -> dict[str, bytes]:
        headers = {
            "User-Agent": self.context.user_agent or f"{APP_NAME}/{APP_VERSION}",
            "Accept": "*/*",
            "Accept-Encoding": "identity",  # we need the raw bytes
            **extra,
        }
        if cookie := self.cookies.header(url):
            headers["Cookie"] = cookie
        referrer = self.context.referrer
        if referrer and referrer.startswith(("http://", "https://")):
            if not (referrer.startswith("https:") and url.startswith("http:")):
                # As browsers do: other sites learn only where we came from, not the full address.
                full = split_login(referrer)[0].split("#", 1)[0]
                parts = urlsplit(full)
                same = origin(full) == origin(url)
                headers["Referer"] = full if same else f"{parts.scheme}://{parts.netloc}/"
        login = self.context.credentials
        if login and origin(url) == self.home:
            pair = f"{login.username}:{login.password}".encode()
            headers["Authorization"] = "Basic " + base64.b64encode(pair).decode()
        # Cookies can hold any letters. As text, httpx would refuse all that are not English.
        return {name: value.encode("utf-8", "replace") for name, value in headers.items()}

    @asynccontextmanager
    async def get(self, url: str, **extra: str):
        """Open one GET request and follow redirects. Yields a checked response."""
        extra = {name.replace("_", "-"): value for name, value in extra.items()}
        try:
            for _ in range(MAX_REDIRECTS + 1):
                if not _is_web_address(url):
                    raise DownloadError(
                        ErrorCode.UNSUPPORTED, "The link leads to an address that is not supported"
                    )
                async with self.client.stream(
                    "GET", url, headers=self._headers(url, extra)
                ) as reply:
                    self.cookies.learn(url, reply)
                    target = reply.headers.get("location")
                    if reply.status_code in (301, 302, 303, 307, 308) and target:
                        url = str(httpx.URL(url).join(target))
                        continue
                    check_status(reply)
                    yield reply
                    return
            raise DownloadError(ErrorCode.HTTP_STATUS, "The link redirects too many times")
        except (httpx.HTTPError, httpx.InvalidURL, httpx.StreamError) as err:
            raise _explain(err) from err


def _explain(err: Exception) -> Exception:
    """Messages here never repeat the original text, because it can contain the URL."""
    if isinstance(err, httpx.InvalidURL | httpx.UnsupportedProtocol | httpx.LocalProtocolError):
        return DownloadError(ErrorCode.UNSUPPORTED, "The link or its details are not valid")
    if isinstance(err, httpx.DecodingError):
        return DownloadError(ErrorCode.NETWORK, "The server sent damaged compressed data")
    if "CERTIFICATE_VERIFY_FAILED" in str(err):
        return DownloadError(ErrorCode.NETWORK, "The site's security certificate is not trusted")
    if isinstance(err, httpx.ProxyError):
        if str(err).startswith(("407", "Invalid username/password")):
            return DownloadError(ErrorCode.AUTH, "The proxy needs a correct user name and password")
        return Temporary(ErrorCode.NETWORK, "The proxy refused the connection")
    if isinstance(err, httpx.ConnectError | httpx.ConnectTimeout):
        return Temporary(ErrorCode.NETWORK, "Could not connect to the server")
    if isinstance(err, httpx.TimeoutException):
        return Temporary(ErrorCode.NETWORK, "The server stopped answering")
    return Temporary(ErrorCode.NETWORK, "The connection was lost")


def check_status(reply: httpx.Response) -> None:
    status = reply.status_code
    if status in (200, 206, 416):
        return
    text = f"The server answered with error {status}"
    if status in (408, 425, 429, 500, 502, 503, 504):
        wait = parse_retry_after(reply.headers.get("retry-after"))
        raise Temporary(ErrorCode.HTTP_STATUS, text, wait, busy=status in (429, 503))
    if status == 401:
        raise LinkRefused(ErrorCode.AUTH, "The site needs a user name and password")
    if status == 407:
        raise DownloadError(ErrorCode.AUTH, "The proxy needs a user name and password")
    if status in (403, 404, 410):
        raise LinkRefused(ErrorCode.HTTP_STATUS, text)
    raise DownloadError(ErrorCode.HTTP_STATUS, text)


def parse_retry_after(value: str | None) -> float | None:
    """The header holds either seconds or a date."""
    if not value:
        return None
    value = value.strip()
    if value.isascii() and value.isdigit():
        return float(value[:10])
    try:
        when = email.utils.parsedate_to_datetime(value)
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.UTC)
    return max(0.0, (when - dt.datetime.now(dt.UTC)).total_seconds())


def name_from(url: str, disposition: str | None = None, mime: str | None = None) -> str:
    """The server's suggested name, or the last part of the link. Not cleaned yet."""
    name = None
    if disposition:
        message = email.message.Message()
        message["Content-Disposition"] = disposition.replace("\r", "").replace("\n", "")
        try:
            name = message.get_filename()
        except (LookupError, ValueError):  # unknown or broken character set
            name = None
        if name and "%" in name:
            name = unquote(name)
    if not name:
        name = unquote(urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1]) or "download"
    if "." not in name and mime:
        name += mimetypes.guess_extension(mime.split(";")[0].strip().lower()) or ""
    return name
