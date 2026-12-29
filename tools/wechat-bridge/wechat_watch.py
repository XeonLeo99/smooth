#!/usr/bin/env python
"""WeChat 4.x new-message forwarder for Smooth: sound-gated.

WeChat PC does not post toasts with message text to the Windows
notification database Smooth reads, so this bridge forwards new
incoming messages as toasts under WeChat's own shortcut identity
(see wechat_toast.py).

Trigger: the Weixin.exe audio-session peak (the message notification
sound). Only when a spike is seen does it read the session list once
and toast that incoming message. No spike -> no toast, so your own
sends and 公众号/silent refreshes never toast.

Baseline: at startup we snapshot the list WITHOUT toasting, so
history never replays.

Usage:
  pip install uiautomation pycaw win11toast pywin32
  python wechat_watch.py
"""
import os, sys, time, subprocess

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import uiautomation as auto
from pycaw.pycaw import AudioUtilities, IAudioMeterInformation as Meter

POLL_SEC = 0.25          # audio polling interval
SPIKE = 0.08             # peak above this counts as a notification sound
COOLDOWN = 2.0           # ignore further spikes for this long after a toast

def weixin_peak():
    try:
        for s in AudioUtilities.GetAllSessions():
            try:
                name = s.Process.name() if s.Process else ''
            except Exception:
                name = ''
            if name.lower() == 'weixin.exe':
                try:
                    return s._ctl.QueryInterface(Meter).GetPeakValue()
                except Exception:
                    return 0.0
    except Exception:
        pass
    return 0.0

def find_wechat_window():
    try:
        w = auto.WindowControl(ClassName='mmui::MainWindow', Name='微信')
        if w.Exists(2):
            return w
    except Exception:
        pass
    return None

def snapshot(win):
    lst = win.ListControl(AutomationId='session_list')
    if not lst.Exists(1):
        return {}
    out = {}
    for it in lst.GetChildren():
        aid = it.AutomationId or ''
        name = aid[len('session_item_'):] if aid.startswith('session_item_') else (it.Name or '').split('\n')[0]
        out[name] = it.Name or ''
    return out

import re as _re
_COUNT_RE = _re.compile(r'^\[\d+条\]\s*')

def _is_time(s):
    return bool(s) and s.replace(':', '').replace('.', '').isdigit()

def parse_row(name, full):
    lines = [ln.strip() for ln in full.splitlines() if ln.strip()]
    # Row layout: [nick, preview..., time, (消息免打扰)?]
    # preview lines may span several rows; the LAST content line is newest.
    cands = []
    for ln in lines[1:]:
        if ln in ('已置顶', '消息免打扰') or _is_time(ln):
            continue
        cands.append(ln)
    preview = cands[-1] if cands else ''
    # Strip a leading unread-count badge; "[3条] " alone means image/voice only.
    preview = _COUNT_RE.sub('', preview).strip()
    if preview.startswith('[') and preview.endswith(']'):
        preview = preview.strip('[]')
    if not preview:
        preview = '有新消息'
    return (f"微信 · {name}", preview[:200])

def send(title, body):
    if not body:
        return
    here = os.path.dirname(os.path.abspath(__file__))
    subprocess.run(
        [sys.executable, os.path.join(here, 'wechat_toast.py'), title, body],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"toast: {title} | {body[:60]}", flush=True)

def main():
    print('wechat_watch (sound-gated) starting...', flush=True)
    win = find_wechat_window()
    prev = snapshot(win) if win is not None else {}
    print(f'baseline sessions: {len(prev)}', flush=True)
    last_toast = 0.0
    armed = True  # must fall to silence before next spike counts
    while True:
        try:
            peak = weixin_peak()
            now = time.time()
            if peak < SPIKE * 0.5:
                armed = True
            if armed and peak >= SPIKE and (now - last_toast) >= COOLDOWN:
                armed = False
                # Sound heard: read the list once, toast the newest changed row.
                if win is None:
                    win = find_wechat_window()
                if win is not None:
                    cur = snapshot(win)
                    changed = [(n, f) for n, f in cur.items() if prev.get(n) != f]
                    # Prefer the topmost changed row that is not a DND-only refresh.
                    pick = None
                    for n, f in changed:
                        if '消息免打扰' in f and '消息免打扰' in (prev.get(n) or ''):
                            continue
                        pick = (n, f)
                        break
                    if pick:
                        t, b = parse_row(pick[0], pick[1])
                        send(t, b)
                        last_toast = now
                    prev = cur
            time.sleep(POLL_SEC)
        except Exception as e:
            print(f'poll error: {e}', flush=True)
            try:
                win = find_wechat_window()
                if win is not None:
                    prev = snapshot(win)
            except Exception:
                win = None
            time.sleep(2)

if __name__ == '__main__':
    main()
