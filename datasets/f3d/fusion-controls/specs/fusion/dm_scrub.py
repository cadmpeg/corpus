# SPDX-License-Identifier: CC0-1.0
# Strips local paths and account names from anything written to readback JSON.
import json, os, re
_DRIVE = re.compile(r'[A-Za-z]:(?:\\\\|\\|/)(?:[^\\/\n"\']+(?:\\\\|\\|/))*')
_names = None
def _get_names():
    global _names
    if _names is None:
        n = set()
        try:
            import adsk.core
            app = adsk.core.Application.get()
            for f in (lambda: app.currentUser.displayName, lambda: app.currentUser.userName, lambda: app.data.activeHub.name):
                try:
                    v = f()
                    if v and len(v) >= 4: n.add(v)
                except Exception: pass
        except Exception: pass
        for f in (lambda: os.getlogin(), lambda: os.environ.get('USERNAME'), lambda: os.path.basename(os.path.expanduser('~'))):
            try:
                v = f()
                if v and len(v) >= 4: n.add(v)
            except Exception: pass
        _names = sorted(n, key=len, reverse=True)
    return _names
def s(x):
    x = _DRIVE.sub('<local>/', x)
    for nm in _get_names():
        x = re.sub(re.escape(nm), '<redacted>', x, flags=re.I)
    return x
def scrub(o):
    if isinstance(o, str): return s(o)
    if isinstance(o, dict): return {(s(k) if isinstance(k, str) else k): scrub(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [scrub(v) for v in o]
    return o
def dump(obj, fp, **kw): return json.dump(scrub(obj), fp, **kw)
def dumps(obj, **kw): return json.dumps(scrub(obj), **kw)
