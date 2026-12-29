#!/usr/bin/env python3

import os
import shutil
import subprocess
import sys


def errore_avvio(testo):
    titolo = 'Huawei Band Manager'
    if sys.stderr:
        sys.stderr.write(titolo + ': ' + testo + '\n')
    try:
        if sys.platform == 'win32':
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, testo, titolo, 0x10)
        elif shutil.which('zenity'):
            subprocess.call(['zenity', '--error', '--no-markup', '--title', titolo, '--text', testo])
        elif shutil.which('notify-send'):
            subprocess.call(['notify-send', '-u', 'critical', titolo, testo])
    except Exception:
        pass
    sys.exit(1)


def comando_tkinter():
    if sys.platform == 'win32':
        return "reinstalla Python da python.org selezionando 'tcl/tk and IDLE'"
    if sys.platform == 'darwin':
        return 'brew install python-tk (oppure usa il Python di python.org)'
    for gestore, comando in (('apt-get', 'sudo apt install python3-tk'),
                             ('dnf', 'sudo dnf install python3-tkinter'),
                             ('pacman', 'sudo pacman -S tk'),
                             ('zypper', 'sudo zypper install python3-tk'),
                             ('apk', 'sudo apk add python3-tkinter')):
        if shutil.which(gestore):
            return comando
    return 'installa il pacchetto tkinter della tua distribuzione'


def controlla_dipendenze():
    mancanti = []
    if sys.version_info < (3, 7):
        mancanti.append('Python 3.7 o successivo (in uso: %d.%d)' % sys.version_info[:2])
    try:
        import tkinter
    except ImportError:
        mancanti.append('tkinter: ' + comando_tkinter())
    if mancanti:
        errore_avvio('Impossibile avviare, mancano queste dipendenze:\n- ' + '\n- '.join(mancanti))


controlla_dipendenze()

import collections
import csv
import hashlib
import hmac
import html.parser
import io
import json
import locale
import math
import queue
import re
import socket
import threading
import time
import tkinter as tk
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
from datetime import datetime
from http.cookiejar import CookieJar
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog

if sys.platform.startswith("linux"):
    os.environ["XMODIFIERS"] = "@im=none"
    os.environ["GTK_IM_MODULE"] = "none"
    os.environ["QT_IM_MODULE"] = "none"
    
VERSION = '2.2'
LTE_AUTO = '7E28A0E00D5'
NR_AUTO = '4000000000000000006'
NETBAND_ALL = '0'
SDL_BANDS = [29, 32, 67, 69, 75, 76]
MAX_LTE = 64
MAX_NR = 128
WATCHDOG_SECONDS = 60
WATCHDOG_MIN_WAIT = 10
MAX_POINTS = 300
HIST_SECONDS = 21600
MAX_CELLS = 200
MAX_PRESETS = 12
ALARM_SECONDS = 60
LOSS5G_SECONDS = 20
CELLCHG_MAX = 5
CELLCHG_WINDOW = 300
MAX_LOG = 20000
POLL_MS = 2000
HEARTBEAT_MS = 15000
APP_CLASS = 'Huaweibandmanager'
CONFIG_PATH = Path.home() / '.huawei_band_manager.json'
GITHUB_URL = 'https://github.com/Renato-4132/Huawei-CPE-Band-Selection'

BG = '#0a0a0a'
BOX = '#050505'
LINE = '#333333'
FG = '#eeeeee'
GREEN = '#00ff00'
YELLOW = '#eeee00'
RED = '#ff3333'
CELL_LINE = '#44aaff'


def dark_dialog(title, text, parent, value=None, buttons=('OK',)):
    top = tk.Toplevel(parent, class_=APP_CLASS)
    top.title(title)
    top.configure(bg=BG, padx=16, pady=12)
    top.resizable(False, False)
    top.transient(parent)
    result = [None]
    tk.Label(top, text=text, bg=BG, fg=FG, justify='left', wraplength=420).pack(anchor='w')
    entry = None
    if value is not None:
        entry = tk.Entry(top, bg=BOX, fg=GREEN, insertbackground=GREEN, relief='flat', width=44,
                         highlightthickness=1, highlightbackground=LINE, highlightcolor=CELL_LINE)
        entry.insert(0, value)
        entry.select_range(0, 'end')
        entry.pack(fill='x', pady=(8, 0))
    row = tk.Frame(top, bg=BG)
    row.pack(pady=(12, 0))

    def done(ok):
        if ok:
            result[0] = entry.get() if entry else True
        top.destroy()

    for i, label in enumerate(buttons):
        tk.Button(row, text=label, width=9, bg=LINE, fg=FG, activebackground=CELL_LINE, activeforeground=BOX,
                  relief='flat', bd=0, highlightthickness=0, command=lambda ok=i == 0: done(ok)).pack(side='left', padx=6)
    top.bind('<Return>', lambda e: done(True))
    top.bind('<Escape>', lambda e: done(False))
    top.wait_visibility()
    top.grab_set()
    (entry or top).focus_force()
    top.wait_window()
    return result[0]


class messagebox:
    @staticmethod
    def askyesno(title, text, parent=None):
        return bool(dark_dialog(title, text, parent, buttons=('Yes', 'No')))

    @staticmethod
    def showerror(title, text, parent=None):
        dark_dialog(title, text, parent)


class simpledialog:
    @staticmethod
    def askstring(title, text, initialvalue='', parent=None):
        return dark_dialog(title, text, parent, value=str(initialvalue), buttons=('OK', 'Cancel'))


METRICS = [
    ('rsrp', 'RSRP', -120, -60, 'dBm', 'g4'),
    ('rsrq', 'RSRQ', -20, -3, 'dB', 'g4'),
    ('sinr', 'SINR', -5, 25, 'dB', 'g4'),
    ('nrsrp', 'NR RSRP', -120, -60, 'dBm', 'g5'),
    ('nrsrq', 'NR RSRQ', -20, -3, 'dB', 'g5'),
    ('nsinr', 'NR SINR', -5, 25, 'dB', 'g5'),
]
FDD = [1, 3, 5, 7, 8, 18, 19, 20, 26, 28, 32]
TDD = [34, 38, 39, 40, 41, 42, 43]
NRB = [1, 3, 5, 7, 8, 20, 28, 38, 40, 41, 77, 78, 79]
CHART_DEFS = [('rsrp', '4G RSRP'), ('sinr', '4G SINR'), ('nrsrp', '5G RSRP'), ('nsinr', '5G SINR')]


class RouterError(Exception):
    pass


class AuthFailed(RouterError):
    pass


class AlreadyLoggedIn(RouterError):
    pass


def parse_bands(text):
    res = {'lte': [], 'nr': [], 'auto': False, 'errors': []}
    t = str(text or '').strip().upper()
    if t == '' or t == 'AUTO':
        res['auto'] = True
        return res
    for tok in re.split(r'[\s,;]+', t):
        if not tok:
            continue
        m = re.fullmatch(r'([NB])?(\d{1,3})', tok)
        if not m:
            res['errors'].append('Invalid band: ' + tok)
            continue
        n = int(m.group(2))
        is_nr = m.group(1) == 'N'
        if n < 1 or n > (MAX_NR if is_nr else MAX_LTE):
            res['errors'].append('Band out of range: ' + tok)
            continue
        lst = res['nr'] if is_nr else res['lte']
        if n not in lst:
            lst.append(n)
    return res


def bands_to_mask(lst):
    m = 0
    for n in lst:
        m |= 1 << (n - 1)
    return format(m, 'X')


def is_hex(s):
    return bool(re.fullmatch(r'[0-9A-Fa-f]+', s or ''))


def mask_to_bands(hexs):
    if not is_hex(hexs):
        return None
    m = int(hexs, 16)
    out = []
    i = 1
    while m > 0:
        if m & 1:
            out.append(i)
        m >>= 1
        i += 1
    return out


def same_mask(a, b):
    if not is_hex(a) or not is_hex(b):
        return False
    return int(a, 16) == int(b, 16)


def describe(lte, nr):
    def part(label, hexs, auto, prefix):
        if not hexs:
            return label + ': ?'
        b = mask_to_bands(hexs)
        if same_mask(hexs, auto):
            extra = ' (' + ','.join(str(n) for n in b) + ')' if prefix == '' and b else ''
            return label + ': auto' + extra
        return label + ': ' + (','.join(prefix + str(n) for n in b) if b else '?')
    return part('LTE', lte, LTE_AUTO, '') + ' | ' + part('NR', nr, NR_AUTO, 'n')


def num(v):
    if v is None:
        return math.nan
    m = re.match(r'\s*([-+]?\d+(?:\.\d+)?)', str(v))
    return float(m.group(1)) if m else math.nan


def finite(v):
    return isinstance(v, (int, float)) and math.isfinite(v)


def fmt_val(v):
    if not finite(v):
        return '---'
    if float(v).is_integer():
        return str(int(v))
    return str(round(v, 1))


def fmt(v, unit):
    return '---' if not finite(v) else fmt_val(v) + unit


def pct(v, lo, hi):
    if not finite(v):
        return 0
    return max(0, min(100, (v - lo) / (hi - lo) * 100))


def suggest(rsrp, sinr):
    if not finite(rsrp):
        rsrp = -140
    if not finite(sinr):
        sinr = -20
    if sinr > 15 and rsrp > -90:
        return '1,3,7,20,32,n78'
    if sinr > 8:
        return '1,3,7,n78'
    if sinr > 2:
        return '1,3,20,n78'
    return '20,1'


def norm_token(tok):
    t = str(tok or '').strip().lower()
    if t[:1] == 'b':
        t = t[1:]
    return t


def tokens(text):
    t = str(text or '').strip()
    if t.upper() == 'AUTO':
        return []
    return [norm_token(x) for x in re.split(r'[\s,;]+', t) if x]


def js_round(x):
    return int(math.floor(x + 0.5))


def dur(sec):
    return str(sec) + ' s' if sec < 120 else str(js_round(sec / 60)) + ' min'


def ago(sec):
    if sec < 120:
        return str(js_round(sec)) + ' s'
    if sec < 7200:
        return str(js_round(sec / 60)) + ' min'
    return str(js_round(sec / 360) / 10) + ' h'


def local_stamp():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def leaf(text):
    o = {}
    try:
        root = ET.fromstring((text or '').strip().encode('utf-8'))
    except ET.ParseError:
        o['_error'] = 'bad-response'
        return o
    has_error = False
    for el in root.iter():
        tag = el.tag.lower()
        if tag == 'error':
            has_error = True
        if len(el) == 0:
            o[tag] = (el.text or '').strip()
    o['_error'] = (o.get('code') or 'unknown') if has_error else None
    return o


def pick(m, keys):
    for k in keys:
        v = m.get(k)
        if v is not None and v != '':
            return v
    return None


def sig_raw(m):
    return {
        'rsrp': m.get('rsrp'),
        'rsrq': m.get('rsrq'),
        'sinr': m.get('sinr'),
        'nrsrp': pick(m, ['nr_rsrp', 'nrrsrp', 'z5g_rsrp', 'nrrsrp0']),
        'nrsrq': pick(m, ['nr_rsrq', 'nrrsrq', 'z5g_rsrq', 'nrrsrq0']),
        'nsinr': pick(m, ['nr_sinr', 'nrsinr', 'z5g_sinr', 'nrsinr0']),
    }


def has_signal(m):
    vals = [m.get('rsrp'), pick(m, ['nr_rsrp', 'nrrsrp', 'z5g_rsrp', 'nrrsrp0'])]
    return any(finite(num(v)) for v in vals)


def scram_proof(password, salt_hex, iterations, first_nonce, server_nonce):
    salted = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt_hex), iterations, 32)
    ck = hmac.new(b'Client Key', salted, hashlib.sha256).digest()
    auth = (first_nonce + ',' + server_nonce + ',' + server_nonce).encode('utf-8')
    sig = hmac.new(auth, hashlib.sha256(ck).digest(), hashlib.sha256).digest()
    return bytes(a ^ b for a, b in zip(ck, sig)).hex()


class MetaParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.tokens = []

    def handle_starttag(self, tag, attrs):
        if tag == 'meta':
            d = dict(attrs)
            if d.get('name') == 'csrf_token':
                self.tokens.append(d.get('content') or '')


def meta_tokens(page):
    p = MetaParser()
    try:
        p.feed(page)
    except Exception:
        pass
    return p.tokens


