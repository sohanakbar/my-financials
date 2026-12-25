"""Reads the encrypted history file made by the phone app, from a file or straight off the phone's Download folder over USB."""
import base64, gzip, hashlib, io, json, os, re, shutil, subprocess, unicodedata

from aesgcm import BadKey, unseal
from vault import Bad

# Windows shows a phone as a folder that ordinary file functions can't open, so this asks Explorer to copy one file out of it.
SCRIPT = r'''
$ErrorActionPreference='Stop'; $sh=New-Object -ComObject Shell.Application; $seen=$false; $store=$false; $best=$null
foreach($d in $sh.NameSpace(17).Items()){ if($d.Path -notmatch 'usb#|usb\\|vid_'){continue}; $seen=$true
  foreach($s in $d.GetFolder.Items()){ $store=$true; if(-not $s.IsFolder){continue}; $f=$s.GetFolder.ParseName('Download'); if(-not $f){continue}
    foreach($i in $f.GetFolder.Items()){ if($i.Name -like 'My Financials 20*' -and (-not $best -or $i.Name -gt $best.Name)){$best=$i} } } }
if(-not $seen){ # plugged in, but set to something other than file transfer?
  $u=@(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'USB\*' } | ForEach-Object { "$($_.FriendlyName)" })
  if($u -match 'Remote NDIS'){'TETHER';exit}; if($u -match 'SAMSUNG Mobile|ADB Interface|Android'){'NOSTORAGE';exit}; 'NOPHONE';exit }
if(-not $store){'NOSTORAGE';exit}; if(-not $best){'NOFILE';exit}
$sh.NameSpace($env:MF_TO).CopyHere($best,1044); $last=-1
for($n=0;$n -lt 80;$n++){ Start-Sleep -Milliseconds 250; $g=Get-ChildItem -LiteralPath $env:MF_TO -File | Select-Object -First 1
  if($g -and $g.Length -gt 0){ if($g.Length -eq $last){'OK';exit}; $last=$g.Length } }
'NOCOPY'
'''
WHY = {"NOPHONE": "I can't see your phone. Connect it with the USB cable and unlock it.",
       "TETHER": "Your phone is connected, but it's sharing its internet instead of its files. On the phone, open the USB notification and choose \"Transferring files\".",
       "NOSTORAGE": "Your phone is connected but isn't sharing files. On the phone, open the USB notification and choose \"Transferring files\".",
       "NOFILE": "There's nothing from the phone yet. In the phone app, tap the laptop button at the top right, then \"Save the file\".",
       "NOCOPY": "The file didn't copy. Unlock the phone and try again."}


def from_usb(folder):
    to = os.path.join(folder, "from-phone")
    shutil.rmtree(to, ignore_errors=True)
    os.makedirs(to)
    try:
        cmd = base64.b64encode(SCRIPT.encode("utf-16-le")).decode()
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-STA", "-EncodedCommand", cmd], capture_output=True, text=True,
                           timeout=60, creationflags=subprocess.CREATE_NO_WINDOW, env={**os.environ, "MF_TO": to})
        out = (r.stdout.strip().splitlines() or ["NOCOPY"])[-1]
        if out != "OK":
            raise Bad(WHY.get(out, WHY["NOCOPY"]))
        with open(os.path.join(to, os.listdir(to)[0]), "rb") as f:
            return f.read(8_000_000)
    except (subprocess.TimeoutExpired, OSError):
        raise Bad(WHY["NOCOPY"])
    finally:
        shutil.rmtree(to, ignore_errors=True)


def clean(code):
    return re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKC", code).upper())


def read(blob, code):
    if blob[:4] != b"MFP1" or len(blob) < 60:
        raise Bad("That isn't a file from the phone app.")
    key = hashlib.pbkdf2_hmac("sha256", clean(code).encode(), blob[4:20], 200_000)
    try:
        z = unseal(key, blob[20:32] + blob[-16:] + blob[32:-16], b"my-financials-phone")
    except BadKey:
        raise Bad("The code doesn't match. Check it on the phone, under Send to laptop.")
    with gzip.GzipFile(fileobj=io.BytesIO(z)) as g:
        text = g.read(20_000_001)
    if len(text) > 20_000_000:
        raise Bad("That file is too large.")
    p = json.loads(text)
    if not isinstance(p, dict) or p.get("v") != 1 or not isinstance(p.get("list"), list):
        raise Bad("Update both apps, then try again.")
    return p
