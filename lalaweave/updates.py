"""New versions published on GitHub. Only the public list of versions is read: no file and no setting is sent."""
import hashlib, json, os, re, ssl, sys, time
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen
from . import config
from .language import LANGUAGES, code, txt
NAME = __package__.capitalize(); PAGE = f'https://github.com/Rootcaster/{NAME}/releases'; LIST = f'https://api.github.com/repos/Rootcaster/{NAME}/releases?per_page=20'
STAGES = {'alpha': 0, 'beta': 1, 'rc': 2, None: 3}; DAY = 86400
AUTHORITIES = ('/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt', '/etc/ssl/ca-bundle.pem', '/etc/ssl/cert.pem')       # Debian and Arch, Fedora, openSUSE, Alpine


def version_key(v):
    """Order of the versions: 1.0.0-alpha.2 < 1.0.0-beta.1 < 1.0.0-beta.10 < 1.0.0. None if this is not a published version."""
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+))?', v or ''); return m and (*map(int, m.group(1, 2, 3)), STAGES[m[4]], int(m[5] or 0))


def in_flatpak(): return Path('/.flatpak-info').exists()       # no internet access there, on purpose


def file_name():
    """File to download for the program in use. Empty for the Flatpak and the source code: their page is opened instead."""
    if not getattr(sys, 'frozen', False) or in_flatpak(): return ''
    return f'{NAME}.exe' if os.name == 'nt' else f'{NAME}-x86_64.AppImage' if os.environ.get('APPIMAGE') else ''


def is_due(now=None):
    """Once a day at most, unless it is turned off in the settings."""
    d = config.read_data(); last = d.get('update_check'); now = now or time.time()
    return d.get('updates', True) is not False and not in_flatpak() and not (isinstance(last, (int, float)) and 0 <= now - last < DAY)


def patch_notes(body):
    """Part of the patch notes written in the language of the interface, otherwise in English."""
    for l in (code(), 'en'):
        m = re.search(rf'(?ms)^## {LANGUAGES[l]}\s*$(.*?)(?=^## |\Z)', (body or '').replace('\r\n', '\n'))
        if m: return m[1].strip()
    return ''


def newest(releases, current=None):
    """Most recent version of the list if it is newer than the one in use, otherwise None."""
    mine = version_key(current or config.VERSION); l = [(version_key(r.get('tag_name')), r) for r in releases if not r.get('draft')]; l = [(k, r) for k, r in l if k and k > mine]
    if not l: return None
    r = max(l, key=lambda x: x[0])[1]; tag = r['tag_name']; name = file_name(); d = dict(version=tag.lstrip('v'), notes=patch_notes(r.get('body')), page=f'{PAGE}/tag/{tag}', file=None)
    for a in r.get('assets') or []:
        digest = re.fullmatch(r'sha256:([0-9a-f]{64})', a.get('digest') or '')
        if name and a.get('name') == name and digest: d['file'] = dict(name=name, size=a['size'], sha256=digest[1], url=f'{PAGE}/download/{tag}/{name}')       # without a checksum, the page is opened instead
    return d


def _context():
    c = ssl.create_default_context()
    if sys.platform.startswith('linux'):       # the AppImage looks for the certificates where the computer that built it keeps them
        f = next((f for f in AUTHORITIES if Path(f).is_file()), None)
        if f: c.load_verify_locations(f)
    return c
def _open(url): return urlopen(Request(url, headers={'User-Agent': NAME}), timeout=15, context=_context())


def look():
    """Ask GitHub for the list of versions. Returns the newer one, or None."""
    try:
        with _open(LIST) as r: return newest(json.loads(r.read()))
    except (OSError, ValueError, HTTPException) as e: raise ValueError(txt('GitHub did not answer. Check your internet connection, then try again.')) from e


def _checksum(f):
    with open(f, 'rb') as o: return hashlib.file_digest(o, 'sha256').hexdigest()


def download(d, folder, job):
    """Download the new version and check it. An existing file is never replaced. Returns its path."""
    a = d['file']; folder = Path(folder); folder.mkdir(parents=True, exist_ok=True); stem, suffix = os.path.splitext(a['name']); stem = f'{stem}-{d["version"]}'; f = folder / f'{stem}{suffix}'; i = 1
    while f.exists():
        if f.stat().st_size == a['size'] and _checksum(f) == a['sha256']: return f       # already downloaded
        i += 1; f = folder / f'{stem} ({i}){suffix}'
    part = f.with_name(f.name + '.part'); h = hashlib.sha256(); n = 0
    try:
        try:
            with _open(a['url']) as r, open(part, 'wb') as o:
                while b := r.read(1 << 18):
                    n += len(b); h.update(b); o.write(b); job.fraction = min(1., n / a['size']); job(txt('{done} of {total} MB', done=n // 1000000, total=round(a['size'] / 1000000)))
                    if n > a['size']: break
        except HTTPException as e: raise ValueError(txt('The download stopped before the end. Try again.')) from e
        if n != a['size'] or h.hexdigest() != a['sha256']: raise ValueError(txt('The downloaded file is damaged, so it was deleted. Try again.'))
        if suffix == '.AppImage': part.chmod(0o755)
        part.rename(f); return f
    finally: part.unlink(missing_ok=True)