class Router:
    def __init__(self, host):
        p = urllib.parse.urlparse(host.strip() if '://' in host else 'http://' + host.strip())
        self.base = (p.scheme or 'http') + '://' + p.netloc
        self.jar = CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def raw(self, method, path, xml=None, token=None):
        headers = {
            'User-Agent': 'Mozilla/5.0',
            'Referer': self.base + '/',
            'Cache-Control': 'no-store',
        }
        data = None
        if xml is not None:
            headers['Content-Type'] = 'application/xml'
            headers['Origin'] = self.base
            data = ('<?xml version="1.0" encoding="UTF-8"?>' + xml).encode('utf-8')
        if token:
            headers['__RequestVerificationToken'] = token
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            r = self.opener.open(req, timeout=8)
        except urllib.error.HTTPError as e:
            r = e
        try:
            body = r.read().decode('utf-8', 'replace')
            tok = r.headers.get('__RequestVerificationToken')
            status = r.getcode()
        finally:
            r.close()
        return status, body, tok

    def api(self, path):
        status, body, _ = self.raw('GET', path)
        if not 200 <= status < 300:
            raise RouterError('HTTP ' + str(status) + ' ' + path)
        return body

    def get_token(self):
        try:
            toks = meta_tokens(self.api('/html/home.html'))
            if toks and toks[0]:
                return toks[0]
        except RouterError:
            pass
        t = leaf(self.api('/api/webserver/token')).get('token')
        if not t:
            raise RouterError('CSRF token not found')
        return t

    def post(self, path, xml):
        tok = self.get_token()
        status, body, _ = self.raw('POST', path, xml, tok)
        if not 200 <= status < 300:
            raise RouterError('HTTP ' + str(status) + ' ' + path)
        m = leaf(body)
        if m['_error']:
            raise RouterError('Router error ' + m['_error'])
        return m

    def read_leaf(self, path):
        m = leaf(self.api(path))
        if m['_error']:
            raise RouterError('Router error ' + m['_error'])
        return m

    def signal(self):
        return self.read_leaf('/api/device/signal')

    def net_mode(self):
        m = self.read_leaf('/api/net/net-mode')
        return {'mode': m.get('networkmode'), 'nb': m.get('networkband'), 'lte': m.get('lteband'), 'nr': m.get('nrband')}

    def post_net_mode(self, c):
        mode = c.get('mode') if re.fullmatch(r'\d{1,2}', c.get('mode') or '') else '00'
        nb = c.get('nb') if is_hex(c.get('nb')) else NETBAND_ALL
        lte = c.get('lte') if is_hex(c.get('lte')) else LTE_AUTO
        nrx = '<NRBand>' + c['nr'] + '</NRBand>' if is_hex(c.get('nr')) else ''
        return self.post('/api/net/net-mode',
                         '<request><NetworkMode>' + mode + '</NetworkMode><NetworkBand>' + nb + '</NetworkBand>' +
                         '<LTEBand>' + lte + '</LTEBand>' + nrx + '</request>')

    def reboot(self):
        return self.post('/api/device/control', '<request><Control>1</Control></request>')

    def logout(self):
        return self.post('/api/user/logout', '<request><Logout>1</Logout></request>')

    def heartbeat(self):
        return self.api('/api/user/heartbeat')

    def challenge(self, strat, body):
        if strat.startswith('page'):
            _, page, _ = self.raw('GET', '/')
            toks = meta_tokens(page)
            idx = int(strat[4:])
            if idx >= len(toks) or not toks[idx]:
                raise RouterError('no meta token')
            use = toks[idx]
        else:
            _, text, hdr = self.raw('GET', '/api/webserver/token')
            tl = leaf(text)
            if tl['_error']:
                raise RouterError('token request ' + tl['_error'])
            tk_ = tl.get('token') or ''
            if strat == 'hdr':
                use = hdr or ''
            elif strat == 'last32' and len(tk_) > 32:
                use = tk_[-32:]
            else:
                use = tk_
        _, text, tok = self.raw('POST', '/api/user/challenge_login', body, use)
        c = leaf(text)
        if c['_error']:
            raise RouterError(c['_error'])
        return c, tok

    def login(self, password):
        first_nonce = os.urandom(32).hex()
        st = leaf(self.raw('GET', '/api/user/state-login')[1])
        if st['_error']:
            raise RouterError('state-login error ' + st['_error'])
        user = st.get('username') or 'admin'
        if st.get('state') == '0':
            raise AlreadyLoggedIn('already logged in')
        if st.get('lockstatus') and st['lockstatus'] != '0':
            raise RouterError('login is locked by the router (wait ' + (st.get('remainwaittime') or '?') + ' s)')
        body = ('<request><username>' + user + '</username><firstnonce>' + first_nonce +
                '</firstnonce><mode>1</mode></request>')
        seen = []
        res = None
        for strat in ['page0', 'page1', 'hdr', 'last32', 'full']:
            try:
                res = self.challenge(strat, body)
                break
            except Exception as e:
                seen.append(strat + ': ' + str(e))
        if res is None:
            raise RouterError('challenge_login rejected (' + ', '.join(seen) + ')')
        c, token = res
        try:
            iters = int(c.get('iterations') or 0)
        except ValueError:
            iters = 0
        if not c.get('salt') or not c.get('servernonce') or not 0 < iters <= 100000:
            raise RouterError('unexpected challenge response')
        if not c['servernonce'].startswith(first_nonce):
            raise RouterError('server nonce does not match')
        if not token:
            raise RouterError('no token received for authentication_login')
        proof = scram_proof(password, c['salt'], iters, first_nonce, c['servernonce'])
        _, text, _ = self.raw('POST', '/api/user/authentication_login',
                              '<request><clientproof>' + proof + '</clientproof><finalnonce>' +
                              c['servernonce'] + '</finalnonce></request>', token)
        a = leaf(text)
        if a['_error']:
            raise AuthFailed('authentication_login error ' + a['_error'] + ' (wrong password? not retried)')
        st = leaf(self.raw('GET', '/api/user/state-login')[1])
        if st.get('state') != '0':
            raise RouterError('login not confirmed (State ' + str(st.get('state')) + ')')
        return st.get('username') or 'admin'


def load_config():
    try:
        d = json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_config(cfg):
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding='utf-8')
        try:
            os.chmod(CONFIG_PATH, 0o600)
        except OSError:
            pass
        return True
    except OSError:
        return False


WIN_NOTIFICA = (
    "Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
    "$n = New-Object System.Windows.Forms.NotifyIcon;"
    "$n.Icon = [System.Drawing.SystemIcons]::Warning;"
    "$n.Visible = $true;"
    "$n.ShowBalloonTip(10000, 'Huawei Band Manager', $env:HBM_MSG, 'Warning');"
    "Start-Sleep -Seconds 10;"
    "$n.Dispose()")


NOTIFICA_PAUSA = 600  # secondi minimi tra due notifiche
_ultima_notifica = None


