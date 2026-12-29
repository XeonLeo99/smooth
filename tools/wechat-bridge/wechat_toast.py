#!/usr/bin/env python
"""Send a Windows Toast that lands in the notification database,
so Smooth (which reads wpndatabase.db) can show it in the pill.

Registered under WeChat's own Start-Menu shortcut identity so Smooth
resolves the sender to the WeChat app and shows its real icon
(instead of a letter fallback for an unknown bridge name).

Usage:
  python wechat_toast.py "标题" "正文"
"""
import sys, glob

SHORTCUT = r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\微信\微信.lnk"

def _shortcut_path() -> str:
    import os
    if os.path.isfile(SHORTCUT):
        return SHORTCUT
    for p in glob.glob(r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\*\*.lnk"):
        try:
            import win32com.client
            sc = win32com.client.Dispatch("WScript.Shell").CreateShortcut(p)
            if 'Weixin.exe' in (sc.TargetPath or ''):
                return p
        except Exception:
            continue
    return SHORTCUT

def send_toast(title: str, body: str) -> bool:
    try:
        from win11toast import toast
    except ImportError:
        print("win11toast not installed", file=sys.stderr)
        return False
    # app_id = shortcut path makes Windows file the toast under WeChat's
    # identity; Smooth then maps it to the installed WeChat app + icon.
    toast(title, body, app_id=_shortcut_path(), duration="short")
    return True

if __name__ == "__main__":
    title = sys.argv[1] if len(sys.argv) > 1 else "微信"
    body = sys.argv[2] if len(sys.argv) > 2 else "测试通知"
    ok = send_toast(title, body)
    print("sent" if ok else "failed")