def notifica(testo):
    global _ultima_notifica
    ora = time.monotonic()
    if _ultima_notifica is not None and ora - _ultima_notifica < NOTIFICA_PAUSA:
        return True
    _ultima_notifica = ora
    if sys.platform == 'win32':
        try:
            subprocess.Popen(['powershell', '-NoProfile', '-NonInteractive', '-Command', WIN_NOTIFICA],
                             env=dict(os.environ, HBM_MSG=testo), creationflags=subprocess.CREATE_NO_WINDOW,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return False
        return True
    if not sys.platform.startswith('linux'):
        return True
    titolo = 'Huawei Band Manager'
    if shutil.which('notify-send'):
        cmd = ['notify-send', '-u', 'normal', '-t', '10000', '-h', 'int:transient:1', '-a', titolo, titolo, testo]
    elif shutil.which('gdbus'):
        cmd = ['gdbus', 'call', '--session', '--dest', 'org.freedesktop.Notifications',
               '--object-path', '/org/freedesktop/Notifications',
               '--method', 'org.freedesktop.Notifications.Notify',
               titolo, '0', '', titolo, json.dumps(testo), '[]', "{'transient': <true>}", '10000']
    else:
        return False
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    return True


def centra(win, w, h):
    x = max((win.winfo_screenwidth() - w) // 2, 0)
    y = max((win.winfo_screenheight() - h) // 2, 0)
    win.geometry('%dx%d+%d+%d' % (w, h, x, y))
    win.minsize(min(w, win.winfo_screenwidth()), min(h, win.winfo_screenheight()))


AB_DEFAULTS = {'on': False, 'time_on': True, 'time': '04:00', 'ping_on': True, 'ping_ms': 150, 'ping_min': 5,
               'down_on': True, 'down_min': 3, 'speed_on': False, 'speed_mbps': 50, 'speed_every': 30,
               'start': '00:00', 'end': '24:00', 'mini': False}
AB_GAP = 1800
AB_PER_DAY = 4
AB_STEP_MS = 15000


def ab_minutes(text):
    h, m = text.strip().split(':')
    h, m = int(h), int(m)
    if not (0 <= m < 60 and (0 <= h < 24 or (h == 24 and m == 0))):
        raise ValueError(text)
    return h * 60 + m


def ab_ping():
    t = time.monotonic()
    try:
        socket.create_connection(('1.1.1.1', 443), 3).close()
    except OSError:
        return None
    return (time.monotonic() - t) * 1000


def ab_speed(streams=4, size=2500000):
    got = []

    def run():
        try:
            req = urllib.request.Request('https://speed.cloudflare.com/__down?bytes=%d' % size,
                                         headers={'User-Agent': 'Mozilla/5.0'})
            end = time.monotonic() + 30
            with urllib.request.urlopen(req, timeout=10) as r:
                while time.monotonic() < end:
                    b = r.read(65536)
                    if not b:
                        break
                    got.append(len(b))
        except Exception:
            pass

    threads = [threading.Thread(target=run, daemon=True) for _ in range(streams)]
    t0 = time.monotonic()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if not got:
        return None
    return sum(got) * 8 / (time.monotonic() - t0) / 1e6


class AutoBoot:
    def __init__(self, app, force=None):
        self.app = app
        self.force = force
        saved = app.cfg.get('auto')
        self.opt = dict(AB_DEFAULTS)
        if isinstance(saved, dict):
            self.opt.update({k: v for k, v in saved.items() if k in AB_DEFAULTS and type(v) is type(AB_DEFAULTS[k])})
        hist = app.cfg.get('auto_hist')
        self.hist = [x for x in hist if isinstance(x, list) and len(x) == 2] if isinstance(hist, list) else []
        self.day = app.cfg.get('auto_day', '')
        self.win = None
        self.busy = False
        self.speed_busy = False
        self.reset()

    def active(self):
        return self.opt['on'] if self.force is None else self.force

    def reset(self):
        self.ping_since = None
        self.down_since = None
        self.slow = 0
        self.speed_at = time.monotonic()

    def button(self):
        self.app.btn['AUTOBOOT'].set('AUTOB ' + ('on' if self.active() else 'off'))

    def step(self):
        if self.app.destroyed:
            return
        self.app.root.after(AB_STEP_MS, self.step)
        if not self.active():
            return self.reset()
        self.check_time()
        if (self.opt['ping_on'] or self.opt['down_on']) and not self.busy:
            self.busy = True
            self.app.bg(ab_ping, self.on_ping)
        if (self.opt['speed_on'] and not self.speed_busy
                and time.monotonic() - self.speed_at >= self.opt['speed_every'] * 60):
            self.speed_busy = True
            self.app.bg(ab_speed, self.on_speed)

    def check_time(self):
        if not self.opt['time_on']:
            return
        now = datetime.now()
        late = now.hour * 60 + now.minute - ab_minutes(self.opt['time'])
        today = now.strftime('%Y-%m-%d')
        if 0 <= late < 10 and self.day != today:
            self.fire('scheduled ' + self.opt['time'], False, today)

    def on_ping(self, ms):
        self.busy = False
        if not self.active():
            return
        now = time.monotonic()
        if ms is None:
            self.ping_since = None
            self.down_since = self.down_since or now
            if self.opt['down_on'] and now - self.down_since >= self.opt['down_min'] * 60:
                self.fire('no internet for %d min' % self.opt['down_min'])
            return
        self.down_since = None
        if ms <= self.opt['ping_ms']:
            self.ping_since = None
            return
        self.ping_since = self.ping_since or now
        if self.opt['ping_on'] and now - self.ping_since >= self.opt['ping_min'] * 60:
            self.fire('ping %d ms for %d min' % (ms, self.opt['ping_min']))

    def on_speed(self, mbps):
        self.speed_busy = False
        self.speed_at = time.monotonic()
        if mbps is None or not self.active() or not self.opt['speed_on']:
            return
        self.app.set_status('Auto speed check: %.0f Mbit/s' % mbps, 'ok')
        self.slow = self.slow + 1 if mbps < self.opt['speed_mbps'] else 0
        if self.slow >= 2:
            self.fire('speed %.0f Mbit/s, below %d' % (mbps, self.opt['speed_mbps']))

    def allowed(self, fault):
        now = time.time()
        self.hist = [x for x in self.hist if now - x[0] < 86400]
        if not fault:
            return True
        if self.hist and now - self.hist[-1][0] < AB_GAP:
            return False
        if sum(1 for x in self.hist if x[1]) >= AB_PER_DAY:
            return False
        t = datetime.now()
        m = t.hour * 60 + t.minute
        a, b = ab_minutes(self.opt['start']), ab_minutes(self.opt['end'])
        return a <= m < b if a <= b else (m >= a or m < b)

    def fire(self, reason, fault=True, day=None):
        app = self.app
        if app.router is None or app.out or app.watch:
            return app.set_status('Auto reboot waiting (not logged in or busy): ' + reason, 'warn')
        if not self.allowed(fault):
            return app.set_status('Auto reboot blocked by limits: ' + reason, 'warn')
        self.hist.append([time.time(), fault])
        if day:
            self.day = day
        self.reset()

        def ok(_):
            self.log(reason)
            app.set_status('Auto reboot: ' + reason, 'warn')

        def fail(e):
            self.log(reason + ' - FAILED: %s' % e)
            app.set_status('Auto reboot failed: %s' % e, 'err')

        app.store()
        app.bg(app.router.reboot, ok, fail)

    def log(self, text):
        try:
            with open(Path(CONFIG_PATH).with_name('huawei_autoreboot.log'), 'a', encoding='utf-8') as f:
                f.write(local_stamp() + '  ' + text + '\n')
        except OSError:
            pass

    def save_into(self, cfg):
        cfg['auto'] = self.opt
        cfg['auto_hist'] = self.hist
        cfg['auto_day'] = self.day

    def open(self):
        if self.win is not None and self.win.winfo_exists():
            return self.win.lift()
        top = self.win = tk.Toplevel(self.app.root, class_=APP_CLASS)
        top.withdraw()
        top.title('Auto reboot')
        top.resizable(False, False)
        top.configure(bg='#050505', padx=12, pady=12)
        flags, fields = {}, {}

        def check(row, key, text):
            flags[key] = tk.BooleanVar(master=top, value=self.active() if key == 'on' else self.opt[key])
            tk.Checkbutton(top, text=text, variable=flags[key], bg='#050505', fg='#ffffff', selectcolor='#000000',
                           activebackground='#050505', activeforeground='#ffffff',
                           highlightthickness=0, bd=0, padx=0).grid(row=row, column=0, sticky='w')

        def entry(row, key, text):
            tk.Label(top, text=text, bg='#050505', fg='#888888').grid(row=row, column=1, sticky='e', padx=(12, 4))
            fields[key] = tk.Entry(top, width=7, bg=BOX, fg=GREEN, insertbackground=GREEN, relief='flat',
                                   highlightthickness=1, highlightbackground=LINE, highlightcolor=CELL_LINE)
            fields[key].insert(0, str(self.opt[key]))
            fields[key].grid(row=row, column=2, pady=2)

        check(0, 'on', 'AUTO REBOOT ENABLED')
        check(1, 'time_on', 'Every day at')
        entry(1, 'time', 'HH:MM')
        check(2, 'ping_on', 'High ping')
        entry(2, 'ping_ms', 'above ms')
        entry(3, 'ping_min', 'for minutes')
        check(4, 'down_on', 'No internet')
        entry(4, 'down_min', 'for minutes')
        check(5, 'speed_on', 'Low speed (uses data)')
        entry(5, 'speed_mbps', 'below Mbit/s')
        entry(6, 'speed_every', 'test every min')
        tk.Label(top, text='Fault reboots only', bg='#050505', fg='#ffffff', bd=0, padx=0).grid(row=7, column=0, sticky='w')
        entry(7, 'start', 'from')
        entry(8, 'end', 'to')

        def save():
            new = {k: bool(v.get()) for k, v in flags.items()}
            try:
                for k, e in fields.items():
                    v = e.get().strip()
                    if isinstance(AB_DEFAULTS[k], int):
                        new[k] = int(v)
                        if new[k] < 1:
                            raise ValueError(v)
                    else:
                        ab_minutes(v)
                        new[k] = v
                if ab_minutes(new['time']) >= 1440:
                    raise ValueError(new['time'])
            except ValueError:
                return messagebox.showerror('Auto reboot', 'Invalid value: numbers above 0, times as HH:MM.', parent=top)
            if new['time'] != self.opt['time'] or new['on'] and not self.active():
                self.day = ''
            self.opt.update(new)
            self.force = None
            self.reset()
            self.button()
            self.app.store()
            top.destroy()

        check(9, 'mini', 'Start minimized')
        help_text = '\n'.join((
            'Reboots without asking.',
            'Keep the app open (minimized is fine).',
            'Every day at: reboots even if all is well.',
            'High ping, No internet, Low speed: reboot on fault.',
            'From-to: hours allowed for fault reboots.',
            '00:00-24:00 means always.',
            'The daily reboot ignores these hours.',
            'Fault reboots wait 30 min after the last reboot.',
            'Max 4 fault reboots in 24 h.'))
        tk.Label(top, text=help_text, bg='#050505', fg='#aaaaaa', justify='left', anchor='w', bd=0, padx=0).grid(row=10, column=0, columnspan=3, sticky='w', pady=(10, 0))

        Btn(top, 'SAVE', '#22bb22', save, width=9).grid(row=11, column=0, columnspan=3, sticky='ew', pady=(10, 0))
        top.update_idletasks()
        centra(top, top.winfo_reqwidth(), top.winfo_reqheight())
        top.deiconify()


TIPS = {
    'SUGGEST': 'Propose bands based on the current signal. Press SET to apply.',
    'TRAFFIC': 'Router traffic: live speed, data used and 24 h log.',
    'OOKLA': 'Open speedtest.net in the browser.',
    'CHARTS': 'Open the signal charts.',
    'CSV': 'Save the signal samples to a CSV file.',
    'ALARM': 'Warn when the SINR stays below a value you choose.',
    'ALERT 5G': 'Warn if 5G is lost or the cell/band changes too often.',
    'AI': 'Prepare a signal report to paste into an AI chat.',
    'HIDE': 'Hide or show sensitive data.',
    'AUTOBOOT': 'Set up automatic router reboots.',
    'RESET': 'Restore the default settings (asks first).',
    'REBOOT': 'Reboot the router (asks first).',
    'EXIT': 'Close the app.',
    'N78': 'Fill the input with 1,3,7,n78. Press SET to apply.',
    '4G': 'Fill the input with 1,3,7,20,32. Press SET to apply.',
    'AUTO': 'Fill the input with AUTO. Press SET to apply.',
    'SET': 'Apply the bands in the input to the router.',
    'UNDO': 'Go back to the previous band setting.',
}


def tip(widget, text):
    state = {'job': None, 'win': None}

    def hide(e=None):
        if state['job']:
            widget.after_cancel(state['job'])
            state['job'] = None
        if state['win']:
            state['win'].destroy()
            state['win'] = None

    def show():
        state['job'] = None
        win = state['win'] = tk.Toplevel(widget)
        win.withdraw()
        win.overrideredirect(True)
        tk.Label(win, text=text, bg=BOX, fg=FG, padx=8, pady=3, wraplength=320, justify='left',
                 highlightthickness=1, highlightbackground=CELL_LINE).pack()
        win.update_idletasks()
        x = min(widget.winfo_rootx(), widget.winfo_screenwidth() - win.winfo_reqwidth())
        y = widget.winfo_rooty() + widget.winfo_height() + 4
        win.geometry('+%d+%d' % (max(0, x), y))
        win.deiconify()

    def enter(e):
        hide()
        state['job'] = widget.after(500, show)

    widget.bind('<Enter>', enter, add='+')
    widget.bind('<Leave>', hide, add='+')
    widget.bind('<Button-1>', hide, add='+')
    widget.bind('<Destroy>', hide, add='+')


class Btn(tk.Label):
    def __init__(self, parent, text, bg, command, fg='#ffffff', width=9):
        super().__init__(parent, text=text, bg=bg, fg=fg, font=('TkDefaultFont', 9, 'bold'),
                         padx=4, pady=1, cursor='hand2', width=width)
        self.command = command
        self.bind('<Button-1>', lambda e: self.command())

    def set(self, text, bg=None):
        self.config(text=text)
        if bg:
            self.config(bg=bg)


class Chip(tk.Label):
    def __init__(self, parent, text, command, bg='#1a1a1a', fg='#cccccc'):
        super().__init__(parent, text=text, bg=bg, fg=fg, font=('TkDefaultFont', 9),
                         padx=5, pady=0, cursor='hand2', bd=1, relief='solid')
        self.off_bg = bg
        self.off_fg = fg
        self.command = command
        self.bind('<Button-1>', lambda e: self.command())

    def set_on(self, on):
        if on:
            self.config(bg='#22bb22', fg='#000000', font=('TkDefaultFont', 9, 'bold'))
        else:
            self.config(bg=self.off_bg, fg=self.off_fg, font=('TkDefaultFont', 9))


class Bar(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, height=8, bg='#222222', highlightthickness=0)
        self.pc = 0
        self.color = GREEN
        self.rect = self.create_rectangle(0, 0, 0, 8, width=0, fill=GREEN)
        self.bind('<Configure>', lambda e: self.draw())

    def set(self, pc, color):
        self.pc = pc
        self.color = color
        self.draw()

    def draw(self):
        self.coords(self.rect, 0, 0, self.winfo_width() * self.pc / 100, 8)
        self.itemconfig(self.rect, fill=self.color)


class SlimScroll(tk.Canvas):
    def __init__(self, parent, command):
        super().__init__(parent, width=8, height=1, bg='#000000', highlightthickness=0, bd=0, cursor='hand2')
        self.command = command
        self.first, self.last = 0.0, 1.0
        self.grab = 0
        self.thumb = self.create_rectangle(0, 0, 0, 0, width=0, fill='#1e90ff')
        self.bind('<Configure>', lambda e: self.draw())
        self.bind('<Button-1>', self.press)
        self.bind('<B1-Motion>', self.drag)

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self.draw()

    def span(self):
        h = self.winfo_height()
        size = min(max((self.last - self.first) * h, 20), h)
        room = 1 - (self.last - self.first)
        y = (h - size) * self.first / room if room > 0 else 0
        return y, size

    def draw(self):
        y, size = self.span()
        self.coords(self.thumb, 1, y, 7, y + size)
        self.itemconfig(self.thumb, state='hidden' if self.last - self.first >= 1 else 'normal')

    def press(self, e):
        y, size = self.span()
        self.grab = e.y - y if y <= e.y <= y + size else size / 2
        self.drag(e)

    def drag(self, e):
        size = self.span()[1]
        track = self.winfo_height() - size
        if track > 0:
            pos = min(max((e.y - self.grab) / track, 0), 1)
            self.command('moveto', pos * (1 - (self.last - self.first)))


class ChartWindow:
    def __init__(self, app):
        self.app = app
        self.top = tk.Toplevel(app.root, class_=APP_CLASS)
        self.top.title('Signal charts')
        centra(self.top, 1366, 630)
        self.top.configure(bg='#050505')
        bar = tk.Frame(self.top, bg='#000000')
        bar.pack(fill='x')
        tk.Label(bar, text='Window:', bg='#000000', fg='#888888').pack(side='left', padx=(8, 4), pady=4)
        self.win_chips = {}
        for sec, label in [(600, '10 min'), (3600, '1 h'), (21600, '6 h')]:
            c = Chip(bar, label, lambda s=sec: self.set_win(s))
            c.pack(side='left', padx=2)
            self.win_chips[sec] = c
        Chip(bar, 'CSV', lambda: app.save_signal_csv()).pack(side='left', padx=(16, 2))
        Chip(bar, 'CELL CSV', lambda: app.save_cell_csv()).pack(side='left', padx=2)
        tk.Label(bar, text='dashed = cell/band change', bg='#000000', fg=CELL_LINE).pack(side='right', padx=8)
        tk.Label(bar, text='red = poor', bg='#000000', fg='#ff0000').pack(side='right', padx=4)
        tk.Label(bar, text='orange = fair', bg='#000000', fg='#ffaa00').pack(side='right', padx=4)
        tk.Label(bar, text='green = good', bg='#000000', fg=GREEN).pack(side='right', padx=4)
        body = tk.Frame(self.top, bg='#050505')
        body.pack(fill='both', expand=True)
        self.items = []
        for i, (cid, name) in enumerate(CHART_DEFS):
            body.rowconfigure(i, weight=1, uniform='c')
            cell = tk.Frame(body, bg='#050505')
            cell.grid(row=i, column=0, sticky='nsew')
            lab = tk.Label(cell, text=name, bg='#000000', fg=RED, anchor='w', font=('TkFixedFont', 10, 'bold'))
            lab.pack(fill='x')
            cv = tk.Canvas(cell, bg='#080808', highlightthickness=0)
            cv.pack(fill='both', expand=True)
            cv.bind('<Configure>', lambda e: self.redraw())
            self.items.append((cid, name, lab, cv))
        body.columnconfigure(0, weight=1)
        self.top.protocol('WM_DELETE_WINDOW', self.close)
        self.mark_win()
        self.redraw()

    def alive(self):
        try:
            return bool(self.top.winfo_exists())
        except tk.TclError:
            return False

    def close(self):
        try:
            self.top.destroy()
        except tk.TclError:
            pass
        self.app.charts = None

    def mark_win(self):
        for sec, c in self.win_chips.items():
            c.set_on(sec == self.app.win)

    def set_win(self, sec):
        self.app.win = sec
        self.mark_win()
        self.redraw()

    def redraw(self):
        if not self.alive():
            return
        for item in self.items:
            self.draw(*item)

    def draw(self, cid, name, lab, cv):
        cv.delete('all')
        w = cv.winfo_width()
        h = cv.winfo_height()
        if w < 30 or h < 30:
            return
        d = self.app.series(cid)
        n = len(d)
        gap_ms = max(6000, 3 * self.app.win * 1000 / MAX_POINTS)
        now_ms = time.time() * 1000
        stale = now_ms - d[-1]['ts'] if n else 0
        if not n:
            txt = '--'
        elif stale > gap_ms:
            txt = 'NO DATA for ' + ago(stale / 1000) + ' (last ' + fmt_val(d[-1]['v']) + ')'
        else:
            txt = fmt_val(d[-1]['v'])
        lab.config(text=name + '  ' + txt)
        if n < 2:
            return
        vals = [p['v'] for p in d]
        lo = min(vals) - 3
        hi = max(vals) + 3
        px, py, pr = 44, 24, 14
        t0 = d[0]['ts']
        t1 = max(d[-1]['ts'], now_ms)
        span = (t1 - t0) or 1

        def X(i):
            return px + (d[i]['ts'] - t0) / span * (w - px - pr)

        def Y(v):
            return h - py - (v - lo) / (hi - lo) * (h - 2 * py)

        mono = ('TkFixedFont', 8)
        for g in range(4):
            gv = lo + (hi - lo) * g / 3
            gy = Y(gv)
            cv.create_line(px, gy, w - pr, gy, fill='#222222')
            cv.create_text(4, gy, text='%d' % round(gv), fill='#888888', anchor='w', font=mono)
        for k in range(5):
            tx = px + k * (w - px - pr) / 4
            label = '0 s' if k == 4 else '-' + ago(span / 1000 * (4 - k) / 4)
            anchor = 'w' if k == 0 else ('e' if k == 4 else 'center')
            cv.create_text(tx, h - 8, text=label, fill='#888888', anchor=anchor, font=mono)
        for e in self.app.cells:
            if e['first'] or e['ts'] < t0 or e['ts'] > t1:
                continue
            ex = px + (e['ts'] - t0) / span * (w - px - pr)
            cv.create_line(ex, 0, ex, h - py, fill=CELL_LINE, dash=(3, 3))
        for si in range(1, n):
            if d[si]['ts'] - d[si - 1]['ts'] > gap_ms:
                cv.create_rectangle(X(si - 1), 0, X(si), h - py, fill='#3a0808', outline='')
                continue
            col = self.app.chart_color(cid, (d[si - 1]['v'] + d[si]['v']) / 2)
            cv.create_line(X(si - 1), Y(d[si - 1]['v']), X(si), Y(d[si]['v']), fill=col, width=2)
        if stale > gap_ms:
            cv.create_rectangle(X(n - 1), 0, w - pr, h - py, fill='#3a0808', outline='')
            cv.create_text(max(X(n - 1) + 4, px), 12, text='NO DATA', fill='#ff5555', anchor='w', font=mono)
        drawn = []

        def free(x):
            return all(abs(q - x) >= 34 for q in drawn)

        def mark(i, up):
            x = X(i)
            y = Y(vals[i])
            s = fmt_val(vals[i])
            drawn.append(x)
            cv.create_oval(x - 2.5, y - 2.5, x + 2.5, y + 2.5, fill=YELLOW, outline='')
            tw = len(s) * 6
            lx = min(max(x - tw / 2, px), w - pr - tw + 8)
            if up:
                cv.create_text(lx, max(y - 6, 10), text=s, fill=YELLOW, anchor='sw', font=mono)
            else:
                cv.create_text(lx, y + 6, text=s, fill=YELLOW, anchor='nw', font=mono)

        imax = vals.index(max(vals))
        imin = vals.index(min(vals))
        mark(imax, True)
        if imin != imax:
            mark(imin, False)
        for i in range(1, n - 1):
            v = vals[i]
            if v > vals[i - 1] and v >= vals[i + 1] and free(X(i)):
                mark(i, True)
            elif v < vals[i - 1] and v <= vals[i + 1] and free(X(i)):
                mark(i, False)
        if free(X(n - 1)):
            mark(n - 1, vals[n - 1] >= vals[n - 2])


TRAFFIC_MS = 1000
TRAFFIC_BUCKET = 10
TRAFFIC_KEEP = 86400
TRAFFIC_RECENT = 600


def fmt_bytes(n):
    return '%.2f GB' % (n / 1e9) if n >= 1e9 else '%.1f MB' % (n / 1e6)


class TrafficLog:
    # rows: [time, sum of down MB/s, sum of up MB/s, samples, bytes down, bytes up]
    def __init__(self, app):
        self.app = app
        self.path = Path(CONFIG_PATH).with_name('.huawei_traffic.json')
        self.recent = collections.deque()
        self.rows = collections.deque()
        self.last = None
        self.busy = False
        self.error = ''
        self.saved_at = time.monotonic()
        try:
            for r in json.loads(self.path.read_text(encoding='utf-8')):
                if len(r) == 6 and all(finite(v) for v in r):
                    self.rows.append(r)
        except Exception:
            pass
        self.trim(time.time())

    def trim(self, now):
        while self.rows and self.rows[0][0] < now - TRAFFIC_KEEP:
            self.rows.popleft()
        while self.recent and self.recent[0][0] < now - TRAFFIC_RECENT:
            self.recent.popleft()

    def save(self):
        self.saved_at = time.monotonic()
        try:
            self.path.write_text(json.dumps(list(self.rows)), encoding='utf-8')
        except OSError:
            pass

    def poll(self):
        app = self.app
        if app.destroyed:
            return
        app.root.after(TRAFFIC_MS, self.poll)
        router = app.router
        if router is None or app.out:
            self.error = 'Log in to the router to see the traffic.'
            return self.changed()
        if not self.busy:
            self.busy = True
            app.bg(lambda: router.read_leaf('/api/monitoring/traffic-statistics'), self.on_data, self.on_error)

    def on_error(self, e):
        self.busy = False
        self.error = 'Traffic read failed: %s' % e
        self.changed()

    def on_data(self, m):
        self.busy = False
        # the router gives rates in bytes per second and totals in bytes
        down, up = num(m.get('currentdownloadrate')), num(m.get('currentuploadrate'))
        if not finite(down) or not finite(up):
            self.error = 'This router does not report the traffic speed.'
            return self.changed()
        self.error = ''
        now = time.time()
        total = (num(m.get('currentdownload')), num(m.get('currentupload')))
        moved = [0, 0]
        if all(finite(v) for v in total):
            if self.last:
                # a smaller counter means the router started a new connection
                moved = [t - l if t >= l else t for t, l in zip(total, self.last)]
            self.last = total
        down, up = down / 1e6, up / 1e6
        self.recent.append((now, down, up))
        row = self.rows[-1] if self.rows else None
        if row is None or now - row[0] >= TRAFFIC_BUCKET:
            self.rows.append([now, down, up, 1, moved[0], moved[1]])
        else:
            for i, v in enumerate((down, up, 1, moved[0], moved[1]), 1):
                row[i] += v
        self.trim(now)
        if time.monotonic() - self.saved_at >= 60:
            self.save()
        self.changed()

    def changed(self):
        w = self.app.traffic
        if w and w.alive():
            w.redraw()


class TrafficWindow:
    VIEWS = [('DOWNLOAD', GREEN), ('UPLOAD', CELL_LINE)]

    def __init__(self, app):
        self.app = app
        self.win = 60
        self.top = tk.Toplevel(app.root, class_=APP_CLASS)
        self.top.title('Router traffic')
        centra(self.top, 1000, 540)
        self.top.configure(bg='#050505')
        bar = tk.Frame(self.top, bg='#000000')
        bar.pack(fill='x')
        tk.Label(bar, text='Window:', bg='#000000', fg='#888888').pack(side='left', padx=(8, 4), pady=6)
        self.win_chips = {}
        for sec, label in [(60, '1 min'), (600, '10 min'), (3600, '1 h'), (21600, '6 h'), (86400, '24 h')]:
            c = Chip(bar, label, lambda v=sec: self.set_win(v))
            c.pack(side='left', padx=2)
            self.win_chips[sec] = c
        Chip(bar, 'CSV', self.save_csv).pack(side='left', padx=(16, 2))
        self.info = tk.Label(bar, text='', bg='#000000', fg='#ffaa00')
        self.info.pack(side='right', padx=10)
        self.totals = tk.Label(self.top, text='', bg='#111111', fg=YELLOW, anchor='w', padx=10,
                               font=('TkFixedFont', 12, 'bold'))
        self.totals.pack(fill='x')
        body = tk.Frame(self.top, bg='#050505')
        body.pack(fill='both', expand=True)
        body.columnconfigure(0, weight=1)
        self.views = []
        for i, (name, color) in enumerate(self.VIEWS):
            body.rowconfigure(i, weight=1, uniform='t')
            cell = tk.Frame(body, bg='#050505')
            cell.grid(row=i, column=0, sticky='nsew')
            lab = tk.Label(cell, text=name, bg='#000000', fg=color, anchor='w', font=('TkFixedFont', 12, 'bold'))
            lab.pack(fill='x', padx=4)
            cv = tk.Canvas(cell, bg='#080808', highlightthickness=0)
            cv.pack(fill='both', expand=True)
            cv.bind('<Configure>', lambda e: self.redraw())
            self.views.append((i, name, color, lab, cv))
        self.set_win(60)

    def alive(self):
        try:
            return bool(self.top.winfo_exists())
        except tk.TclError:
            return False

    def set_win(self, sec):
        self.win = sec
        for k, c in self.win_chips.items():
            c.set_on(k == sec)
        self.redraw()

    def save_csv(self):
        rows = [[datetime.fromtimestamp(r[0]).strftime('%Y-%m-%d %H:%M:%S'), round(r[1] / r[3], 3),
                 round(r[2] / r[3], 3), int(r[4]), int(r[5])] for r in self.app.tlog.rows]
        if not rows:
            return self.app.set_status('No traffic samples yet.', 'warn')
        if self.app.write_csv('traffic', ['time', 'down_MB_s', 'up_MB_s', 'down_bytes', 'up_bytes'], rows):
            self.app.set_status('Traffic log saved: %d rows.' % len(rows), 'ok')

    def points(self):
        now = time.time()
        frm = now - self.win
        log = self.app.tlog
        if self.win <= TRAFFIC_RECENT:
            return [p for p in log.recent if p[0] >= frm], 5
        # long windows: group the rows so that about 300 points are drawn
        width = max(TRAFFIC_BUCKET, self.win / 300)
        groups = {}
        for r in log.rows:
            if r[0] >= frm:
                g = groups.setdefault(int(r[0] // width), [0, 0, 0, 0])
                for i, v in enumerate((r[0] * r[3], r[1], r[2])):
                    g[i] += v
                g[3] += r[3]
        return [(g[0] / g[3], g[1] / g[3], g[2] / g[3]) for g in groups.values()], 3 * width

    def peak(self, col, shown):
        # long windows draw averages: take the peak from the 10 s rows instead
        if self.win <= TRAFFIC_RECENT:
            return shown
        frm = time.time() - self.win
        return max((r[col + 1] / r[3] for r in self.app.tlog.rows if r[0] >= frm), default=shown)

    def redraw(self):
        if not self.alive():
            return
        now = time.time()
        rows = self.app.tlog.rows
        down = sum(r[4] for r in rows if r[0] >= now - self.win)
        up = sum(r[5] for r in rows if r[0] >= now - self.win)
        label = next(c.cget('text') for k, c in self.win_chips.items() if k == self.win)
        text = 'Data in %s: down %s, up %s, total %s' % (label, fmt_bytes(down), fmt_bytes(up), fmt_bytes(down + up))
        if self.win != TRAFFIC_KEEP:
            text += '   |   24 h total %s' % fmt_bytes(sum(r[4] + r[5] for r in rows if r[0] >= now - TRAFFIC_KEEP))
        self.totals.config(text=text)
        self.info.config(text=self.app.tlog.error)
        pts, gap = self.points()
        for view in self.views:
            self.draw(pts, gap, *view)

    def draw(self, pts, gap, col, name, color, lab, cv):
        now = time.time()
        d = [(p[0], p[col + 1]) for p in pts]
        vals = [v for _, v in d]
        text = name + '  ---'
        if d:
            last = self.app.tlog.recent[-1] if self.app.tlog.recent else None
            text = '%s  %s MB/s   avg %.2f  peak %.2f' % (
                name, '%.2f' % last[col + 1] if last and now - last[0] < 3 else '---', sum(vals) / len(vals), self.peak(col, max(vals)))
        lab.config(text=text)
        cv.delete('all')
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 60 or h < 60:
            return
        px, py, pr = 48, 18, 14
        hi = max(vals + [0.1]) * 1.1

        def X(t):
            return w - pr - (now - t) / self.win * (w - px - pr)

        def Y(v):
            return h - py - v / hi * (h - 2 * py)

        mono = ('TkFixedFont', 8)
        for g in range(4):
            gv = hi * g / 3
            cv.create_line(px, Y(gv), w - pr, Y(gv), fill='#222222')
            cv.create_text(4, Y(gv), text='%.3g' % gv, fill='#888888', anchor='w', font=mono)
        for k in range(5):
            label = 'now' if k == 4 else '-' + ago(self.win * (4 - k) / 4)
            anchor = 'w' if k == 0 else ('e' if k == 4 else 'center')
            cv.create_text(px + k * (w - px - pr) / 4, h - 7, text=label, fill='#888888', anchor=anchor, font=mono)
        for a, b in zip(d, d[1:]):
            if b[0] - a[0] < gap:
                cv.create_line(X(a[0]), Y(a[1]), X(b[0]), Y(b[1]), fill=color, width=2)


class App:
    def __init__(self, root):
        self.root = root
        self.cfg = load_config()
        self.q = queue.Queue()
        self.router = None
        self.router_host = None
        self.out = True
        self.auto_off = False
        self.auto_tries = 0
        self.last_auto = 0
        self.out_tick = 0
        self.busy = False
        self.login_busy = False
        self.loaded = False
        self.watch = False
        self.watch_timer = None
        self.timer = None
        self.destroyed = False
        self.plmn = None
        self.imei = ''
        self.cur = {'enb': None, 'cid': None, 'pci': ''}
        self.hide = bool(self.cfg.get('hide', True))
        self.alarm = self.cfg.get('alarm')
        if not finite(self.alarm if isinstance(self.alarm, (int, float)) else None):
            self.alarm = None
        self.a5 = bool(self.cfg.get('a5', False))
        self.low = {}
        self.alarm_msg = ''
        self.no5 = 0
        self.seen5 = False
        self.hist = []
        self.cells = []
        self.cell_key = None
        self.log = []
        self.win = 600
        self.charts = None
        self.traffic = None
        self.pdel = False
        self.presets = [p for p in self.cfg.get('presets', [])
                        if isinstance(p, dict) and isinstance(p.get('n'), str) and isinstance(p.get('v'), str)][:MAX_PRESETS]
        lc = self.cfg.get('last_cfg')
        self.last_cfg = lc if isinstance(lc, dict) else None
        self.val = {}
        self.bars = {}
        self.chips = {}
        self.build()
        self.apply_hide()
        self.render_presets()
        self.render_cells()
        self.set_alarm_btn()
        self.set_a5_btn()
        self.set_session_btn()
        self.auto = AutoBoot(self, True if '--autoboot' in sys.argv[1:] else False if '--no-autoboot' in sys.argv[1:] else None)
        self.auto.button()
        self.root.after(AB_STEP_MS, self.auto.step)
        if not self.host_var.get().strip():
            self.set_status('Type the router address and password, then press LOGIN.', 'warn')
        self.root.protocol('WM_DELETE_WINDOW', self.on_close)
        self.root.after(50, self.drain)
        self.schedule(300)
        self.root.after(HEARTBEAT_MS, self.heartbeat)
        self.tlog = TrafficLog(self)
        self.root.after(TRAFFIC_MS, self.tlog.poll)

    def store(self):
        self.cfg['host'] = self.host_var.get().strip()
        self.cfg['remember'] = bool(self.rem_var.get())
        if self.rem_var.get() and self.pw_var.get():
            self.cfg['pw'] = self.pw_var.get()
        else:
            self.cfg.pop('pw', None)
        self.cfg['presets'] = self.presets
        self.cfg['alarm'] = self.alarm
        self.cfg['a5'] = self.a5
        self.cfg['hide'] = self.hide
        self.cfg['last_cfg'] = self.last_cfg
        self.auto.save_into(self.cfg)
        if not save_config(self.cfg):
            self.set_status('Could not write the settings file: ' + str(CONFIG_PATH), 'warn')

    def bg(self, fn, ok=None, err=None):
        def run():
            try:
                res = fn()
            except Exception as e:
                self.q.put((err, e))
            else:
                self.q.put((ok, res))
        threading.Thread(target=run, daemon=True).start()

    def drain(self):
        if self.destroyed:
            return
        try:
            while True:
                cb, val = self.q.get_nowait()
                if cb:
                    try:
                        cb(val)
                    except Exception:
                        traceback.print_exc()
        except queue.Empty:
            pass
        self.root.after(50, self.drain)

    def box(self, parent, title, col, color=RED):
        f = tk.Frame(parent, bg=BOX, highlightbackground=LINE, highlightthickness=1)
        f.grid(row=0, column=col, sticky='nsew', padx=4, pady=4)
        parent.columnconfigure(col, weight=1, uniform='b')
        tk.Label(f, text=title.upper(), bg=BOX, fg=color, font=('TkDefaultFont', 9, 'bold'), anchor='w').pack(fill='x', padx=8, pady=(4, 2))
        inner = tk.Frame(f, bg=BOX)
        inner.pack(fill='both', expand=True, padx=8, pady=(0, 4))
        return inner

    def kv(self, parent, label, key, wrap=0):
        row = tk.Frame(parent, bg=BOX)
        row.pack(fill='x', pady=1)
        tk.Label(row, text=label, bg=BOX, fg=FG).pack(side='left')
        v = tk.Label(row, text='---', bg=BOX, fg=GREEN, font=('TkDefaultFont', 9, 'bold'), anchor='e', justify='right', wraplength=wrap)
        v.pack(side='right')
        self.val[key] = v
        return v

    def metric_box(self, parent, title, grp, col):
        inner = self.box(parent, title, col)
        for key, lab, lo, hi, unit, g in METRICS:
            if g != grp:
                continue
            self.kv(inner, lab, key)
            b = Bar(inner)
            b.pack(fill='x', pady=(2, 6))
            self.bars[key] = b
        self.kv(inner, 'QUALITY', 'q_' + grp)

    def build(self):
        r = self.root
        r.title('Huawei CPE Band Manager v' + VERSION)
        centra(r, 1366, 630)
        r.configure(bg=BG)
        top = tk.Frame(r, bg=BG)
        top.pack(fill='x', padx=10, pady=(4, 0))
        tk.Label(top, text='ROUTER', bg=BG, fg='#888888').pack(side='left')
        self.host_var = tk.StringVar(value=self.cfg.get('host', ''))
        e = tk.Entry(top, textvariable=self.host_var, width=22, bg='#000000', fg=GREEN, insertbackground=GREEN, font=('TkFixedFont', 10))
        e.pack(side='left', padx=(4, 12))
        tk.Label(top, text='PASSWORD', bg=BG, fg='#888888').pack(side='left')
        self.pw_var = tk.StringVar(value=self.cfg.get('pw', '') if self.cfg.get('remember') else '')
        pw = tk.Entry(top, textvariable=self.pw_var, show='•', width=22, bg='#000000', fg=GREEN, insertbackground=GREEN, font=('TkFixedFont', 10))
        pw.pack(side='left', padx=(4, 8))
        pw.bind('<Return>', lambda ev: self.do_login())
        self.rem_var = tk.BooleanVar(value=bool(self.cfg.get('remember')))
        tk.Checkbutton(top, text='remember password (plain text)', variable=self.rem_var, bg=BG, fg='#aaaaaa',
                       selectcolor='#000000', activebackground=BG, activeforeground='#aaaaaa', highlightthickness=0,
                       command=self.store).pack(side='left', padx=(0, 12))
        self.session_btn = Btn(top, 'LOGIN', '#00aa66', self.on_session, width=8)
        self.session_btn.pack(side='left')
        tip(self.session_btn, 'Log in to or out of the router.')
        self.alarm_lbl = tk.Label(top, text='', bg='#dd2222', fg='#ffffff', font=('TkDefaultFont', 9, 'bold'), anchor='w', padx=8, pady=1)
        grid = tk.Frame(r, bg=BG)
        grid.pack(fill='x', padx=6)
        self.metric_box(grid, '4G signal', 'g4', 0)
        self.metric_box(grid, '5G signal', 'g5', 1)
        hw = self.box(grid, 'Hardware', 2, YELLOW)
        for lab, key in [('MOD', 'model'), ('ANT', 'ant'), ('SW', 'sw'), ('HW', 'hw'), ('IMEI', 'imei')]:
            self.kv(hw, lab, key, 150)
        btns = tk.Frame(hw, bg=BOX)
        btns.pack(fill='x', pady=(4, 0))
        spec = [
            ('SUGGEST', '#660066', self.do_suggest), ('TRAFFIC', '#004488', self.open_traffic),
            ('OOKLA', '#004488', lambda: webbrowser.open('https://www.speedtest.net')),
            ('CHARTS', '#ff6600', self.open_charts), ('CSV', '#006666', self.save_signal_csv),
            ('ALARM', '#aa0066', self.alarm_cfg), ('ALERT 5G', '#aa6600', self.toggle_a5),
            ('AI', '#663399', self.open_ai), ('HIDE', '#335577', self.toggle_hide),
            ('AUTOBOOT', '#883300', lambda: self.auto.open()),
            ('RESET', '#666600', self.reset_defaults),
            ('REBOOT', '#bb0000', self.do_reboot), ('EXIT', '#444444', self.on_close),
        ]
        self.btn = {}
        for i, (label, bg, cmd) in enumerate(spec):
            b = Btn(btns, label, bg, cmd, width=9)
            b.grid(row=i // 3, column=i % 3, sticky='ew', padx=2, pady=1)
            self.btn[label] = b
            tip(b, TIPS[label])
        for c in range(3):
            btns.columnconfigure(c, weight=1, uniform='bt')
        self.alarm_btn = self.btn['ALARM']
        self.a5_btn = self.btn['ALERT 5G']
        self.hide_btn = self.btn['HIDE']
        cb = self.box(grid, 'Cell & bands', 3)
        for lab, key in [('ENB', 'enb'), ('CELL', 'cell'), ('PCI', 'pci'), ('CFG', 'cfg'), ('ACT', 'act')]:
            self.kv(cb, lab, key, 215)
        self.val['act'].config(height=2, anchor='ne')
        for w in self.val['act'].master.pack_slaves():
            w.pack_configure(anchor='n')
        pbtns = tk.Frame(cb, bg=BOX)
        pbtns.pack(fill='x', pady=(8, 0))
        pspec = [
            ('N78', '#ff0000', lambda: self.set_input('1,3,7,n78'), '#ffffff'),
            ('4G', '#0066ff', lambda: self.set_input('1,3,7,20,32'), '#ffffff'),
            ('AUTO', '#008000', lambda: self.set_input('AUTO'), '#ffffff'),
            ('SET', '#22bb22', self.apply_bands, '#000000'),
            ('UNDO', '#885555', self.undo, '#ffffff'),
        ]
        for i, (label, bg, cmd, fg) in enumerate(pspec):
            b = Btn(pbtns, label, bg, cmd, fg=fg, width=5)
            tip(b, TIPS[label])
            b.grid(row=i // 3, column=i % 3, sticky='ew', padx=2, pady=1)
        for c in range(3):
            pbtns.columnconfigure(c, weight=1, uniform='pb')
        self.inp_var = tk.StringVar()
        inp = tk.Entry(cb, textvariable=self.inp_var, bg='#000000', fg=GREEN, insertbackground=GREEN, font=('TkFixedFont', 10))
        inp.pack(fill='x', pady=(8, 0))
        inp.bind('<Return>', lambda ev: self.apply_bands())
        self.inp_var.trace_add('write', lambda *a: self.sync_chips())
        tk.Label(cb, text='e.g. 1,3,n78   (empty = AUTO)', bg=BOX, fg='#666666', anchor='w').pack(fill='x')
        self.status = tk.Label(r, text='', bg='#111111', fg=FG, anchor='w', justify='left', padx=10, pady=2)
        self.status.pack(fill='x', pady=(4, 0))
        self.status.bind('<Configure>', lambda ev: self.status.config(wraplength=max(200, ev.width - 20)))
        leg = tk.Frame(r, bg='#111111')
        leg.pack(fill='x')
        tk.Label(leg, text='SINR:', bg='#111111', fg=FG, font=('TkDefaultFont', 9, 'bold')).pack(side='left', padx=(10, 6), pady=1)
        for txt, col in [('>20 excellent', GREEN), ('13-20 good', YELLOW), ('0-13 fair', 'orange'), ('<0 poor', '#ff5555')]:
            tk.Label(leg, text=txt, bg='#111111', fg=col).pack(side='left', padx=6)
        link = tk.Label(leg, text='GitHub', bg='#111111', fg='#22bb22', cursor='hand2')
        link.pack(side='right', padx=10)
        link.bind('<Button-1>', lambda ev: webbrowser.open(GITHUB_URL))
        self.preset_row = self.row(r, 'MY')
        self.chip_row('4G FDD', [('B%d' % b, str(b)) for b in FDD])
        self.chip_row('4G TDD', [('B%d' % b, str(b)) for b in TDD])
        nr = self.chip_row('5G NR', [('N%d' % b, 'n%d' % b) for b in NRB])
        clear = Chip(nr, 'CLEAR', lambda: self.set_input(''), bg='#444444', fg='#ffffff')
        clear.pack(side='left', padx=2)
        tip(clear, 'Empty the band input.')
        cl = self.row(r, 'CELL LOG')
        cell_csv = Chip(cl, 'CSV', self.save_cell_csv)
        cell_csv.pack(side='left', padx=2)
        tip(cell_csv, 'Save the cell log to a CSV file.')
        box = tk.Frame(r, bg=BOX)
        box.pack(fill='both', expand=True)
        bar = SlimScroll(box, lambda *a: self.celllog.yview(*a))
        bar.pack(side='right', fill='y')
        self.celllog = tk.Text(box, height=8, bg=BOX, fg='#cccccc', font=('TkFixedFont', 9), state='disabled',
                               highlightthickness=0, bd=0, padx=10, pady=4, wrap='none')
        self.celllog.pack(side='left', fill='both', expand=True)
        self.celllog.config(yscrollcommand=bar.set)

    def row(self, parent, label):
        f = tk.Frame(parent, bg=BG, highlightbackground='#222222', highlightthickness=0)
        f.pack(fill='x', padx=10, pady=1)
        tk.Label(f, text=label, bg=BG, fg='#aaaaaa', width=8, anchor='w').pack(side='left')
        inner = tk.Frame(f, bg=BG)
        inner.pack(side='left', fill='x')
        return inner

    def chip_row(self, label, items):
        inner = self.row(self.root, label)
        for text, band in items:
            c = Chip(inner, text, lambda b=band: self.toggle_band(b))
            c.band = band
            c.pack(side='left', padx=2)
            self.chips[band] = c
        return inner

    def set_status(self, msg, kind=''):
        col = {'ok': GREEN, 'err': '#ff5555', 'warn': '#ffaa00'}.get(kind, FG)
        self.status.config(text=msg or '', fg=col)
        self.set_session_btn()

    def set_session_btn(self):
        if hasattr(self, 'session_btn'):
            self.session_btn.set('LOGIN' if self.out else 'LOGOUT', '#00aa66' if self.out else '#775555')

    def sync_chips(self):
        s = set(tokens(self.inp_var.get()))
        for band, chip in self.chips.items():
            chip.set_on(norm_token(band) in s)

    def set_input(self, v):
        self.inp_var.set(v)

    def toggle_band(self, b):
        raw = self.inp_var.get().strip()
        cur = [] if raw.upper() == 'AUTO' else [x for x in re.split(r'[\s,;]+', raw) if x]
        key = norm_token(b)
        idx = -1
        for k, x in enumerate(cur):
            if norm_token(x) == key:
                idx = k
        if idx == -1:
            cur.append(b)
        else:
            cur.pop(idx)
        self.set_input(','.join(cur))

    def render_presets(self):
        for w in self.preset_row.winfo_children():
            w.destroy()
        for i, p in enumerate(self.presets):
            if self.pdel:
                c = Chip(self.preset_row, '✕ ' + p['n'], lambda i=i: self.preset_del(i), bg='#aa0000', fg='#ffffff')
            else:
                c = Chip(self.preset_row, p['n'], lambda i=i: self.preset_use(i))
            c.pack(side='left', padx=2)
        save = Chip(self.preset_row, 'SAVE', self.preset_save)
        save.pack(side='left', padx=2)
        tip(save, 'Save the bands in the input as a preset.')
        if self.presets:
            dele = Chip(self.preset_row, 'DONE' if self.pdel else 'DEL', self.preset_toggle)
            dele.pack(side='left', padx=2)
            tip(dele, 'Leave delete mode.' if self.pdel else 'Delete saved presets.')

    def preset_save(self):
        v = self.inp_var.get().strip()
        p = parse_bands(v)
        if p['errors']:
            return self.set_status('; '.join(p['errors']), 'err')
        if p['auto'] or (not p['lte'] and not p['nr']):
            return self.set_status('Type the bands to save first.', 'warn')
        name = simpledialog.askstring('Preset', 'Name for this preset:', initialvalue=v[:12], parent=self.root)
        if name is None:
            return
        name = name.strip()[:16]
        if not name:
            return
        idx = -1
        for i, x in enumerate(self.presets):
            if x['n'] == name:
                idx = i
        if idx == -1 and len(self.presets) >= MAX_PRESETS:
            return self.set_status('Preset limit reached (%d): delete one first.' % MAX_PRESETS, 'err')
        if idx == -1:
            self.presets.append({'n': name, 'v': v})
        else:
            self.presets[idx]['v'] = v
        self.store()
        self.render_presets()
        self.set_status('Preset "' + name + '" saved.', 'ok')

    def preset_use(self, i):
        if i >= len(self.presets):
            return
        p = self.presets[i]
        self.set_input(p['v'])
        self.set_status('Preset "' + p['n'] + '" loaded in the input. Press SET to apply.', 'ok')

    def preset_del(self, i):
        if i >= len(self.presets):
            return
        n = self.presets.pop(i)['n']
        if not self.presets:
            self.pdel = False
        self.store()
        self.render_presets()
        self.set_status('Preset "' + n + '" deleted.', 'ok')

    def preset_toggle(self):
        self.pdel = not self.pdel
        self.render_presets()
        self.set_status('Delete mode: click a red preset to delete it, then press DONE.' if self.pdel else '', 'warn' if self.pdel else '')

    def set_alarm(self, msg):
        if msg == self.alarm_msg:
            return
        self.alarm_msg = msg
        if msg:
            self.alarm_lbl.config(text='⚠ ' + msg)
            self.alarm_lbl.pack(side='left', padx=(8, 0))
            self.root.title('⚠ ALERT · Huawei CPE Band Manager v' + VERSION)
            self.root.tk.call('bell', '-nice')
            if not notifica(msg):
                self.set_status('Notifica di sistema non disponibile.', 'warn')
        else:
            self.alarm_lbl.pack_forget()
            self.root.title('Huawei CPE Band Manager v' + VERSION)

    def set_alarm_btn(self):
        self.alarm_btn.set('ALARM ' + ('off' if self.alarm is None else '<' + fmt_val(self.alarm)))

    def set_a5_btn(self):
        self.a5_btn.set('ALERT 5G ' + ('on' if self.a5 else 'off'))

    def toggle_a5(self):
        self.a5 = not self.a5
        self.no5 = 0
        self.seen5 = False
        self.store()
        if not self.a5:
            self.set_alarm('')
        self.set_a5_btn()
        self.set_status(('5G alert on: warns if 5G is lost for %d s or the cell/band changes %d+ times in %s.' %
                         (LOSS5G_SECONDS, CELLCHG_MAX, dur(CELLCHG_WINDOW))) if self.a5 else '5G alert off.', 'ok')

    def alarm_cfg(self):
        r = simpledialog.askstring('Alarm', 'Warn when the SINR stays below this value (dB) for %d s.\nType off to disable.' % ALARM_SECONDS,
                                   initialvalue='5' if self.alarm is None else fmt_val(self.alarm), parent=self.root)
        if r is None:
            return
        r = r.strip().replace(',', '.')
        if re.fullmatch(r'(?i)(off|no)?', r):
            self.alarm = None
        elif re.fullmatch(r'-?\d+(\.\d+)?', r):
            self.alarm = float(r)
        else:
            return self.set_status('Invalid threshold: type a number or off.', 'err')
        self.low = {}
        self.store()
        self.set_alarm('')
        self.set_alarm_btn()
        self.set_status('SINR alarm off.' if self.alarm is None else
                        'SINR alarm on: below %s dB for %d s.' % (fmt_val(self.alarm), ALARM_SECONDS), 'ok')

    def eval_alarm(self, nums):
        if self.watch or (self.alarm is None and not self.a5):
            self.low = {}
            self.no5 = 0
            return self.set_alarm('')
        now = time.time() * 1000
        msgs = []
        if self.alarm is not None:
            for key, name in [('sinr', '4G'), ('nsinr', '5G')]:
                v = nums.get(key)
                if finite(v) and v < self.alarm:
                    if not self.low.get(key):
                        self.low[key] = now
                    el = js_round((now - self.low[key]) / 1000)
                    if el >= ALARM_SECONDS:
                        msgs.append('%s SINR %s dB, below %s dB for %s' % (name, fmt_val(v), fmt_val(self.alarm), dur(el)))
                else:
                    self.low[key] = 0
        else:
            self.low = {}
        if self.a5:
            if finite(nums.get('nrsrp')) or finite(nums.get('nsinr')):
                self.seen5 = True
                self.no5 = 0
            elif self.seen5:
                if not self.no5:
                    self.no5 = now
                e5 = js_round((now - self.no5) / 1000)
                if e5 >= LOSS5G_SECONDS:
                    msgs.append('5G lost for ' + dur(e5))
            n = len([c for c in self.cells if not c['first'] and c['ts'] >= now - CELLCHG_WINDOW * 1000])
            if n >= CELLCHG_MAX:
                msgs.append('%d cell/band changes in the last %s' % (n, dur(CELLCHG_WINDOW)))
        self.set_alarm(' | '.join(msgs))

    def reset_defaults(self):
        if not messagebox.askyesno('Reset', 'Restore the default settings?\n\nSINR alarm, 5G alert, hidden data and auto reboot are reset.\nRouter address, password and presets are kept.', parent=self.root):
            return
        if self.auto.win is not None and self.auto.win.winfo_exists():
            self.auto.win.destroy()
        self.alarm = None
        self.a5 = False
        self.hide = True
        self.low = {}
        self.no5 = 0
        self.seen5 = False
        self.auto.opt = dict(AB_DEFAULTS)
        self.auto.force = None
        self.auto.reset()
        self.auto.button()
        self.set_alarm('')
        self.set_alarm_btn()
        self.set_a5_btn()
        self.apply_hide()
        self.store()
        self.set_status('Default settings restored.', 'ok')
        dark_dialog('Reset', 'Default settings restored.', self.root)

    def toggle_hide(self):
        self.hide = not self.hide
        self.store()
        self.apply_hide()

    def apply_hide(self):
        self.hide_btn.set('SHOW' if self.hide else 'HIDE')
        self.render_imei()
        self.render_cellinfo()
        self.render_cells()

    def render_imei(self):
        if not self.imei:
            self.val['imei'].config(text='---')
        else:
            self.val['imei'].config(text=('••••••••' + self.imei[-4:]) if self.hide else self.imei)

    def render_cellinfo(self):
        enb = self.cur['enb']
        cid = self.cur['cid']
        pci = self.cur['pci']
        e = self.val['enb']
        e.unbind('<Button-1>')
        e.config(cursor='', font=('TkDefaultFont', 9, 'bold'), fg=GREEN)
        if enb is None:
            e.config(text='---')
        elif self.hide:
            e.config(text='••••••')
        else:
            e.config(text=str(enb))
            if self.plmn:
                url = 'https://www.lteitaly.it/it/internal/map.php#bts=' + self.plmn + '.' + str(enb)
                e.config(cursor='hand2', fg=CELL_LINE, font=('TkDefaultFont', 9, 'bold underline'))
                e.bind('<Button-1>', lambda ev: webbrowser.open(url))
        self.val['cell'].config(text='---' if cid is None else ('••••••••' if self.hide else str(cid)))
        self.val['pci'].config(text=(pci or '---') if not self.hide or not pci else '•••')

    def render_cells(self):
        t = self.celllog
        top = t.yview()[0]
        t.config(state='normal')
        t.delete('1.0', 'end')
        if not self.cells:
            t.insert('end', 'No samples yet.')
        elif self.hide:
            t.insert('end', 'Hidden (press SHOW to display the cell log).')
        else:
            lines = []
            for c in reversed(self.cells):
                lines.append('%s  ENB %s  PCI %s  %s  (%s)' % (c['time'][11:], '-' if c['enb'] == '' else c['enb'],
                                                              c['pci'] or '-', c['act'] or '-',
                                                              'start' if c['first'] else '+'.join(c['chg'])))
            t.insert('end', '\n'.join(lines))
        t.config(state='disabled')
        t.yview_moveto(top)

    def track_cell(self, enb, pci, act):
        if enb == '' and not pci and not act:
            return
        key = '%s|%s|%s' % (enb, pci, act)
        if key == self.cell_key:
            return
        prev = self.cells[-1] if self.cells else None
        chg = []
        if prev:
            if prev['enb'] != enb:
                chg.append('ENB')
            if prev['pci'] != pci:
                chg.append('PCI')
            if prev['act'] != act:
                chg.append('BAND')
        self.cell_key = key
        self.cells.append({'ts': time.time() * 1000, 'time': local_stamp(), 'enb': enb, 'pci': pci,
                           'act': act, 'first': prev is None, 'chg': chg})
        if len(self.cells) > MAX_CELLS:
            self.cells.pop(0)
        self.render_cells()

    def log_row(self, nums, enb, pci, act):
        self.log.append([local_stamp()] + [('' if not finite(nums[m[0]]) else fmt_val(nums[m[0]])) for m in METRICS] +
                        [enb, pci or '', act])
        if len(self.log) > MAX_LOG:
            self.log.pop(0)

    def push_hist(self, nums):
        now = time.time() * 1000
        cut = now - HIST_SECONDS * 1000
        self.hist.append({'ts': now, 'n': nums})
        while self.hist and self.hist[0]['ts'] < cut:
            self.hist.pop(0)

    def series(self, cid):
        frm = time.time() * 1000 - self.win * 1000
        pts = [{'v': h['n'][cid], 'ts': h['ts']} for h in self.hist if h['ts'] >= frm and finite(h['n'].get(cid))]
        if len(pts) <= MAX_POINTS:
            return pts
        bw = self.win * 1000 / MAX_POINTS
        out = []
        cur = None

        def flush():
            out.append({'v': round(cur['s'] / cur['c'], 1), 'ts': cur['t'] / cur['c']})

        for p in pts:
            b = int((p['ts'] - frm) // bw)
            if cur and cur['b'] != b:
                flush()
                cur = None
            if not cur:
                cur = {'b': b, 's': 0, 't': 0, 'c': 0}
            cur['s'] += p['v']
            cur['t'] += p['ts']
            cur['c'] += 1
        if cur:
            flush()
        return out

    def chart_color(self, cid, v):
        if cid in ('sinr', 'nsinr'):
            return '#00ff00' if v >= 13 else ('#ffaa00' if v >= 0 else '#ff0000')
        for m in METRICS:
            if m[0] == cid:
                p = pct(v, m[2], m[3])
                return '#ff0000' if p < 40 else ('#ffaa00' if p < 75 else '#00ff00')
        return '#00ff00'

    def open_charts(self):
        if self.charts and self.charts.alive():
            self.charts.top.lift()
            return
        self.charts = ChartWindow(self)

    def open_traffic(self):
        if self.traffic and self.traffic.alive():
            self.traffic.top.lift()
            return
        self.traffic = TrafficWindow(self)

    def set_quality(self, grp, sinr):
        if not finite(sinr):
            q = ('---', GREEN)
        elif sinr > 20:
            q = ('EXCELLENT', GREEN)
        elif sinr >= 13:
            q = ('GOOD', YELLOW)
        elif sinr >= 0:
            q = ('FAIR', 'orange')
        else:
            q = ('POOR', '#ff5555')
        self.val['q_' + grp].config(text=q[0], fg=q[1])
        if grp == 'g4':
            self.icon_sinr = sinr
        else:
            set_icon(self.root, self.icon_sinr, sinr)

    def schedule(self, ms=POLL_MS):
        if self.destroyed:
            return
        if self.out:
            set_icon(self.root)
        if self.timer:
            self.root.after_cancel(self.timer)
        self.timer = self.root.after(ms, self.tick)

    def ensure_router(self):
        host = self.host_var.get().strip()
        if not host:
            return None
        if self.router is None or self.router_host != host:
            self.router = Router(host)
            self.router_host = host
            self.loaded = False
        return self.router

    def tick(self):
        self.timer = None
        if self.destroyed:
            return
        if self.busy or self.login_busy:
            return self.schedule()
        if self.charts and self.charts.alive():
            self.charts.redraw()
        if self.out:
            if (not self.auto_off and self.host_var.get().strip() and self.pw_var.get() and self.auto_tries < 3
                    and time.time() - self.last_auto > 30):
                self.last_auto = time.time()
                self.auto_tries += 1
                self.set_status('Logging in automatically (attempt %d/3)…' % self.auto_tries, 'warn')
                self.do_login(True)
                return self.schedule()
            self.out_tick += 1
            if self.out_tick % 5 == 0 and self.ensure_router():
                router = self.router
                self.busy = True

                def check():
                    return leaf(router.api('/api/user/state-login'))

                def ok(st):
                    self.busy = False
                    if st.get('state') == '0':
                        self.out = False
                        self.set_status('Logged in again.', 'ok')
                    self.schedule()

                def fail(e):
                    self.busy = False
                    self.schedule()
                self.bg(check, ok, fail)
                return
            return self.schedule()
        router = self.ensure_router()
        if router is None:
            return self.schedule()
        self.busy = True
        self.bg(router.signal, self.on_signal, self.on_signal_err)

    def on_signal_err(self, e):
        self.busy = False
        msg = str(e)
        if re.search(r'\b(125002|100003)\b', msg):
            self.out = True
            self.out_tick = 0
            self.set_status('Logged out (' + msg + '). Type the password above and press LOGIN.', 'warn')
        elif not self.watch:
            self.set_status('Signal read failed: ' + msg, 'err')
        self.schedule()

    def on_signal(self, m):
        self.busy = False
        if self.out:
            return self.schedule()
        self.load_static()
        sig = sig_raw(m)
        nums = {}
        for key, lab, lo, hi, unit, grp in METRICS:
            v = num(sig.get(key))
            nums[key] = v
            self.val[key].config(text=fmt(v, unit))
            p = pct(v, lo, hi)
            self.bars[key].set(p, '#ff0000' if p < 40 else ('#ffaa00' if p < 75 else '#00ff00'))
        self.set_quality('g4', nums['sinr'])
        self.set_quality('g5', nums['nsinr'])
        self.push_hist(nums)
        self.eval_alarm(nums)
        try:
            cid = int(m.get('cell_id'))
        except (TypeError, ValueError):
            cid = None
        enb = cid // 256 if cid is not None else ''
        if cid is not None:
            self.cur['enb'] = enb
            self.cur['cid'] = cid
        pci = m.get('pci') or ''
        self.cur['pci'] = pci
        self.render_cellinfo()
        band = re.sub(r'@\d+', '', m.get('band')) if m.get('band') else ''
        nrband = pick(m, ['nrband', 'nr_band'])
        act = ' + '.join([x for x in [band, nrband] if x])
        self.val['act'].config(text=act or '---')
        self.track_cell(enb, pci, act)
        self.log_row(nums, enb, pci, act)
        if self.charts and self.charts.alive():
            self.charts.redraw()
        self.schedule()

    def load_static(self):
        if self.loaded or self.router is None:
            return
        self.loaded = True
        router = self.router

        def work():
            out = {'info': None, 'ant': None, 'plmn': None}
            try:
                out['info'] = leaf(router.api('/api/device/information'))
            except Exception:
                pass
            try:
                out['ant'] = leaf(router.api('/api/device/antenna_type'))
            except Exception:
                pass
            try:
                out['plmn'] = leaf(router.api('/api/net/current-plmn'))
            except Exception:
                pass
            return out

        self.bg(work, self.on_static)

    def on_static(self, out):
        m = out['info']
        if not m or m.get('_error'):
            self.loaded = False
        else:
            self.refresh_cfg()
            self.val['model'].config(text=m.get('devicename') or '---')
            self.val['sw'].config(text=m.get('softwareversion') or '---')
            self.val['hw'].config(text=m.get('hardwareversion') or '---')
            self.imei = m.get('imei') or ''
            self.render_imei()
        a = out['ant']
        if a:
            self.val['ant'].config(text=('EXT' if a.get('antenna1type') == '1' else 'INT') + '/' +
                                   ('EXT' if a.get('antenna2type') == '1' else 'INT'))
        p = out['plmn']
        if p and re.fullmatch(r'\d{5,6}', p.get('numeric') or ''):
            self.plmn = p['numeric']
            self.render_cellinfo()

    def refresh_cfg(self):
        router = self.router
        if router is None:
            return

        def ok(c):
            self.val['cfg'].config(text=describe(c['lte'], c['nr']))

        def fail(e):
            self.val['cfg'].config(text='?')
        self.bg(router.net_mode, ok, fail)

    def heartbeat(self):
        if self.destroyed:
            return
        if not self.out and not self.login_busy and self.router is not None:
            self.bg(self.router.heartbeat)
        self.root.after(HEARTBEAT_MS, self.heartbeat)

    def on_session(self):
        if self.out:
            self.do_login()
        else:
            self.do_logout()

    def do_login(self, auto=False):
        if self.login_busy:
            return
        host = self.host_var.get().strip()
        pw = self.pw_var.get()
        if not host:
            return self.set_status('Type the router address first.', 'warn')
        if not pw:
            return self.set_status('Type the router password in the password field first.', 'warn')
        if not auto:
            self.auto_off = False
            self.auto_tries = 0
        router = self.ensure_router()
        self.login_busy = True
        self.set_status('Login: contacting the router…', 'warn')

        def ok(user):
            self.login_busy = False
            self.out = False
            self.auto_tries = 0
            self.auto_off = False
            self.store()
            self.set_status(('Logged in again automatically as ' if auto else 'Logged in as ') + user + '.', 'ok')
            self.refresh_cfg()
            self.schedule(200)

        def fail(e):
            self.login_busy = False
            if isinstance(e, AlreadyLoggedIn):
                self.out = False
                self.set_status('Login failed: already logged in', 'warn')
                return
            if isinstance(e, AuthFailed):
                if auto:
                    self.auto_off = True
                self.cfg.pop('pw', None)
                save_config(self.cfg)
            suffix = ''
            if auto and isinstance(e, AuthFailed):
                suffix = ' - automatic re-login disabled'
            elif auto:
                suffix = ' (automatic attempt %d/3)' % self.auto_tries
            self.set_status('Login failed: ' + str(e) + suffix, 'err')

        self.bg(lambda: router.login(pw), ok, fail)

    def do_logout(self):
        if self.login_busy or self.router is None:
            return
        router = self.router

        def ok(_):
            self.out = True
            self.auto_off = True
            self.set_status('Logged out. Automatic re-login is off until you press LOGIN.', 'ok')

        def fail(e):
            self.set_status('Logout failed: ' + str(e), 'err')
        self.bg(router.logout, ok, fail)

    def do_suggest(self):
        rsrp = num(self.val['rsrp'].cget('text'))
        sinr = num(self.val['sinr'].cget('text'))
        self.set_input(suggest(rsrp, sinr))
        self.set_status('Suggestion based on the band you are currently on. Review it, then press SET.', 'warn')

    def apply_bands(self):
        if self.router is None or self.out:
            return self.set_status('Log in to the router first.', 'warn')
        if self.watch:
            return self.set_status('A change is still being verified, please wait.', 'warn')
        p = parse_bands(self.inp_var.get())
        if p['errors']:
            return self.set_status('; '.join(p['errors']), 'err')
        if not p['auto'] and not p['lte'] and not p['nr']:
            return self.set_status('No band selected. Type AUTO (or leave empty) to reset.', 'err')
        if not p['auto'] and p['lte'] and all(b in SDL_BANDS for b in p['lte']):
            return self.set_status('Only downlink-only LTE bands selected (e.g. B32): add at least one FDD/TDD band.', 'err')
        if p['auto']:
            label = 'AUTO'
        else:
            label = ('B' + ',B'.join(str(b) for b in p['lte']) if p['lte'] else '') + \
                (' ' if p['lte'] and p['nr'] else '') + ('n' + ',n'.join(str(b) for b in p['nr']) if p['nr'] else '')
        router = self.router

        def read():
            try:
                return router.net_mode()
            except Exception:
                return None

        self.bg(read, lambda prev: self.confirm_apply(p, label, prev))

    def confirm_apply(self, p, label, prev):
        msg = 'Apply ' + label + '?'
        if not p['auto']:
            msg += '\n\nLTE: ' + ('locked to B' + ',B'.join(str(b) for b in p['lte']) if p['lte'] else 'automatic')
            msg += '\nNR (5G): ' + ('locked to n' + ',n'.join(str(b) for b in p['nr']) if p['nr'] else 'automatic')
        msg += '\n\nIf no signal is detected within %d s the previous configuration is restored automatically (keep this window open).' % WATCHDOG_SECONDS
        if not prev:
            msg += '\n\nWARNING: the current configuration could not be read; rollback will go to AUTO.'
        if not messagebox.askyesno('Apply bands', msg, parent=self.root):
            return
        cfg = {
            'mode': (prev or {}).get('mode') or '00',
            'nb': (prev or {}).get('nb') or NETBAND_ALL,
            'lte': LTE_AUTO if (p['auto'] or not p['lte']) else bands_to_mask(p['lte']),
            'nr': None if not (prev and prev.get('nr')) else (NR_AUTO if (p['auto'] or not p['nr']) else bands_to_mask(p['nr'])),
        }
        if p['auto']:
            cfg['mode'] = '00'
        self.last_cfg = prev
        self.store()
        self.set_status('Sending…', 'warn')
        router = self.router
        self.bg(lambda: router.post_net_mode(cfg), lambda _: self.start_watchdog(prev, label),
                lambda e: self.set_status('Apply failed: ' + str(e), 'err'))

    def start_watchdog(self, prev, label):
        t0 = time.time()
        self.watch = True
        router = self.router

        def poll():
            if self.destroyed:
                return
            el = js_round(time.time() - t0)

            def check():
                try:
                    return has_signal(leaf(router.api('/api/device/signal')))
                except Exception:
                    return False

            def after(ok):
                if self.destroyed:
                    return
                if ok and el >= WATCHDOG_MIN_WAIT:
                    self.watch = False
                    self.set_status('Active: ' + label, 'ok')
                    self.refresh_cfg()
                    return
                if el >= WATCHDOG_SECONDS:
                    self.set_status('No signal after %d s: restoring previous configuration…' % WATCHDOG_SECONDS, 'err')
                    self.restore(prev, 5)
                    return
                self.set_status('Applied "%s". Verifying signal… %d s to automatic rollback (keep this window open)' %
                                (label, WATCHDOG_SECONDS - el), 'warn')
                self.watch_timer = self.root.after(3000, poll)

            self.bg(check, after)

        poll()

    def restore(self, prev, tries):
        router = self.router

        def ok(_):
            self.watch = False
            self.set_status('Previous configuration restored.', 'warn')
            self.refresh_cfg()

        def fail(e):
            if tries > 0 and not self.destroyed:
                self.watch_timer = self.root.after(4000, lambda: self.restore(prev, tries - 1))
            else:
                self.watch = False
                self.set_status('Automatic restore failed (' + str(e) + '). Use UNDO or reboot the router.', 'err')
        self.bg(lambda: router.post_net_mode(prev or {'mode': '00'}), ok, fail)

    def undo(self):
        if self.router is None or self.out:
            return self.set_status('Log in to the router first.', 'warn')
        if self.watch:
            return self.set_status('A change is still being verified, please wait.', 'warn')
        if not self.last_cfg:
            return self.set_status('Nothing to undo.', 'warn')
        router = self.router
        prev = self.last_cfg

        def ok(_):
            self.set_status('Previous configuration restored.', 'ok')
            self.refresh_cfg()
        self.bg(lambda: router.post_net_mode(prev), ok, lambda e: self.set_status('Undo failed: ' + str(e), 'err'))

    def do_reboot(self):
        if self.router is None or self.out:
            return self.set_status('Log in to the router first.', 'warn')
        if not messagebox.askyesno('Reboot', 'Reboot the router?', parent=self.root):
            return
        self.bg(self.router.reboot, lambda _: self.set_status('Rebooting…', 'warn'),
                lambda e: self.set_status('Reboot failed: ' + str(e), 'err'))

    def write_csv(self, name, head, rows):
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)
        default = name + '-' + local_stamp().replace(':', '-').replace(' ', '-') + '.csv'
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension='.csv', initialfile=default,
                                            filetypes=[('CSV', '*.csv'), ('All files', '*.*')])
        if not path:
            return False
        Path(path).write_text(buf.getvalue(), encoding='utf-8')
        return True

    def save_signal_csv(self):
        if not self.log:
            return self.set_status('No samples yet: log in and wait a few seconds.', 'warn')
        head = ['time'] + [m[0] for m in METRICS] + ['enb', 'pci', 'band']
        if self.write_csv('signal', head, self.log):
            self.set_status('CSV saved: %d samples.' % len(self.log), 'ok')

    def save_cell_csv(self):
        if not self.cells:
            return self.set_status('No cell changes logged yet.', 'warn')
        rows = [[c['time'], c['enb'], c['pci'], c['act'], 'start' if c['first'] else '+'.join(c['chg'])] for c in self.cells]
        if self.write_csv('cells', ['time', 'enb', 'pci', 'band', 'change'], rows):
            self.set_status('Cell log saved: %d entries.' % len(self.cells), 'ok')

    def ai_stats(self, key, ms):
        frm = time.time() * 1000 - ms
        v = [h['n'][key] for h in self.hist if h['ts'] >= frm and finite(h['n'].get(key))]
        if not v:
            return 'n/a'
        return 'min %s, avg %s, max %s (%d samples)' % (fmt_val(min(v)), fmt_val(round(sum(v) / len(v), 1)), fmt_val(max(v)), len(v))

    def ai_text(self):
        def t(k):
            return self.val[k].cget('text')
        lang = (locale.getlocale()[0] or os.environ.get('LANG', '') or 'en').split('.')[0].replace('_', '-')
        if lang.upper() in ('C', 'POSIX', ''):
            lang = 'en'
        r = ['Router: %s, antennas %s' % (t('model'), t('ant')),
             'Band configuration (LTE | NR): ' + t('cfg'),
             'Active bands now: ' + t('act'),
             'eNB %s, cell %s, PCI %s' % (self.cur['enb'] if self.cur['enb'] is not None else '---',
                                         self.cur['cid'] if self.cur['cid'] is not None else '---',
                                         self.cur['pci'] or '---'), '',
             'Current signal:']
        for m in METRICS:
            r.append('  %s: %s' % (m[1], t(m[0])))
        r += ['', 'Last 10 minutes:']
        for m in METRICS:
            r.append('  %s (%s): %s' % (m[1], m[4], self.ai_stats(m[0], 600000)))
        r += ['', 'Recent cell/band changes (newest last):']
        for c in self.cells[-10:]:
            r.append('  %s ENB %s PCI %s %s (%s)' % (c['time'], '-' if c['enb'] == '' else c['enb'], c['pci'] or '-',
                                                    c['act'] or '-', 'start' if c['first'] else '+'.join(c['chg'])))
        prompt = ('You analyse the 4G/5G signal of a Huawei 5G CPE router for a non-technical person. '
                  'Reply in the language of this locale (' + lang + '), plain text only (no markdown, no asterisks), at most 12 short lines. '
                  'Say if the signal is good, so-so or bad (SINR above 20 excellent, 13-20 good, 0-13 fair, below 0 poor). '
                  'Point out what is weak or unstable (frequent cell changes, low SINR). '
                  'Then suggest at most one or two band combinations to try with the SET button, written like 1,3,7,n78, with one simple reason each. '
                  'Remember that 5G (n bands) depends on an LTE band, that B32 is downlink only, and that AUTO is a valid choice. '
                  'If the data is missing or too short, say so instead of guessing.')
        return prompt + '\n\nData:\n' + '\n'.join(r)

    def open_ai(self):
        text = self.ai_text()
        top = tk.Toplevel(self.root, class_=APP_CLASS)
        top.title('Signal report for AI')
        centra(top, 1366, 630)
        top.configure(bg='#050505')
        bar = tk.Frame(top, bg='#000000')
        bar.pack(fill='x')
        msg = tk.Label(bar, text='Press COPY, then paste it into an AI chat', bg='#000000', fg='#888888')
        txt = tk.Text(top, bg='#080808', fg=GREEN, font=('TkFixedFont', 10), wrap='word', bd=0, padx=10, pady=10)

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update()
            msg.config(text='Copied! Now paste it into the AI chat.')

        Btn(bar, 'COPY', '#22bb22', copy, fg='#000000', width=8).pack(side='left', padx=8, pady=8)
        Btn(bar, 'OPEN GEMINI', '#1a1a1a', lambda: webbrowser.open('https://gemini.google.com/app'), width=14).pack(side='left', pady=8)
        msg.pack(side='right', padx=10)
        txt.pack(fill='both', expand=True)
        txt.insert('1.0', text)
        self.set_status('Report window opened: press COPY and paste it into an AI chat.', 'ok')

    def on_close(self):
        if self.watch and not messagebox.askyesno(
                'Close', 'A band change is still being verified. Closing now disables the automatic rollback.\n\nClose anyway?',
                parent=self.root):
            return
        self.destroyed = True
        self.store()
        self.tlog.save()
        if self.watch_timer:
            try:
                self.root.after_cancel(self.watch_timer)
            except Exception:
                pass
        self.root.destroy()


def icon_level(sinr):
    if not finite(sinr):
        return 0, '#333333'
    if sinr > 20:
        return 4, GREEN
    if sinr >= 13:
        return 3, YELLOW
    if sinr >= 0:
        return 2, '#ffa500'
    return 1, RED


def set_icon(root, sinr=None, nsinr=None):
    level, color = icon_level(sinr)
    color5 = icon_level(nsinr)[1]
    if getattr(root, 'icon_state', None) == (level, color5):
        return
    root.icon_state = (level, color5)
    img = tk.PhotoImage(master=root, width=64, height=64)
    img.put('#000000', to=(0, 0, 64, 64))
    img.put(color5, to=(6, 0, 58, 9))
    for i, h in enumerate((14, 25, 36, 47)):
        x = 6 + i * 14
        img.put(color if i < level else '#333333', to=(x, 60 - h, x + 10, 60))
    root.iconphoto(True, img)


def main():
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('huawei.bandmanager')
        except Exception:
            pass
    try:
        root = tk.Tk(className=APP_CLASS)
    except tk.TclError as e:
        errore_avvio('Impossibile aprire la finestra (serve un ambiente grafico): %s' % e)
    set_icon(root)
    app = App(root)
    if '--icona' in sys.argv[1:] or app.auto.opt['mini']:
        root.iconify()
    root.mainloop()


if __name__ == '__main__':
    main()
