import os, threading, logging, re, traceback, json, secrets, time, base64, urllib.request, html, math
from datetime import datetime, timedelta, timezone
from flask import Flask, send_from_directory, jsonify, request
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters, ChatMemberHandler

# Premium emoji + color button. premium_emojis.py na thakleo bot crash korbe na,
# tokhon color button thakbe, shudhu premium icon asbe na.
try:
    from premium_emojis import EMOJI, pe, pbtn, collect_emoji_ids
except Exception as _pe_err:
    print(f"premium_emojis.py load fail, fallback button use hobe: {_pe_err}")
    EMOJI = {}
    _PE_FALLBACK = {'ghost': '🎭', 'profile': '👤', 'premium': '👑', 'admin': '👑', 'diamond': '💎', 'star': '⭐️', 'fire': '🔥', 'lightning': '⚡️', 'rocket': '🚀', 'robot': '🤖', 'ai': '🤖', 'sparkles': '✨', 'home': '🏠', 'menu': '📋', 'back': '↩️', 'next': '📤', 'search': '🔍', 'settings': '⚙️', 'help': '❓', 'support': '\U0001f6df', 'info': 'ℹ️', 'yes': '✔️', 'no': '❌', 'close': '❌', 'verified': '✅', 'add': '➕', 'remove': '➖', 'edit': '✏️', 'delete': '🗑', 'copy': '📑', 'refresh': '🔄', 'play': '▶️', 'pause': '⏸️', 'signal': '📈', 'chart_up': '📈', 'chart_down': '📉', 'up': '⬆️', 'down': '⬇️', 'direction': '🧭', 'asset': '📍', 'stats': '📊', 'win': '🏆', 'loss': '👎', 'pending': '⏳', 'time': '🕒', 'timer': '⏱️', 'date': '📅', 'sureshot': '✅', 'risky': '⚠️', 'warning': '⚠️', 'users': '👥', 'member': '👥', 'join': '👥', 'leave': '🚪', 'kick': '🚫', 'banned': '🚫', 'approved': '✅', 'suspended': '⏸️', 'id_card': '\U0001faaa', 'token': '🎫', 'key': '🔑', 'lock': '🔒', 'unlock': '🔓', 'shield': '🛡', 'wallet': '👛', 'card': '💳', 'deposit': '💳', 'payment': '💳', 'withdraw': '💱', 'exchange': '💱', 'receipt': '🧾', 'gift': '🎁', 'channel': '📣', 'telegram': '📨', 'chat': '💬', 'mail': '✉️', 'link': '🔗', 'website': '🌐', 'app': '🔳', 'phone': '📱', 'bell': '🔔', 'folder': '📁', 'storage': '🗃', 'backup': '☁️', 'photo': '🖼', 'camera': '📷', 'screenshot': '📷', 'video': '🎥', 'file': '📄', 'download': '⬇️', 'upload': '⬆️'}
    def pe(name):
        return _PE_FALLBACK.get(name, "")
    def pbtn(text, callback_data=None, url=None, style="primary", emoji=None):
        data = {"style": style} if style in ("primary", "success", "danger") else None
        return InlineKeyboardButton(text, callback_data=callback_data, url=url, api_kwargs=data)
    async def collect_emoji_ids(update, context):
        return

try:
    from quotex_api import signal_engine
except Exception:
    # Fake UP signal dewa jabe na. Engine na thakle WAIT dibe.
    class Dummy:
        def get_signal(self, pair="EURUSD", mode="FAST"):
            return {"signal": "WAIT", "direction": "WAIT", "pair": pair, "market": pair,
                    "price": None, "confidence": 0, "status": "DATA_UNAVAILABLE",
                    "reason": "Signal engine load hoy nai", "time_left": 60,
                    "remainingSeconds": 60, "real": False}
        def scan_all(self, mode="FAST"):
            return []
        def calc_signal(self, override_mode=None, pair="EURUSD"):
            return self.get_signal(pair, override_mode or "FAST")
    signal_engine = Dummy()

logging.basicConfig(level=logging.INFO)
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

def _safe_int(value, default=0):
    try:
        return int(str(value).strip())
    except Exception:
        digits = re.sub(r'[^0-9-]', '', str(value or ""))
        try:
            return int(digits) if digits not in ("", "-") else default
        except Exception:
            return default

ADMIN_ID = _safe_int(os.getenv("ADMIN_ID", "0"), 0)
AFFILIATE_LINK = os.getenv("AFFILIATE_LINK", "").strip()
WEBSITE_URL = os.getenv("WEBSITE_URL", "https://giogram-backend.onrender.com").strip().rstrip("/")
CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/premierghos").strip()
CHANNEL_USERNAME = "@premierghos"
ACADEMY_LINK = os.getenv("ACADEMY_LINK", "https://t.me/premierghos").strip()
APP_LINK = os.getenv("APP_LINK", "https://giogram-backend.onrender.com").strip().rstrip("/")
OWNER_FACE_DESCRIPTOR = os.getenv("OWNER_FACE_DESCRIPTOR", "").strip()

STORAGE_CHANNEL = _safe_int(os.getenv("STORAGE_BACKUP_CHANNEL", "-1005602291769"), -1005602291769)
SIGNAL_BACKUP_CHANNEL = _safe_int(os.getenv("SIGNAL_BACKUP_CHANNEL", "-1005933595004"), -1005933595004)
MEMBER_BACKUP_CHANNEL = _safe_int(os.getenv("MEMBER_BACKUP_CHANNEL", "-1006043429493"), -1006043429493)
PUBLIC_CHANNEL_ID = _safe_int(os.getenv("PUBLIC_CHANNEL_ID", "-1004329207274"), -1004329207274)
BACKUP_CHANNELS = {STORAGE_CHANNEL, SIGNAL_BACKUP_CHANNEL, MEMBER_BACKUP_CHANNEL}

PAIRS = ["EURUSD","GBPUSD","USDJPY","AUDUSD","USDCAD","USDCHF","NZDUSD","EURJPY","EURGBP","EURAUD","EURCAD","GBPJPY","GBPAUD","GBPCAD","AUDJPY","AUDCAD","CADJPY","CHFJPY","GBPCHF","EURCHF","AUDCHF","CADCHF","NZDJPY","EURNZD","GBPNZD","AUDNZD","NZDCAD","USDBRL","EURBRL","GBPBRL","USDMXN","USDINR","USDTRY","USDPKR","USDZAR","USDCOP","USDCLP","USDPEN","USDEGP","USDNGN","USDKES","USDPHP","USDTHB","USDVND","USDMYR","USDIDR","USDCNH","EURMXN"]

pending_custom_msg = {}
pending_search_user = {}
user_trader_map = {}
user_username_map = {}
pending_deposit_claims = {}

def esc(value):
    return html.escape(str(value if value is not None else ""), quote=False)

def bd_now():
    return datetime.now(timezone.utc) + timedelta(hours=6)

def bd_str(ts=None):
    if ts is None:
        return bd_now().strftime("%Y-%m-%d %H:%M:%S")
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(int(ts) + 6 * 3600))

async def safe_edit(q, text, reply_markup=None, parse_mode=None, disable_web_page_preview=None):
    # Photo message e edit_message_text kaj kore na, caption edit korte hoy.
    try:
        await q.edit_message_text(text, reply_markup=reply_markup, parse_mode=parse_mode,
                                  disable_web_page_preview=disable_web_page_preview)
        return
    except Exception:
        pass
    try:
        await q.edit_message_caption(caption=text, reply_markup=reply_markup, parse_mode=parse_mode)
        return
    except Exception:
        pass
    try:
        await q.message.reply_text(text, reply_markup=reply_markup, parse_mode=parse_mode,
                                   disable_web_page_preview=disable_web_page_preview)
    except Exception as e:
        logging.error(f"safe_edit fail: {e}")

# ---------------- Tokens: merge kore load, jate update e user na muche ----------------
TOKEN_FILE = "approved_tokens.json"
BACKUP_FILE = "approved_tokens_backup.json"
AUTOSAVE_FILE = "approved_tokens_autosave.json"

def _load_json_file(path):
    try:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as tf:
                d = json.load(tf)
                if isinstance(d, dict) and len(d) > 0:
                    return d
    except Exception as e:
        print(f"Load {path} fail: {e}")
    return {}

def _normalize_token_data(data):
    if not isinstance(data, dict):
        return data
    if "fullname" in data and "full_name" not in data:
        data["full_name"] = data.pop("fullname")
    if data.get("full_name") and not data.get("first_name"):
        data["first_name"] = data["full_name"]
    if data.get("first_name") and not data.get("full_name"):
        data["full_name"] = data["first_name"]
    if data.get("username"):
        data["username"] = str(data["username"]).lstrip("@").strip() or None
    if not data.get("status"):
        data["status"] = "active"
    if "suspended_at" not in data:
        data["suspended_at"] = None
    if not data.get("created_human") and data.get("created"):
        try:
            data["created_human"] = bd_str(int(data["created"]))
        except Exception:
            pass
    return data

approved_tokens = {}
def _merge_tokens(source):
    if not isinstance(source, dict):
        return
    for token, data in source.items():
        if isinstance(data, dict):
            approved_tokens[token] = _normalize_token_data(dict(data))

# Purono layer age, main file seshe. Main file er status tai final thakbe,
# kintu main e na thaka user backup/ENV theke fire asbe.
try:
    _env_json = os.getenv("APPROVED_TOKENS_JSON", "").strip()
    if _env_json:
        _merge_tokens(json.loads(_env_json))
except Exception as e:
    print(f"Load ENV tokens fail: {e}")
_merge_tokens(_load_json_file(AUTOSAVE_FILE))
_merge_tokens(_load_json_file(BACKUP_FILE))
_merge_tokens(_load_json_file(TOKEN_FILE))
print(f"STABLE: Tokens loaded: {len(approved_tokens)} merged from all layers")

def _push_tokens_to_github(data):
    try:
        token = os.getenv("GITHUB_TOKEN", "").strip()
        repo = os.getenv("GITHUB_REPO", "").strip()
        branch = os.getenv("GITHUB_BRANCH", "main").strip() or "main"
        if not token or not repo:
            return
        url = f"https://api.github.com/repos/{repo}/contents/{BACKUP_FILE}?ref={branch}"
        headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github+json"}
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as r:
                sha = json.loads(r.read().decode()).get("sha")
        except Exception:
            sha = None
        body = {"message": "Auto save tokens - suspend/unsuspend",
                "content": base64.b64encode(data.encode()).decode(), "branch": branch}
        if sha:
            body["sha"] = sha
        req2 = urllib.request.Request(url, data=json.dumps(body).encode(), method="PUT",
                                      headers={**headers, "Content-Type": "application/json"})
        with urllib.request.urlopen(req2, timeout=15) as r:
            print(f"GitHub auto-save OK: {r.status}")
    except Exception as e:
        print(f"GitHub auto-save fail: {e}")

def save_tokens():
    try:
        data = json.dumps(approved_tokens, indent=2)
        for _f in [TOKEN_FILE, BACKUP_FILE, AUTOSAVE_FILE]:
            try:
                with open(_f, 'w', encoding='utf-8') as tf:
                    tf.write(data)
            except Exception as e:
                print(f"Save {_f} fail: {e}")
        if len(approved_tokens) > 0:
            print(f"STABLE: Tokens saved: {len(approved_tokens)} to 3 files.")
            threading.Thread(target=_push_tokens_to_github, args=(data,), daemon=True).start()
    except Exception as e:
        logging.error(f"Token save fail {e}")

def get_tokens_backup_json():
    try:
        return json.dumps(approved_tokens, indent=2)
    except Exception:
        return "{}"

def create_premium_token(trader_id, user_id, amount, username=None, full_name=None, first_name=None):
    token = secrets.token_urlsafe(32)
    _uname = str(username).lstrip("@").strip() if username else None
    _name = full_name or first_name
    now = int(time.time())
    approved_tokens[token] = {
        "trader_id": str(trader_id),
        "user_id": str(user_id),
        "username": _uname or None,
        "full_name": str(_name) if _name else None,
        "first_name": str(_name) if _name else None,
        "amount": str(amount),
        "created": now,
        "created_human": bd_str(now),
        "approved_date": time.strftime("%d %b %Y", time.gmtime(now + 6 * 3600)),
        "member_since": time.strftime("%Y", time.gmtime(now + 6 * 3600)),
        "session": "London + New York",
        "status": "active",
        "suspended_at": None
    }
    save_tokens()
    return token

def suspend_premium_token(token):
    if token in approved_tokens:
        approved_tokens[token]["status"] = "suspended"
        approved_tokens[token]["suspended_at"] = int(time.time())
        save_tokens()
        return True
    return False

def unsuspend_premium_token(token):
    if token in approved_tokens:
        approved_tokens[token]["status"] = "active"
        approved_tokens[token]["suspended_at"] = None
        save_tokens()
        return True
    return False

def delete_premium_token(token):
    if token in approved_tokens:
        approved_tokens[token]["status"] = "deleted"
        approved_tokens[token]["deleted_at"] = int(time.time())
        save_tokens()
        return True
    return False

def get_all_premium_users():
    return [{"token": token, **data} for token, data in approved_tokens.items()
            if isinstance(data, dict) and data.get("status") != "deleted"]

def load_tokens():
    return get_all_premium_users()

def find_token_by_prefix(prefix):
    for t in approved_tokens.keys():
        if t.startswith(prefix):
            return t
    return None

def tokens_for_user(user_id):
    return [(tok, data) for tok, data in approved_tokens.items()
            if isinstance(data, dict) and str(data.get("user_id")) == str(user_id)]

# ---------------- Signals: restart eo ID/result thakbe ----------------
SIGNALS_FILE = "signals_backup.json"
signals = {}
signal_no = 0
signal_by_post = {}
processed_ids = set()
try:
    if os.path.exists(SIGNALS_FILE):
        with open(SIGNALS_FILE, 'r', encoding='utf-8') as _sf:
            _sd = json.load(_sf)
        if isinstance(_sd, dict):
            signals = _sd.get("signals", {}) if isinstance(_sd.get("signals"), dict) else {}
            signal_no = int(_sd.get("signal_no", 0) or 0)
            if signals:
                signal_no = max(signal_no, max(int(k) for k in signals.keys() if str(k).isdigit()))
            for _sid, _d in signals.items():
                if isinstance(_d, dict) and _d.get("post_message_id"):
                    signal_by_post[str(_d["post_message_id"])] = _sid
    print(f"SIGNALS: loaded {len(signals)}, last ID {signal_no:03d}")
except Exception as e:
    print(f"Signals load fail: {e}")
    signals, signal_no, signal_by_post = {}, 0, {}

def save_signals():
    try:
        with open(SIGNALS_FILE, 'w', encoding='utf-8') as _sf:
            json.dump({"signal_no": signal_no, "signals": signals}, _sf, indent=2)
    except Exception as e:
        print(f"Signals save fail: {e}")

# ---------------- Flask ----------------
flask_app = Flask(__name__, static_folder='.', static_url_path='')
BACKUP_KEY = os.getenv("BACKUP_KEY")
ADMIN_KEY = os.getenv("ADMIN_KEY")
FACE_KEY = os.getenv("FACE_KEY")

def _key_ok(given, expected):
    return bool(expected) and bool(given) and secrets.compare_digest(str(given), str(expected))

@flask_app.route("/api/backup-tokens", methods=["GET"])
def backup_tokens():
    if not _key_ok(request.headers.get("x-admin-key"), BACKUP_KEY):
        return r'''
<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Backup Tokens - GHOST</title>
<link href="https://fonts.googleapis.com/css2?family=Black+Ops+One&family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
*{margin:0;padding:0;box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{font-family:'Inter',sans-serif;color:#fff;min-height:100vh;background:#050816;overflow-x:hidden}
.mesh{position:fixed;inset:0;z-index:0;background:radial-gradient(600px 400px at 10% 5%,rgba(59,130,246,.6),transparent 60%),radial-gradient(700px 500px at 90% 15%,rgba(139,92,246,.5),transparent 60%),radial-gradient(600px 500px at 50% 95%,rgba(34,211,238,.45),transparent 60%)}
.wrap{position:relative;z-index:1;max-width:560px;margin:auto;padding:18px 14px 60px}
h1{font-family:'Black Ops One';font-size:30px;text-align:center;margin:8px 0 18px;letter-spacing:1px}
.glass{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.22);border-radius:26px;backdrop-filter:blur(32px) saturate(210%);-webkit-backdrop-filter:blur(32px) saturate(210%);box-shadow:0 20px 50px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.4);position:relative;overflow:hidden}
.key{width:100%;padding:16px 18px;border-radius:20px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.09);color:#fff;font-size:15px;outline:none}
.key::placeholder{color:rgba(255,255,255,.45)}
.btn-row{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}
.btn{position:relative;overflow:hidden;flex:1;min-width:110px;padding:14px 10px;border-radius:999px;border:1px solid rgba(255,255,255,.35);background:linear-gradient(135deg,rgba(255,255,255,.32),rgba(255,255,255,.08));color:#fff;font-weight:800;font-size:13px;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:8px;backdrop-filter:blur(32px) saturate(210%);transition:transform .3s cubic-bezier(.34,1.56,.64,1)}
.btn:active{transform:scale(.92)}
.btn svg{width:18px;height:18px;flex-shrink:0}
.btn-download{flex:1 1 100%;margin-top:12px;padding:17px;background:linear-gradient(135deg,#2563eb,#06b6d4 55%,#22d3ee);border:1px solid rgba(255,255,255,.5);font-size:15px}
.card{padding:18px;margin-top:16px}
.head{display:flex;gap:12px;align-items:center}
.avatar{width:52px;height:52px;border-radius:50%;display:grid;place-items:center;font-weight:900;font-size:18px;background:linear-gradient(135deg,#6366f1,#22d3ee);border:1px solid rgba(255,255,255,.4);flex-shrink:0}
.head b{font-size:15px}.head small{color:rgba(255,255,255,.65);display:block;margin-top:2px;font-size:12px}
.badge{margin-left:auto;font-size:11px;font-weight:800;color:#052e16;background:#86efac;padding:6px 10px;border-radius:999px;white-space:nowrap}
.meta{margin:12px 0;display:flex;flex-wrap:wrap;gap:6px}
.pill{font-size:11px;padding:6px 9px;border-radius:999px;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.14)}
pre{font-size:12px;line-height:1.65;white-space:pre-wrap;word-break:break-all;background:rgba(0,0,0,.32);border:1px solid rgba(255,255,255,.12);border-radius:16px;padding:14px;max-height:240px;overflow:auto}
.mini{display:flex;gap:8px;margin-top:12px}.mini .btn{padding:10px 8px;font-size:12px;min-width:0}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%) translateY(80px);opacity:0;transition:.35s cubic-bezier(.34,1.56,.64,1);padding:12px 18px;border-radius:999px;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.3);backdrop-filter:blur(32px) saturate(210%);font-size:13px;font-weight:700;z-index:99}
.toast.show{transform:translateX(-50%) translateY(0);opacity:1}
video{width:100%;max-width:360px;display:none;border-radius:20px;margin:14px auto;border:1px solid rgba(255,255,255,.3)}
#distBox{display:none;background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.20);border-radius:16px;padding:10px;margin:10px auto;max-width:360px;text-align:center;font-size:14px}
#out{text-align:center;margin:10px 0;font-size:14px;min-height:20px}
#nextBtn{display:none;margin:12px auto;padding:14px 44px;font-size:16px}
</style></head><body><div class="mesh"></div><div class="wrap">
<h1>WELCOME OWNER</h1>
<input class="key" id="keyInput" type="password" placeholder="ENTER KEY...." autocomplete="off">
<div class="btn-row">
  <button class="btn" onclick="go('view')">Show Backup</button>
  <button class="btn" onclick="go('view')">Face Scan</button>
</div>
<button class="btn btn-download" onclick="go('download')">Download Backup</button>
<video id="v" autoplay playsinline muted></video><div id="distBox"></div><div id="out"></div>
<button class="btn" id="nextBtn" onclick="nextStep()">Next</button>
<div id="list"></div>
</div><div class="toast" id="toast"></div>
<script src="https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15/dist/face-api.js"></script>
<script>
let tokens=[],pending='view',modelsLoaded=false,busy=false,stream=null,step=0,distTimer=null;
const steps=['Look Front And Press Next','Now Look Right And Press Next','Now Look Left And Press Next','Now Look Up And Press Finish'];
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
async function loadModels(){if(modelsLoaded)return;const U='https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15/model';await faceapi.nets.ssdMobilenetv1.loadFromUri(U);await faceapi.nets.faceLandmark68Net.loadFromUri(U);await faceapi.nets.faceRecognitionNet.loadFromUri(U);modelsLoaded=true}
async function go(mode){let key=document.getElementById('keyInput').value;if(!key){toastMsg('Please Enter Key');return}pending=mode;await face()}
async function face(){
  if(busy)return;busy=true;
  try{
    document.getElementById('out').innerHTML='Model Load Hocche...';await loadModels();
    let v=document.getElementById('v');v.style.display='block';document.getElementById('distBox').style.display='block';
    stream=await navigator.mediaDevices.getUserMedia({video:true});v.srcObject=stream;await v.play();
    step=0;
    if(distTimer)clearInterval(distTimer);
    distTimer=setInterval(async()=>{try{let d=await faceapi.detectSingleFace(v);if(!d){document.getElementById('distBox').innerHTML='Face Not Found';return}let ratio=d.box.width/(v.videoWidth||320);let distCm=Math.round(55*(0.35/ratio));let label=ratio<0.25?'Too Far - Aro Kache Aso':ratio>0.55?'Too Close - Ektu Dure Jao':'Perfect';document.getElementById('distBox').innerHTML='Distance: ~'+distCm+'cm - '+label}catch(e){}},800);
    document.getElementById('out').innerHTML=steps[0];
    let nb=document.getElementById('nextBtn');nb.style.display='flex';nb.disabled=false;nb.innerText='Next';
  }catch(e){document.getElementById('out').innerHTML='Camera / Model Error: '+esc(e.message||e)}
  busy=false;
}
async function nextStep(){
  if(busy)return;busy=true;
  let nb=document.getElementById('nextBtn');nb.disabled=true;
  try{
    let v=document.getElementById('v');
    let det=await faceapi.detectSingleFace(v).withFaceLandmarks().withFaceDescriptor();
    if(!det){document.getElementById('out').innerHTML='Face Mismatch - Face Not Found';return}
    let r=await fetch('/api/verify_face',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({descriptor:Array.from(det.descriptor)})});
    let j=await r.json();
    if(!j.match){document.getElementById('out').innerHTML='Face Mismatch - Match: '+(j.sim||0)+'%';return}
    step++;
    if(step<steps.length){document.getElementById('out').innerHTML='Match: '+j.sim+'% - '+steps[step];if(step===steps.length-1)nb.innerText='Finish';return}
    clearInterval(distTimer);document.getElementById('distBox').style.display='none';
    if(stream)stream.getTracks().forEach(t=>t.stop());
    v.style.display='none';nb.style.display='none';
    document.getElementById('out').innerHTML='Liveness OK - Loading Backup...';
    let key=document.getElementById('keyInput').value;
    let r2=await fetch('/api/backup-tokens',{headers:{'x-admin-key':key}});
    let txt=await r2.text();
    if(txt.trim().startsWith('<')){document.getElementById('out').innerHTML='Key Bhul!';return}
    let data=JSON.parse(txt);
    tokens=Array.isArray(data)?data:Object.entries(data).map(([k,v])=>({key:k,...v}));
    if(pending==='download'){
      let b=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});let a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='approved_tokens_backup.json';a.click();
      document.getElementById('out').innerHTML='Download Started!';toastMsg('All Backup Downloaded');
    }else{render();document.getElementById('out').innerHTML='';toastMsg('Backup Shown - '+tokens.length+' Tokens')}
  }catch(e){document.getElementById('out').innerHTML='Error: '+esc(e.message||e)}
  finally{busy=false;nb.disabled=false}
}
function render(){
  document.getElementById('list').innerHTML=tokens.map((t,i)=>{
    let fn=t.full_name||t.first_name||'User',amt=t.amount||'0',ch=t.created_human||'',un=t.username?('@'+String(t.username).replace(/^@/,'')):'-',tid=t.trader_id||'',uid=t.user_id||'',st=t.status||'active';
    let obj={trader_id:tid,user_id:uid,username:t.username||null,full_name:fn,amount:amt,created:t.created||0,created_human:ch,status:st,suspended_at:t.suspended_at||null};
    let pre=esc(JSON.stringify({[t.key]:obj},null,2));
    return '<div class="glass card"><div class="head"><div class="avatar">'+esc(String(fn)[0]||'U')+'</div><div><b>'+esc(un)+'</b><small>trader_id: '+esc(tid)+' - user_id: '+esc(uid)+'</small></div><span class="badge">'+esc(st)+'</span></div>'
      +'<div class="meta"><span class="pill">'+esc(fn)+'</span><span class="pill">Amount: '+esc(amt)+'</span><span class="pill">'+esc(ch)+'</span></div>'
      +'<pre>'+pre+'</pre><div class="mini"><button class="btn" onclick="copyOne('+i+')">Copy JSON</button></div></div>';
  }).join('');
}
function toastMsg(m){let t=document.getElementById('toast');t.innerText=m;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),2200)}
function copyOne(i){navigator.clipboard.writeText(JSON.stringify(tokens[i],null,2));toastMsg('Copied')}
</script></body></html>
'''
    try:
        return flask_app.response_class(get_tokens_backup_json(), mimetype="application/json",
            headers={"Content-Disposition": "attachment; filename=approved_tokens_backup.json"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@flask_app.after_request
def after_request(r):
    r.headers.add('Access-Control-Allow-Origin', '*')
    return r

@flask_app.route('/')
def home():
    return send_from_directory('.', 'index.html')

@flask_app.route('/<path:path>')
def serve_static(path):
    # Token / code / key file website theke download hobe na.
    low = path.lower().replace('\\', '/')
    blocked = ('main.py', 'premium_emojis.py', 'approved_tokens.json',
               'approved_tokens_backup.json', 'approved_tokens_autosave.json',
               'signals_backup.json', '.env', 'face_key.txt')
    if low in blocked or low.endswith(('.py', '.json')) or low.startswith('api/'):
        return jsonify({"error": "not found"}), 404
    return send_from_directory('.', path)

def _wait_payload(pair, status, reason):
    return {"signal_id": f"{status}-{int(time.time())}", "signal": "WAIT", "direction": "WAIT",
            "status": status, "market": pair, "pair": pair, "reason": reason,
            "risk_percent": 1, "expiry_timestamp": int((time.time() + 60) * 1000),
            "remainingSeconds": 60, "time_left": 60, "blocked": True}

@flask_app.route('/api/signal')
def api_signal():
    raw_pair = request.args.get('pair', 'EURUSD')
    try:
        ver = request.args.get('ver', '')
        if ver not in ("LYRA-V2", "LYRA-V3", "", "ghost"):
            return jsonify(_wait_payload(raw_pair, "OLD_VERSION", "OLD BOOKMARKLET EXPIRED - New Link Nao"))
        _tok = (request.args.get('token', '') or request.args.get('access', '') or
                request.args.get('premium', '') or request.args.get('t', '')).strip()
        _d = approved_tokens.get(_tok) if _tok else None
        if not _d:
            return jsonify(_wait_payload(raw_pair, "NO_ACCESS", "Premium access nai - Admin er sathe contact koro"))
        if _d.get("status") in ("suspended", "deleted"):
            st = "SUSPENDED" if _d.get("status") == "suspended" else "DELETED"
            return jsonify(_wait_payload(raw_pair, st, f"{st} - Admin er sathe contact koro"))
        mode = request.args.get('mode', 'SAFE')
        is_otc = "OTC" in raw_pair.upper()
        pair = raw_pair.upper().replace(" OTC", "").replace("(OTC)", "").replace("OTC", "").replace("/", "").strip()
        if pair not in PAIRS:
            return jsonify(_wait_payload(raw_pair, "DATA_UNAVAILABLE", f"Invalid pair {pair}"))
        result = signal_engine.get_signal(pair + ("OTC" if is_otc else ""), mode)
        if not isinstance(result, dict):
            result = {"signal": "WAIT", "reason": "Engine result bhul"}
        if "signal_id" not in result:
            result["signal_id"] = f"{pair}-{result.get('signal', 'WAIT')}-{secrets.token_hex(4)}"
        result.setdefault("market", f"{pair[:3]}/{pair[3:]}" if len(pair) == 6 else pair)
        result.setdefault("pair", pair)
        result.setdefault("direction", result.get("signal", "WAIT"))
        result.setdefault("status", "OK" if result.get("signal") in ("UP", "DOWN") else "WAIT")
        result.setdefault("remainingSeconds", result.get("time_left", 60))
        result.setdefault("time_left", result.get("remainingSeconds", 60))
        return jsonify(result)
    except Exception as e:
        return jsonify(_wait_payload(raw_pair, "DATA_UNAVAILABLE", str(e)))

@flask_app.route('/api/verify')
def api_verify():
    token = (request.args.get('token', '') or request.args.get('access', '') or
             request.args.get('premium', '')).strip()
    if not token:
        return jsonify({"valid": False, "reason": "no token"})
    data = approved_tokens.get(token)
    if not data:
        return jsonify({"valid": False, "reason": "not found"})
    status = data.get("status", "active")
    if status in ("suspended", "deleted"):
        return jsonify({"valid": False, "reason": status, "data": data})
    return jsonify({"valid": True, "data": data})

@flask_app.route('/api/verify_face', methods=['POST'])
def verify_face():
    try:
        j = request.get_json(force=True, silent=True) or {}
        live = j.get("descriptor")
        if not live or len(live) != 128:
            return jsonify({"ok": False, "match": False, "sim": 0, "message": "Face Mismatch - Descriptor Paoa Jay Nai"})
        ref_str = os.getenv("OWNER_FACE_DESCRIPTOR", "").strip()
        if not ref_str:
            return jsonify({"ok": False, "match": False, "sim": 0, "message": "Face Mismatch - No Descriptor Saved"})
        ref = [float(x) for x in ref_str.split(",") if x.strip() != ""]
        if len(ref) != 128:
            return jsonify({"ok": False, "match": False, "sim": 0, "message": "Face Mismatch - Descriptor 128 ta hote hobe"})
        dist = math.sqrt(sum((float(a) - float(b)) ** 2 for a, b in zip(ref, live)))
        # face-api te ek mukh hole dist sadharonoto 0.45 er niche thake.
        # 75% mane dist 0.45 dhora hoise, nahole nijer mukh eo mismatch asto.
        sim = max(0.0, round(100 - dist * 55, 1))
        if sim >= 75:
            return jsonify({"ok": True, "match": True, "sim": sim, "dist": round(dist, 3), "message": f"Face Match: {sim}%"})
        return jsonify({"ok": False, "match": False, "sim": sim, "dist": round(dist, 3), "message": f"Face Mismatch - Match: {sim}%"})
    except Exception as e:
        return jsonify({"ok": False, "match": False, "sim": 0, "message": f"Face Mismatch - {e}"})

@flask_app.route('/api/admin/tokens')
def api_admin_tokens():
    if not _key_ok(request.headers.get("x-admin-key"), ADMIN_KEY):
        return r'''
<html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>Admin Tokens</title>
<link href="https://fonts.googleapis.com/css2?family=Saira+Stencil+One&family=Black+Ops+One&family=Archivo:wght@500;600;700;800;900&display=swap" rel="stylesheet">
<style>
*{margin:0;padding:0;box-sizing:border-box}
:root{--glass:rgba(255,255,255,0.08);--hairline:rgba(255,255,255,0.26);--sub:rgba(255,255,255,0.36)}
body{min-height:100vh;color:#F5F5F7;padding:20px 16px 40px;font-family:"Archivo",-apple-system,sans-serif;background:#000;overflow-x:hidden}
.mesh{position:fixed;inset:0;z-index:0;overflow:hidden;pointer-events:none;background:radial-gradient(900px 600px at 15% -10%,rgba(0,122,255,0.38),transparent 60%),radial-gradient(800px 600px at 85% 10%,rgba(100,210,255,0.28),transparent 60%),radial-gradient(900px 700px at 50% 110%,rgba(175,82,222,0.30),transparent 60%),#000}
.orb{position:absolute;border-radius:50%;filter:blur(60px);opacity:.55}
.orb-1{width:340px;height:340px;left:-80px;top:20px;background:#0A84FF;animation:drift1 14s ease-in-out infinite alternate}
.orb-2{width:300px;height:300px;right:-60px;top:180px;background:#64D2FF;animation:drift2 16s ease-in-out infinite alternate}
.orb-3{width:380px;height:380px;left:50%;bottom:-140px;transform:translateX(-50%);background:#AF52DE;animation:drift1 18s ease-in-out infinite alternate-reverse}
@keyframes drift1{from{transform:translate(0,0) scale(1)}to{transform:translate(30px,40px) scale(1.08)}}
@keyframes drift2{from{transform:translate(0,0) scale(1)}to{transform:translate(-30px,30px) scale(0.95)}}
.container{max-width:520px;margin:0 auto;position:relative;z-index:1}
.liquid{position:relative;background:var(--glass);backdrop-filter:blur(32px) saturate(210%) brightness(1.06);-webkit-backdrop-filter:blur(32px) saturate(210%) brightness(1.06);border:0.5px solid var(--hairline);border-radius:28px;box-shadow:0 20px 50px rgba(0,0,0,0.35);overflow:hidden}
.liquid::before{content:'';position:absolute;inset:0;border-radius:inherit;pointer-events:none;background:linear-gradient(180deg,rgba(255,255,255,0.32) 0%,rgba(255,255,255,0.08) 8%,transparent 18%);box-shadow:inset 0 1px 0 rgba(255,255,255,0.55)}
.main-card{padding:32px 24px 24px;text-align:center}
h1{font-family:"Black Ops One","Saira Stencil One",sans-serif;font-size:38px;line-height:0.95;letter-spacing:0.5px;text-transform:uppercase;position:relative;z-index:3}
h1 .outline{color:transparent;-webkit-text-stroke:1.5px #fff}
.sub{color:var(--sub);font-size:14px;font-weight:700;letter-spacing:3px;margin:14px 0 24px;position:relative;z-index:3;text-transform:uppercase}
input{width:100%;padding:16px 18px;border-radius:100px;outline:none;text-align:center;font-size:17px;font-weight:800;color:#fff;letter-spacing:2px;background:rgba(0,0,0,0.28);border:0.5px solid rgba(255,255,255,0.22);position:relative;z-index:3}
input::placeholder{color:rgba(255,255,255,0.45)}
.btn-row{display:flex;gap:12px;margin-top:14px;position:relative;z-index:3}
.btn{flex:1;border:none;cursor:pointer;padding:16px 12px;border-radius:100px;font-family:"Saira Stencil One",sans-serif;font-size:17px;letter-spacing:1px;color:#fff;background:rgba(255,255,255,0.14);border:0.5px solid rgba(255,255,255,0.28);transition:transform 0.45s cubic-bezier(0.34,1.56,0.64,1)}
.btn:active{transform:scale(0.92)}
.btn-primary{background:#fff;color:#000;border-color:#fff}
.total{text-align:center;margin:22px 0 14px;font-family:"Black Ops One",sans-serif;font-size:28px;letter-spacing:2px}
.token-card{padding:20px 22px;margin-bottom:14px}
.card-title{font-family:"Saira Stencil One",sans-serif;font-size:20px;letter-spacing:1.5px;margin-bottom:8px;position:relative;z-index:3;display:flex;justify-content:space-between;align-items:center}
.row{display:flex;justify-content:space-between;align-items:baseline;padding:4px 0;position:relative;z-index:3}
.row label{color:var(--sub);font-size:12px;font-weight:800;letter-spacing:1.5px;text-transform:uppercase}
.row b{font-size:15.5px;font-weight:800;text-align:right;word-break:break-all}
.pill{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:100px;background:rgba(52,199,89,0.18);border:0.5px solid rgba(52,199,89,0.35);font-size:12px;font-weight:800;letter-spacing:1px;color:#5ED97A}
.dot{width:7px;height:7px;border-radius:50%;background:#34C759;box-shadow:0 0 8px #34C759}
.footer{text-align:center;color:rgba(255,255,255,0.42);font-size:12px;letter-spacing:2px;margin-top:18px;font-weight:700}
video{width:100%;max-width:320px;display:none;border-radius:20px;margin:14px auto 10px;border:1px solid rgba(255,255,255,0.3);position:relative;z-index:3}
#distBox{margin:10px 0;padding:10px 14px;border-radius:100px;background:rgba(0,0,0,0.28);border:0.5px solid rgba(255,255,255,0.22);font-size:14px;font-weight:800;letter-spacing:1px;position:relative;z-index:3;display:none}
#out{margin:10px 0;font-size:15px;font-weight:700;position:relative;z-index:3;word-break:break-all}
#nextBtn{display:none;margin:12px auto;padding:15px 45px;font-size:18px;background:#fff;color:#000;border-radius:100px;font-family:"Saira Stencil One",sans-serif;letter-spacing:1px;position:relative;z-index:3;border:none;cursor:pointer}
</style></head>
<body>
<div class="mesh"><div class="orb orb-1"></div><div class="orb orb-2"></div><div class="orb orb-3"></div></div>
<div class="container">
  <div class="liquid main-card">
    <h1>WELCOME<br><span class="outline">OWNER</span></h1>
    <p class="sub">Enter The Key - You Can See Token</p>
    <input id="k" type="password" placeholder="ENTER KEY...." autocomplete="off">
    <div class="btn-row">
      <button class="btn btn-primary" onclick="go()">SHOW TOKENS</button>
      <button class="btn" onclick="go()">FACE SCAN</button>
    </div>
    <video id="v" autoplay playsinline muted></video>
    <div id="distBox"></div>
    <div id="out"></div>
    <button id="nextBtn" onclick="nextStep()">Next</button>
  </div>
  <p class="total">TOTAL: <span id="totalCount">0</span></p>
  <div id="tokenList"></div>
  <p class="footer">GHOST PREMIUM - ADMIN</p>
</div>
<script src="https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15/dist/face-api.js"></script>
<script>
let modelsLoaded=false,distTimer=null,busy=false,stream=null,step=0;
const steps=['Look Front And Press Next','Now Look Right And Press Next','Now Look Left And Press Next','Now Look Up And Press Finish'];
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
async function loadModels(){if(modelsLoaded)return;const U='https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15/model';await faceapi.nets.ssdMobilenetv1.loadFromUri(U);await faceapi.nets.faceLandmark68Net.loadFromUri(U);await faceapi.nets.faceRecognitionNet.loadFromUri(U);modelsLoaded=true}
async function go(){let key=document.getElementById('k').value;if(!key){document.getElementById('out').innerHTML='Please Enter Key';return}await face()}
async function face(){
  if(busy)return;busy=true;
  try{
    document.getElementById('tokenList').innerHTML='';document.getElementById('totalCount').innerText='0';
    document.getElementById('out').innerHTML='Model Load Hocche...';await loadModels();
    let v=document.getElementById('v');v.style.display='block';
    stream=await navigator.mediaDevices.getUserMedia({video:true});v.srcObject=stream;await v.play();
    step=0;document.getElementById('distBox').style.display='block';
    if(distTimer)clearInterval(distTimer);
    distTimer=setInterval(async()=>{try{let d=await faceapi.detectSingleFace(v);if(!d){document.getElementById('distBox').innerHTML='Mukh Paoa Jay Nai';return}let ratio=d.box.width/(v.videoWidth||320);let distCm=Math.round(55*(0.35/ratio));let label=ratio<0.25?'Too Far - Aro Kache Aso':ratio>0.55?'Too Close - Ektu Dure Jao':'Perfect';document.getElementById('distBox').innerHTML='Distance: ~'+distCm+'cm - '+label}catch(e){}},800);
    document.getElementById('out').innerHTML=steps[0];
    let nb=document.getElementById('nextBtn');nb.style.display='inline-block';nb.disabled=false;nb.innerText='Next';
  }catch(e){document.getElementById('out').innerHTML='Camera / Model Error: '+esc(e.message||e)}
  busy=false;
}
async function nextStep(){
  if(busy)return;busy=true;
  let nb=document.getElementById('nextBtn');nb.disabled=true;
  try{
    let v=document.getElementById('v');
    let det=await faceapi.detectSingleFace(v).withFaceLandmarks().withFaceDescriptor();
    if(!det){document.getElementById('out').innerHTML='Face Mismatch - Mukh Paoa Jay Nai';return}
    let r=await fetch('/api/verify_face',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({descriptor:Array.from(det.descriptor)})});
    let j=await r.json();
    if(!j.match){document.getElementById('out').innerHTML='Face Mismatch - Match: '+(j.sim||0)+'%';return}
    step++;
    if(step<steps.length){document.getElementById('out').innerHTML='Match: '+j.sim+'% - '+steps[step];if(step===steps.length-1)nb.innerText='Finish';return}
    clearInterval(distTimer);document.getElementById('distBox').style.display='none';
    if(stream)stream.getTracks().forEach(t=>t.stop());
    v.style.display='none';nb.style.display='none';
    document.getElementById('out').innerHTML='Liveness OK - Loading Tokens...';
    let key=document.getElementById('k').value;
    let r2=await fetch('/api/admin/tokens',{headers:{'x-admin-key':key}});
    let txt=await r2.text();
    if(txt.trim().startsWith('<')){document.getElementById('out').innerHTML='Key Bhul!';return}
    show(JSON.parse(txt));
  }catch(e){document.getElementById('out').innerHTML='Error: '+esc(e.message||e)}
  finally{busy=false;nb.disabled=false}
}
function show(j){
  let users=j.users||j.tokens||j;
  if(!users||!users.length){document.getElementById('out').innerHTML='No Tokens';document.getElementById('totalCount').innerText='0';return}
  document.getElementById('out').innerHTML='Liveness OK - Tokens Loaded';
  document.getElementById('totalCount').innerText=(j.count||users.length);
  document.getElementById('tokenList').innerHTML=users.map(u=>{
    let name=(u.full_name||u.first_name||u.name||'USER').toUpperCase();
    let status=(u.status||'ACTIVE').toUpperCase();
    let uname=u.username?('@'+String(u.username).replace(/^@/,'')):'-';
    return '<div class="liquid token-card"><div class="card-title"><span>NAME</span><span>'+esc(name)+'</span></div>'
      +'<div class="row"><label>Trader ID</label><b>'+esc(u.trader_id||'')+'</b></div>'
      +'<div class="row"><label>User ID</label><b>'+esc(u.user_id||'')+'</b></div>'
      +'<div class="row"><label>Username</label><b>'+esc(uname)+'</b></div>'
      +'<div class="row"><label>Amount</label><b>$'+esc(u.amount||0)+'</b></div>'
      +'<div class="row"><label>Joined</label><b>'+esc(u.created_human||'-')+'</b></div>'
      +'<div class="row"><label>Status</label><span class="pill"><span class="dot"></span>'+esc(status)+'</span></div></div>';
  }).join('');
}
</script></body></html>
'''
    users = load_tokens()
    return jsonify({"count": len(users), "users": users})

def _admin_api_ok():
    given = request.headers.get("x-admin-key") or request.args.get('admin_key', '')
    return _key_ok(given, ADMIN_KEY)

@flask_app.route('/api/admin/delete_token', methods=['POST', 'GET'])
def api_admin_delete_token():
    if not _admin_api_ok():
        return jsonify({"success": False, "error": "admin key lagbe"}), 403
    body = request.get_json(silent=True) or {}
    token = request.args.get('token', '') or body.get('token', '')
    if not token:
        return jsonify({"success": False, "error": "no token"})
    return jsonify({"success": delete_premium_token(token), "remaining": len(approved_tokens)})

@flask_app.route('/api/admin/suspend_token', methods=['POST', 'GET'])
def api_admin_suspend_token():
    if not _admin_api_ok():
        return jsonify({"success": False, "error": "admin key lagbe"}), 403
    body = request.get_json(silent=True) or {}
    token = request.args.get('token', '') or body.get('token', '')
    action = request.args.get('action', 'suspend')
    if not token:
        return jsonify({"success": False, "error": "no token"})
    success = unsuspend_premium_token(token) if action == "unsuspend" else suspend_premium_token(token)
    return jsonify({"success": success, "status": approved_tokens.get(token, {}).get("status")})

@flask_app.route('/health')
def health():
    active = len([d for d in approved_tokens.values() if isinstance(d, dict) and d.get("status") == "active"])
    html_page = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>GHOST LIVE - SYSTEM HEALTH CHECK</title>
<style>
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
body{min-height:100vh;background:#ffffff;color:#111827;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;padding:14px 12px 36px;line-height:1.45}
.wrap{max-width:680px;margin:0 auto}
.header-line{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;font-size:13px;font-weight:600;padding:4px 2px}
.item{display:inline-flex;align-items:center;gap:4px;padding:2px 4px;border-radius:6px}
.sub-line{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;font-size:13px;color:#374151;margin-top:4px;padding:2px}
.flash-ok{display:inline-block;padding:1px 7px;border-radius:999px;background:#dcfce7;color:#15803d;font-weight:700;font-size:12px;animation:flashOk 1.1s ease-in-out infinite}
@keyframes flashOk{0%,100%{opacity:1}50%{opacity:.35}}
.svg-live{width:15px;height:15px;flex-shrink:0;animation:pulseIcon 1.8s ease-in-out infinite}
.svg-spin{width:15px;height:15px;flex-shrink:0;animation:spinIcon 4s linear infinite}
@keyframes pulseIcon{0%,100%{transform:scale(1)}50%{transform:scale(1.15)}}
@keyframes spinIcon{to{transform:rotate(360deg)}}
.refresh-wrap{margin-top:16px}
.refresh-btn{display:inline-flex;align-items:center;gap:6px;padding:8px 14px;font-size:12.5px;font-weight:700;color:#111827;background:#f9fafb;border:1px solid #d1d5db;border-radius:8px;cursor:pointer}
.refresh-btn:active{transform:scale(.97)}
.svg-refresh{width:14px;height:14px}
.refresh-btn.spinning .svg-refresh{animation:spinIcon .55s linear infinite}
</style></head><body><div class="wrap">
<div class="header-line">
  <span class="item"><svg class="svg-live" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2.2" stroke-linecap="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg><strong>GHOST LIVE - SYSTEM HEALTH CHECK</strong></span>
  <span class="item"><svg class="svg-live" viewBox="0 0 24 24" fill="none" stroke="#0284c7" stroke-width="2" stroke-linecap="round"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg><span>Server : <strong>ONLINE</strong></span></span>
  <span class="item"><svg class="svg-live" viewBox="0 0 24 24" fill="none" stroke="#ca8a04" stroke-width="2" stroke-linecap="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg><span>Owner : <strong>__ADMIN_ID__</strong></span></span>
  <span class="item"><svg class="svg-spin" viewBox="0 0 24 24" fill="none" stroke="#d97706" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>Tokens : <strong>__TOKEN_COUNT__ Active</strong></span></span>
  <span class="item"><svg class="svg-live" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2" stroke-linecap="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg><span>Status : <span class="flash-ok">OK</span></span></span>
</div>
<div class="sub-line">
  <span class="item"><span>Uptime : <strong>Stable</strong></span></span>
  <span class="item"><span>Check : <span class="flash-ok" id="chk">Successful</span></span></span>
</div>
<div class="refresh-wrap"><button class="refresh-btn" id="refreshBtn" onclick="doRefresh()">
<svg class="svg-refresh" viewBox="0 0 24 24" fill="none" stroke="#111827" stroke-width="2.2" stroke-linecap="round"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/></svg>
REFRESH</button></div>
</div>
<script>
async function doRefresh(){const btn=document.getElementById('refreshBtn');const chk=document.getElementById('chk');btn.classList.add('spinning');chk.textContent='...';try{await fetch(location.href,{cache:'no-store'})}catch(e){}setTimeout(()=>{chk.textContent='OK';btn.classList.remove('spinning')},500)}
</script></body></html>'''
    return html_page.replace("__ADMIN_ID__", str(ADMIN_ID)).replace("__TOKEN_COUNT__", str(active))

# ---------------- Telegram: welcome / profile ----------------
WELCOME = f"""<b>𝙂𝙃𝙊𝙎𝙏 𝙏𝙍𝘼𝘿𝙀𝙍 𝙋𝙍𝙀𝙈𝙄𝙐𝙈 𝘽𝙊𝙏</b>

<b>{pe('robot')}{pe('gift')}Our bot is free—please don’t try to sell it, and never pay for bots like this.{pe('banned')}{pe('wallet')}</b>

{pe('sparkles')} <b>কিভাবে শুরু?</b>
① <b>Account Create Link থেকে অ্যাকাউন্ট করে যেকোনো অ্যামাউন্ট ডিপোজিট করুন।</b>
② <b>প্রোফাইল থেকে Trader ID কপি করুন। (শুধু নাম্বার, # ছাড়া)</b>

{pe('warning')} <b>কোনো বট ১০০% উইন দেয় না - আমরা ১% রিস্কে সেফ থাকতে শেখাই।</b>
"""

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    is_admin = (update.effective_user.id == ADMIN_ID)
    kb = []
    if AFFILIATE_LINK:
        kb.append([pbtn("Account Create Link", url=(AFFILIATE_LINK or CHANNEL_LINK), style="success", emoji="profile")])
    kb.append([pbtn("Website", url=WEBSITE_URL, style="primary", emoji="website"),
               pbtn("Get ID?", callback_data="how_id", style="primary", emoji="id_card")])
    kb.append([pbtn("Channel", url=CHANNEL_LINK, style="primary", emoji="channel"),
               pbtn("Admin", url="https://t.me/ghostsupportbd", style="danger", emoji="admin")])
    if is_admin:
        kb.append([pbtn("Admin Panel", callback_data="admin_panel", style="primary", emoji="settings")])
        kb.append([pbtn("Manage Premium Users", callback_data="manage_premium", style="primary", emoji="users")])
        kb.append([pbtn("Stats / Tokens", callback_data="admin_stats", style="primary", emoji="stats")])
    await update.message.reply_text(WELCOME, reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')

async def my_profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    uid = str(update.effective_user.id)
    rows = tokens_for_user(uid)
    found = None
    for _tok, data in rows:
        if data.get("status") == "active":
            found = data
            break
    if found is None and rows:
        found = rows[0][1]
    if not found:
        await update.message.reply_text("Tumi ekhono approved na. Age Trader ID diye approve koro.")
        return
    joined = found.get("created_human") or "-"
    since = joined.split(" ")[0] if " " in joined else joined
    try:
        dt = datetime.strptime(joined, "%Y-%m-%d %H:%M:%S")
        days = (bd_now().replace(tzinfo=None) - dt).days
        member_for = f"{max(days, 0)} days"
    except Exception:
        member_for = "-"
    name = found.get("full_name") or found.get("first_name") or update.effective_user.first_name or "-"
    uname = update.effective_user.username or (str(found.get("username") or "").lstrip("@")) or "-"
    _status_icon = pe('verified') if found.get("status") == "active" else pe('suspended')
    text = (f"{pe('profile')} <b>MY PROFILE</b>\n\n"
            f"{pe('profile')} <b>Name:</b> {esc(name)}\n"
            f"{pe('telegram')} <b>Username:</b> @{esc(uname)}\n"
            f"{pe('id_card')} <b>Trader ID:</b> <code>{esc(found.get('trader_id', '-'))}</code>\n"
            f"{pe('users')} <b>User ID:</b> <code>{esc(found.get('user_id', '-'))}</code>\n"
            f"{_status_icon} <b>Status:</b> {esc(found.get('status', 'active'))}\n"
            f"{pe('deposit')} <b>Amount:</b> {esc(found.get('amount', '0'))}\n"
            f"{pe('date')} <b>Joined:</b> {esc(joined)}\n"
            f"{pe('date')} <b>Since:</b> {esc(since)}\n"
            f"{pe('time')} <b>Member for:</b> {esc(member_for)}\n")
    kb = [[pbtn("Admin", url="https://t.me/ghostsupportbd", style="danger", emoji="admin")]]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML")

# ---------------- Backup: storage / signal / member ----------------
async def storage_backup(update, context):
    msg = update.message
    if not msg or not msg.from_user:
        return
    if msg.from_user.id != ADMIN_ID or msg.chat.type != "private":
        return
    if not (msg.photo or msg.video or msg.document or msg.animation):
        return
    # Admin custom message pathale oita storage e jabe na.
    if ADMIN_ID in pending_custom_msg:
        return
    print("STORAGE HIT", msg.chat.type)
    try:
        await context.bot.copy_message(STORAGE_CHANNEL, msg.chat.id, msg.message_id)
        await msg.reply_text(f"Picture paisi, Storage Backup e dilam {pe('verified')}", parse_mode='HTML')
    except Exception as e:
        print("storage fail", e)
        await msg.reply_text(f"Storage fail: {e}")

async def _photo_direction(context, photo):
    # Sobuj beshi hole UP, lal beshi hole DOWN. Sure na hole None.
    try:
        from PIL import Image
        from io import BytesIO
        f = await context.bot.get_file(photo[-1].file_id)
        b = BytesIO()
        await f.download_to_memory(b)
        b.seek(0)
        img = Image.open(b).convert("RGB").resize((80, 80))
        r = g = 0
        for pr, pg, pb in img.getdata():
            if pr > 110 and pr > pg + 35:
                r += 1
            if pg > 110 and pg > pr + 35:
                g += 1
        if g > r * 1.2:
            return "UP"
        if r > g * 1.2:
            return "DOWN"
        return None
    except Exception as e:
        print("COLOR CHECK FAIL", e)
        return None

def _sticker_direction(sticker):
    if not sticker or not sticker.emoji:
        return None
    if sticker.emoji in ("⬆️", "⬆", "🟢", "📈"):
        return "UP"
    if sticker.emoji in ("⬇️", "⬇", "🔴", "📉"):
        return "DOWN"
    return None

async def signal_backup(update, context):
    global signal_no
    post = update.channel_post or update.edited_channel_post
    if not post or post.chat.id != PUBLIC_CHANNEL_ID:
        return
    post_key = str(post.message_id)
    text = post.text or post.caption or ""
    up = text.upper()
    is_signal = any(k in up for k in ["TRADE ALERT", "ASSET:", "DIRECTION", "GO FOR"])

    # Edit hole purono signal update hobe, notun ID hobe na.
    if post_key in signal_by_post:
        sid = signal_by_post[post_key]
        if sid in signals:
            direction = None
            m = re.search(r'DIRECTION\s*:\s*(UP|DOWN)', text, re.I)
            if m:
                direction = m.group(1).upper()
            if direction is None:
                direction = _sticker_direction(post.sticker)
            if direction is None and post.photo:
                direction = await _photo_direction(context, post.photo)
            if direction and signals[sid].get("direction") != direction:
                signals[sid]["direction"] = direction
                save_signals()
                dot = f"{pe('up')}" if direction == "UP" else f"{pe('down')}"
                await context.bot.send_message(SIGNAL_BACKUP_CHANNEL,
                    f"Update #{sid} Direction: {dot} {direction}", parse_mode='HTML')
        return

    if post_key in processed_ids:
        return
    processed_ids.add(post_key)
    print("SIGNAL HIT", post.chat.id, post.chat.title)

    if not is_signal:
        # Alada sticker/photo asle last signal er direction.
        if (post.photo or post.sticker) and signal_no > 0:
            last_sid = f"{signal_no:03d}"
            if last_sid in signals and "WIN" not in signals[last_sid].get("result", "") \
                    and "LOSS" not in signals[last_sid].get("result", ""):
                direction2 = _sticker_direction(post.sticker)
                if direction2 is None and post.photo:
                    direction2 = await _photo_direction(context, post.photo)
                if direction2 and signals[last_sid].get("direction") != direction2:
                    signals[last_sid]["direction"] = direction2
                    save_signals()
                    dot2 = f"{pe('up')}" if direction2 == "UP" else f"{pe('down')}"
                    print(f"DIRECTION UPDATE {last_sid} -> {direction2}")
                    await context.bot.send_message(SIGNAL_BACKUP_CHANNEL,
                        f"Update #{last_sid} Direction: {dot2} {direction2}", parse_mode='HTML')
        return

    signal_no += 1
    sid = f"{signal_no:03d}"
    asset = None
    for pair in PAIRS:
        if pair in up.replace("/", "") or f"{pair[:3]}/{pair[3:]}" in up:
            asset = f"{pair[:3]}/{pair[3:]} (REAL)"
            break
    if not asset:
        asset = "EUR/USD (REAL)"

    direction = None
    m = re.search(r'DIRECTION\s*:\s*(UP|DOWN)', text, re.I)
    if m:
        direction = m.group(1).upper()
    if direction is None:
        direction = _sticker_direction(post.sticker)
    if direction is None and post.photo:
        direction = await _photo_direction(context, post.photo)
    if direction is None:
        direction = "WAIT"
    dot = f"{pe('up')}" if direction == "UP" else f"{pe('down')}" if direction == "DOWN" else f"{pe('pending')}"

    severity = "NORMAL"
    if "SURESHOT" in up:
        severity = "SURESHOT"
    elif "HIGH" in up:
        severity = "HIGH"
    elif "RISKY" in up:
        severity = "RISKY"

    try:
        dt = (post.date + timedelta(hours=6)).strftime("%d %b %Y, %I:%M %p")
    except Exception:
        dt = bd_now().strftime("%d %b %Y, %I:%M %p")
    result = "Pending ⏳"
    signals[sid] = {"asset": asset, "direction": direction, "date": dt,
                    "result": result, "severity": severity,
                    "post_message_id": post.message_id}
    signal_by_post[post_key] = sid
    save_signals()
    msg = (f"{dot} <b>GHOST SIGNAL BACKUP</b>\n\n"
           f"{pe('asset')} Asset: <code>{esc(asset)}</code>\n"
           f"{pe('direction')} Direction: <code>{esc(direction)}</code>\n"
           f"{pe('timer')} Time: <code>1 MINUTE</code>\n"
           f"{pe('lightning')} Severity: <code>{esc(severity)}</code>\n"
           f"{pe('time')} Date: <code>{esc(dt)}</code>\n"
           f"{pe('win')} Result: <code>{esc(result)}</code>\n"
           f"ID: <code>#{sid}</code>")
    await context.bot.send_message(SIGNAL_BACKUP_CHANNEL, msg, parse_mode="HTML")

async def set_result(update, context):
    if not update.message or not update.effective_user:
        return
    if update.effective_user.id != ADMIN_ID:
        return
    text = update.message.text or ""
    matches = re.findall(r'/(win|loss)\s*(\d*)', text, re.I)
    if not matches:
        return
    last_sid = f"{signal_no:03d}" if signal_no > 0 else None
    updated = []
    for cmd, raw in matches:
        sid = f"{int(raw):03d}" if raw and raw.strip() else last_sid
        if not sid or sid not in signals:
            await update.message.reply_text(f"#{sid or '?'} signal pailam na. Last ID #{signal_no:03d}")
            continue
        if cmd.lower() == "win":
            signals[sid]["result"] = "WIN ✅"
            signals[sid]["severity"] = "SURESHOT"
            sev, res = "SURESHOT", "WIN ✅"
        else:
            signals[sid]["result"] = "LOSS ❌"
            signals[sid]["severity"] = "LOSS ❌"
            sev, res = "LOSS ❌", "LOSS ❌"
        d = signals[sid]
        await context.bot.send_message(SIGNAL_BACKUP_CHANNEL,
            f"Update <code>#{sid}</code>\nAsset: <code>{esc(d.get('asset'))}</code>\n"
            f"Direction: <code>{esc(d.get('direction'))}</code>\n"
            f"Severity: <code>{esc(sev)}</code>\nResult: <code>{esc(res)}</code>",
            parse_mode="HTML")
        updated.append((sid, res))
    if updated:
        save_signals()
        total = len(signals)
        win = sum(1 for s in signals.values() if "WIN" in s.get("result", ""))
        loss = sum(1 for s in signals.values() if "LOSS" in s.get("result", ""))
        rate = int(win / (win + loss) * 100) if (win + loss) else 0
        stats = (f"{pe('stats')} <b>TODAY STATS</b>\n\n<b>GHOST IS ALWAYS TOP</b>\n"
                 f"{pe('star')}Total: <code>{total}</code>\n{pe('chart_up')}Win: <code>{win}</code> {pe('verified')}\n"
                 f"{pe('chart_down')}Loss: <code>{loss}</code> {pe('close')}\n{pe('signal')}Win Rate: <code>{rate}%</code>")
        await context.bot.send_message(SIGNAL_BACKUP_CHANNEL, stats, parse_mode="HTML")
        for sid, res in updated:
            await update.message.reply_text(f"#{sid} {res} Post To Channel")

async def member_join_backup(update, context):
    cm = update.chat_member
    if not cm or cm.chat.id in BACKUP_CHANNELS:
        return
    old_status = cm.old_chat_member.status if cm.old_chat_member else ""
    new_status = cm.new_chat_member.status if cm.new_chat_member else ""
    joined = new_status in ("member", "administrator", "creator") and old_status in ("left", "kicked", "restricted")
    if joined:
        u = cm.new_chat_member.user
        try:
            await context.bot.send_message(MEMBER_BACKUP_CHANNEL,
                f"New Join\nName: {u.first_name}\nUsername: @{u.username or '-'}\n"
                f"ID: {u.id}\nGroup: {cm.chat.title}\nDate: {cm.date}")
        except Exception as e:
            print("member backup fail", e)

async def group_msg_backup(update, context):
    msg = update.message
    if not msg or msg.chat.type not in ("group", "supergroup"):
        return
    if msg.chat.id in BACKUP_CHANNELS:
        return
    try:
        await context.bot.copy_message(MEMBER_BACKUP_CHANNEL, msg.chat.id, msg.message_id)
    except Exception as e:
        print("group backup fail", e)

# ---------------- Telegram: help / admin commands ----------------
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    await update.message.reply_text(f"""{pe('ghost')} GHOST TRADER - সাহায্য কেন্দ্র

১️⃣ বট কি ফ্রি?
{pe('verified')} হ্যাঁ! প্রথম 1k জনের জন্য ১০০% ফ্রি।

২️⃣ বট কিভাবে পাবো? (Guide)
এটা একদম সহজ!
{pe('next')} আপনার Present Trader ID টা পাঠান। আমাদের লিঙ্ক থেকে করা লাগবে না, যার লিঙ্ক থেকেই করেন না কেন, শুধু ID টা পাঠান।
{pe('warning')} অবশ্যই আমাদের চ্যানেলে Join থাকতে হবে, না হলে বট পাবেন না।

{pe('channel')} Channel: t.me/premierghos

৩️⃣ সমস্যা হলে?
{pe('admin')} ADMIN/OWNER: @ghostsupportbd""", disable_web_page_preview=True, parse_mode='HTML')

async def privacy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    await update.message.reply_text(f""" {pe('key')}{pe('key')} Privacy Policy: https://telegra.ph/Privacy-Policy-11-20-275

We store only your encrypted API token. Fully secure &amp; private.""", disable_web_page_preview=True, parse_mode='HTML')

async def description_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    await update.message.reply_text(f"""{pe('ghost')} GHOST TRADER | Price Action Expert

We read Price, not indicators.

{pe('info')} Strategy:
• Price Action
• SMC (Liquidity + Structure)
• No Indicators

{pe('signal')} Signals: 3-4/Day Best
যত খুশি নিতে পারো, তবে ৩-৪ টাই সেরা।

{pe('chart_up')} Live Trade at 1k Members
22/1k Joined

{pe('admin')} ADMIN/OWNER: @ghostsupportbd
{pe('warning')} Overtrade করে লস করলে Ghost দায়ী নয়।""", parse_mode='HTML')

def _admin_panel_kb():
    return InlineKeyboardMarkup([
        [pbtn("Manage Premium Users", callback_data="manage_premium", style="primary", emoji="users")],
        [pbtn("Stats / Tokens", callback_data="admin_stats", style="primary", emoji="stats")],
        [pbtn("Refresh", callback_data="admin_panel", style="success", emoji="refresh")],
        [pbtn("List All Tokens", callback_data="list_all_tokens", style="primary", emoji="menu")],
    ])

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text(
            f"{pe('banned')} Admin only\n\nTomar ID: <code>{update.effective_user.id}</code>\n"
            f"ADMIN_ID: <code>{ADMIN_ID}</code>\n\n2 ta na mille Panel asbe na.", parse_mode='HTML')
        return
    await update.message.reply_text(
        f"{pe('settings')} <b>𝐀𝐝𝐦𝐢𝐧 𝐏𝐚𝐧𝐞𝐥</b>\n\nUser's/Tokens: {len(approved_tokens)}\n"
        f"Admin ID: <code>{ADMIN_ID}</code>",
        reply_markup=_admin_panel_kb(), parse_mode='HTML')

async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    u = update.effective_user
    match = f"{pe('verified')} You Are The Admin - /start Panel Will Come" if u.id == ADMIN_ID else f"{pe('banned')} You Are NOT Admin - ADMIN_ID Is Incorrect."
    await update.message.reply_text(
        f"{pe('id_card')} Your ID: <code>{u.id}</code>\n@{u.username or 'N/A'}\nADMIN_ID: <code>{ADMIN_ID}</code>\n\n{match}",
        parse_mode='HTML')

# ---------------- Telegram: message / media ----------------
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user or update.message.text is None:
        return
    text = update.message.text.strip()
    user = update.effective_user

    # Admin: search result
    if user.id == ADMIN_ID and ADMIN_ID in pending_search_user:
        pending_search_user.pop(ADMIN_ID, None)
        q = text.strip()
        q_low = q.lower().lstrip("@")
        matched = []
        for u in get_all_premium_users():
            trader = str(u.get("trader_id", ""))
            uid = str(u.get("user_id", ""))
            uname = str(u.get("username") or "").lstrip("@")
            fname = str(u.get("full_name") or u.get("first_name") or "")
            if q in (trader, uid) or (q_low and (q_low in uname.lower() or q_low in fname.lower())):
                matched.append(u)
        if not matched:
            kb_nf = [[pbtn("Back", callback_data="manage_premium", style="primary", emoji="back")],
                     [pbtn("Search Again", callback_data="search_premium", style="success", emoji="search")]]
            await update.message.reply_text(f"{pe('search')} Not found: {esc(q)}\n\nTrader ID / User ID / Name / Username দিয়ে আবার চেষ্টা করো।",
                                            reply_markup=InlineKeyboardMarkup(kb_nf), parse_mode='HTML')
            return
        txt = f"{pe('search')} Search Result ({len(matched)})\n\n"
        kb = []
        for idx, u in enumerate(matched[:5]):
            trader = u.get("trader_id", "N/A")
            status = u.get("status", "active")
            uname = str(u.get("username") or "-").lstrip("@")
            fname = u.get("full_name") or u.get("first_name") or "-"
            txt += (f"{idx+1}. ID:{esc(trader)} | User:{esc(u.get('user_id', 'N/A'))} | Name:{esc(fname)} | "
                    f"@{esc(uname)} | ${esc(u.get('amount', '0'))} | {esc(status)} | {u['token'][:8]}...\n")
            kb.append([
                pbtn(f"Delete {trader}", callback_data=f"delprem_{u['token'][:16]}", style="danger", emoji="delete"),
                pbtn(f"Suspend {trader}" if status == "active" else f"Unsuspend {trader}",
                     callback_data=f"susprem_{u['token'][:16]}",
                     style="danger" if status == "active" else "success",
                     emoji="suspended" if status == "active" else "play"),
            ])
        kb.append([pbtn("Back", callback_data="manage_premium", style="primary", emoji="back"),
                   pbtn("Search User", callback_data="search_premium", style="success", emoji="search")])
        await update.message.reply_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')
        return

    # Admin: custom message text
    if user.id == ADMIN_ID and ADMIN_ID in pending_custom_msg:
        target_uid = pending_custom_msg.pop(ADMIN_ID)
        try:
            await context.bot.send_message(chat_id=int(target_uid),
                text=f"{pe('mail')} <b>Admin:</b>\n\n{esc(text)}\n\n- GHOST Team Ghost", parse_mode='HTML')
            await update.message.reply_text(f" Sent to {target_uid}")
        except Exception as e:
            await update.message.reply_text(f"{pe('banned')} {esc(e)}", parse_mode='HTML')
        return

    # Pair signal: sudhu approved active user
    pair_key = text.upper().replace("/", "")
    if pair_key in PAIRS:
        rows = tokens_for_user(user.id)
        active = [d for _t, d in rows if d.get("status") == "active"]
        if not active and user.id != ADMIN_ID:
            blocked = [d for _t, d in rows if d.get("status") in ("suspended", "deleted")]
            if blocked:
                reason = "SUSPENDED - Admin er sathe contact koro" if blocked[0].get("status") == "suspended" else "DELETED - Admin er sathe contact koro"
                await update.message.reply_text(f"⊗ Signal blocked\n{reason}", parse_mode='HTML')
            else:
                await update.message.reply_text("⊗ Signal blocked\nAge Trader ID diye approve koro, tarpor signal paba.", parse_mode='HTML')
            return
        try:
            s = signal_engine.get_signal(pair_key, "FAST")
            sig = s.get("signal", "WAIT") if isinstance(s, dict) else "WAIT"
            emoji = f"{pe('up')}" if sig == "UP" else f"{pe('down')}" if sig == "DOWN" else f"{pe('pending')}"
            filt = s.get("filter") or {} if isinstance(s, dict) else {}
            msg = (f"{pe('stats')} <b>{pair_key}</b> {emoji} {esc(sig)} {esc(s.get('confidence', 0))}% "
                   f"Price {esc(s.get('price'))} RSI {esc(filt.get('rsi'))}")
            await update.message.reply_text(msg, parse_mode='HTML')
        except Exception as e:
            await update.message.reply_text(f"{pe('banned')} {esc(e)}", parse_mode='HTML')
        return

    if "#" in text:
        num_only = re.sub(r'[^0-9]', '', text)
        await update.message.reply_text(f"{pe('banned')} # ছাড়া ID দিন: {num_only}", parse_mode='HTML')
        return
    if not text.isdigit():
        if any(c.isdigit() for c in text):
            num_only = re.sub(r'[^0-9]', '', text)
            await update.message.reply_text(f"{pe('banned')} শুধু নাম্বার: {num_only}", parse_mode='HTML')
        else:
            await update.message.reply_text("Ghost ID পাঠান: 1234567\nEURUSD লিখে signal\n/start", parse_mode='HTML')
        return

    tid = text
    if len(tid) != 8:
        await update.message.reply_text(f"{pe('banned')} ID 8 digit", parse_mode='HTML')
        return

    # Channel join check: check fail hole approve atkabe na.
    try:
        member = await context.bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user.id)
        if member.status in ("left", "kicked"):
            kb_join = [[pbtn("Join করুন", url=CHANNEL_LINK, style="success", emoji="channel")],
                       [pbtn("Join হইছি", callback_data=f"recheck_{user.id}_{tid}", style="primary", emoji="verified")]]
            await update.message.reply_text("ভাই, আগে চ্যানেলে Join করেন।\nJoin ছাড়া Approve হবে না।",
                                            reply_markup=InlineKeyboardMarkup(kb_join), parse_mode='HTML')
            return
    except Exception as e:
        logging.error(f"JOIN CHECK ERR {e}")

    rows = tokens_for_user(user.id)
    old = None
    for _tok, data in rows:
        if data.get("status") == "active":
            old = data
            break
    if old is None and rows:
        old = rows[0][1]
    if old is not None and old.get("status") != "deleted":
        old_tid = old.get("trader_id", "N/A")
        kb_old = [[pbtn("Admin কে ID পাঠান", url="https://t.me/ghostsupportbd", style="danger", emoji="admin")]]
        if old.get("status") == "suspended":
            await update.message.reply_text(
                f"ভাই, আপনি Suspend আছেন।\nনতুন ID দিলে খুলবে না।\nআপনার Approve করা ID: <code>{esc(old_tid)}</code>\nID টা নিয়ে Admin কে SMS দেন",
                reply_markup=InlineKeyboardMarkup(kb_old), parse_mode='HTML')
        else:
            await update.message.reply_text(
                f"ভাই, আপনি Already Approve আছেন {pe('verified')}\nআপনার Approve করা ID: <code>{esc(old_tid)}</code>\nID টা Admin কে পাঠান",
                reply_markup=InlineKeyboardMarkup(kb_old), parse_mode='HTML')
        return

    user_trader_map[user.id] = tid
    user_username_map[user.id] = {"username": user.username, "first_name": user.first_name}
    kb = [
        [pbtn("হ্যাঁ, করেছি", callback_data=f"dpy_{user.id}_{tid}", style="success", emoji="yes"),
         pbtn("না, করিনি", callback_data=f"dpn_{user.id}_{tid}", style="danger", emoji="no")],
        [pbtn("Screenshot আছে", callback_data=f"proof_{user.id}_{tid}", style="primary", emoji="screenshot")],
    ]
    await update.message.reply_text(f" ID <code>{tid}</code> Received!\n{pe('wallet')} <b>ডিপোজিট করেছেন?</b>",
                                    reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')
    kb2 = [
        [pbtn("Send To Admin", url="https://t.me/ghostsupportbd", style="danger", emoji="admin"),
         pbtn("Send Done", callback_data=f"sentid_{user.id}_{tid}", style="success", emoji="verified")],
        [pbtn("Channel Join", url="https://t.me/premierghos", style="primary", emoji="channel"),
         pbtn("Join Done", callback_data=f"joindone_{user.id}_{tid}", style="success", emoji="verified")],
    ]
    await update.message.reply_text(
        f"<b>● {pe('warning')} ভাই, একবার Admin কে ID টা পাঠিয়ে রাখুন।\nপরে সমস্যা হলে এই ID দিয়েই ঠিক করে দিবো।</b>\n"
        "<b>● Channel এ Join করুন — Join ছাড়া বট পাবেন না।</b>",
        reply_markup=InlineKeyboardMarkup(kb2), parse_mode='HTML')
    try:
        if ADMIN_ID != 0:
            kb_admin = [
                [pbtn("Direct Approve", callback_data=f"ap_{user.id}_{tid}", style="success", emoji="approved"),
                 pbtn("Custom Msg", callback_data=f"cm_{user.id}", style="primary", emoji="edit")],
                [pbtn("Reject", callback_data=f"rj_{user.id}", style="danger", emoji="close")],
            ]
            await context.bot.send_message(chat_id=ADMIN_ID,
                text=f"{pe('mail')} <b>New ID</b>\nTrader ID: <code>{tid}</code>\nUser: <code>{user.id}</code> @{esc(user.username or 'N/A')}",
                reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
    except Exception as e:
        logging.error(f"Admin notify {e}")

async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    user = update.effective_user
    # Admin nije private e media dile storage_backup handle korbe.
    if user.id == ADMIN_ID and update.message.chat.type == "private" and ADMIN_ID not in pending_custom_msg:
        return
    if user.id == ADMIN_ID and ADMIN_ID in pending_custom_msg:
        target_uid = pending_custom_msg.pop(ADMIN_ID)
        try:
            cap = update.message.caption or "Admin file"
            if update.message.photo:
                await context.bot.send_photo(chat_id=int(target_uid),
                    photo=update.message.photo[-1].file_id, caption=f"{pe('mail')} {esc(cap)}", parse_mode='HTML')
            elif update.message.video:
                await context.bot.send_video(chat_id=int(target_uid),
                    video=update.message.video.file_id, caption=f"{pe('mail')} {esc(cap)}", parse_mode='HTML')
            elif update.message.document:
                await context.bot.send_document(chat_id=int(target_uid),
                    document=update.message.document.file_id, caption=f"{pe('mail')} {esc(cap)}", parse_mode='HTML')
            elif update.message.animation:
                await context.bot.send_animation(chat_id=int(target_uid),
                    animation=update.message.animation.file_id, caption=f"{pe('mail')} {esc(cap)}", parse_mode='HTML')
            elif update.message.sticker:
                await context.bot.send_sticker(chat_id=int(target_uid), sticker=update.message.sticker.file_id)
            else:
                await context.bot.send_message(chat_id=int(target_uid), text=f"{pe('mail')} {esc(cap)}", parse_mode='HTML')
            await update.message.reply_text(f" Media sent to {target_uid}")
        except Exception as e:
            await update.message.reply_text(f"{pe('banned')} {esc(e)}", parse_mode='HTML')
        return

    tid = user_trader_map.get(user.id, "N/A")
    user_username_map[user.id] = {"username": user.username, "first_name": user.first_name}
    kb = [[pbtn("হ্যাঁ, করেছি", callback_data=f"dpyM_{user.id}_{tid}", style="success", emoji="yes"),
           pbtn("না", callback_data=f"dpnM_{user.id}_{tid}", style="danger", emoji="no")]]
    await update.message.reply_text(f"⦿ Received ID {tid}\n＄ ডিপোজিট করেছেন?",
                                    reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')
    try:
        if ADMIN_ID != 0:
            cap = f"{pe('camera')} Proof User {user.id} @{user.username or 'N/A'} Trader {tid}"
            kb_admin = [[pbtn("Approve", callback_data=f"ap_{user.id}_{tid}", style="success", emoji="approved"),
                         pbtn("Custom Msg", callback_data=f"cm_{user.id}", style="primary", emoji="edit")],
                        [pbtn("Reject", callback_data=f"rj_{user.id}", style="danger", emoji="close")]]
            if update.message.photo:
                await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id,
                    caption=cap, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(kb_admin))
            elif update.message.video:
                await context.bot.send_video(chat_id=ADMIN_ID, video=update.message.video.file_id,
                    caption=cap, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(kb_admin))
            elif update.message.sticker:
                await context.bot.send_sticker(chat_id=ADMIN_ID, sticker=update.message.sticker.file_id)
                await context.bot.send_message(chat_id=ADMIN_ID, text=cap, parse_mode='HTML',
                    reply_markup=InlineKeyboardMarkup(kb_admin))
            elif update.message.document:
                await context.bot.send_document(chat_id=ADMIN_ID, document=update.message.document.file_id,
                    caption=cap, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(kb_admin))
            elif update.message.animation:
                await context.bot.send_animation(chat_id=ADMIN_ID, animation=update.message.animation.file_id,
                    caption=cap, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(kb_admin))
    except Exception as e:
        logging.error(f"Forward fail {e}")

# ---------------- Leave / auto-suspend ----------------
async def _suspend_for_leave(context, uid, uname, fname, notify_admin=True):
    changed = False
    for tok, info in list(approved_tokens.items()):
        if isinstance(info, dict) and str(info.get("user_id")) == str(uid) and info.get("status") == "active":
            info["status"] = "suspended"
            info["suspended_at"] = int(time.time())
            changed = True
    if changed:
        save_tokens()
        try:
            await context.bot.send_message(chat_id=int(uid),
                text="😔ভাই, আপনি চ্যানেল থেকে Leave নিছেন।\nতাই আপনার Signal বন্ধ করে দেওয়া হইছে।🥲\nআবার Join করে Admin কে বলেন।😊",
                parse_mode='HTML')
        except Exception:
            pass
        if notify_admin:
            try:
                await context.bot.send_message(chat_id=ADMIN_ID,
                    text=f"{pe('warning')} Auto Suspend\nUser {uid} ({esc(uname)}) Approve ছিল, Leave নেওয়ায় Suspend করা হইছে।", parse_mode='HTML')
            except Exception:
                pass
    return changed

async def on_leave(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cm = update.chat_member
    if not cm:
        return
    # Sudhu public channel theke leave holei suspend.
    if cm.chat.id != PUBLIC_CHANNEL_ID:
        return
    if cm.new_chat_member.status not in ("left", "kicked"):
        return
    u = cm.new_chat_member.user
    uid = str(u.id)
    uname = f"@{u.username}" if u.username else "N/A"
    fname = u.first_name or "N/A"
    print("LEAVE HIT", cm.chat.id, uid)
    try:
        await context.bot.send_message(chat_id=ADMIN_ID,
            text=f"{pe('warning')} কেউ Leave নিছে\nName: {esc(fname)}\nUsername: {esc(uname)}\nUser ID: <code>{uid}</code>\nচ্যানেল থেকে Leave নিছে।",
            parse_mode='HTML')
    except Exception:
        pass
    await _suspend_for_leave(context, uid, uname, fname)

async def check_leaves(context):
    for tok, info in list(approved_tokens.items()):
        if not isinstance(info, dict) or info.get("status") != "active":
            continue
        try:
            uid = int(info.get("user_id"))
        except Exception:
            continue
        try:
            m = await context.bot.get_chat_member(PUBLIC_CHANNEL_ID, uid)
            if m.status in ("left", "kicked"):
                await _suspend_for_leave(context, uid, "@" + str(info.get("username") or "-").lstrip("@"),
                                         info.get("full_name") or "-")
        except Exception:
            pass

async def test_leave(update, context):
    if not update.message or not update.effective_user:
        return
    uid = update.effective_user.id
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"{pe('warning')} Test Leave - User {uid} Leave নিছে", parse_mode='HTML')
        await update.message.reply_text("Test SMS গেছে, Admin পাইছে কিনা দেখো")
    except Exception as e:
        await update.message.reply_text(f"Test fail: {e}")

# ---------------- Telegram: callbacks ----------------
async def _safe_edit(q, text, reply_markup=None, parse_mode='HTML'):
    try:
        await q.edit_message_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
    except Exception as e:
        if "not modified" not in str(e).lower():
            try:
                await q.message.reply_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
            except Exception:
                pass

async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q or not update.effective_user:
        return
    d = q.data or ""
    user = update.effective_user
    print("CALLBACK HIT", d)
    # joindone e alert lagbe, tai age answer kori na oi case e.
    if not d.startswith("joindone_"):
        try:
            await q.answer()
        except Exception:
            pass

    if d == "how_id":
        await q.message.reply_text(f"{pe('camera')} Profile &gt; Trader ID copy, # ছাড়া", parse_mode='HTML')

    elif d.startswith("recheck_"):
        parts = d.split("_")
        uid = parts[1] if len(parts) > 1 else str(user.id)
        tid = parts[2] if len(parts) > 2 else "N/A"
        try:
            member = await context.bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=int(uid))
            if member.status in ("left", "kicked"):
                await _safe_edit(q, "🥲ভাই, এখনো Join হন নাই।\n😊আগে চ্যানেলে Join করেন।")
            else:
                await _safe_edit(q, f"{pe('verified')} Join Done ভাই।\nএখন আবার আপনার Trader ID টা পাঠান: <code>{esc(tid)}</code>")
        except Exception:
            await _safe_edit(q, f"{pe('robot')} আমি চেক করতে পারতেছি না,🥲 Admin কে বলেন।{pe('next')} @ghostsupportbd")

    elif d.startswith("sentid_"):
        parts = d.split("_")
        uid = parts[1] if len(parts) > 1 else str(user.id)
        tid = parts[2] if len(parts) > 2 else "N/A"
        try:
            kb_admin = [[pbtn("হ্যাঁ, পাইছি", callback_data=f"gotid_{uid}_{tid}", style="success", emoji="yes"),
                         pbtn("না, পাই নাই", callback_data=f"nogotid_{uid}_{tid}", style="danger", emoji="no")]]
            await context.bot.send_message(chat_id=ADMIN_ID,
                text=f"User বলছে ID পাঠাইছে।\nUser {uid} Trader {tid}\nআপনি কি পাইছেন?",
                reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
        except Exception as e:
            logging.error(f"sentid admin {e}")
        kb_join_only = [[pbtn("Channel Join", url="https://t.me/premierghos", style="primary", emoji="channel"),
                         pbtn("Join Done", callback_data=f"joindone_{user.id}_{tid}", style="success", emoji="verified")]]
        try:
            await q.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(kb_join_only))
        except Exception:
            pass
        await q.message.reply_text(f"{pe('yes')}ঠিক আছে ভাই, Admin কে জিজ্ঞেস করতেছি,{pe('next')} একটু Wait করেন।", parse_mode='HTML')

    elif d.startswith("gotid_"):
        if user.id != ADMIN_ID:
            return
        uid = d.split("_")[1]
        try:
            await context.bot.send_message(chat_id=int(uid),
                text="❤️ ভাই, চিন্তা করবেন না।\nID পেয়ে গেছি, ৫ মিনিট ওয়েট করেন, Admin চেক করে Approve করে দিচ্ছে। আপনি আমাদের পরিবারের একজন। 🤲")
        except Exception:
            pass
        await _safe_edit(q, f"{pe('verified')} Confirm করা হইছে, User কে জানানো হইছে।")

    elif d.startswith("nogotid_"):
        if user.id != ADMIN_ID:
            return
        uid = d.split("_")[1]
        try:
            await context.bot.send_message(chat_id=int(uid),
                text="🥲ভাই, Admin বলছে ID পায় নাই,😔 একটু পাঠিয়ে দেন,😊 পাঠিয়ে ID টা আবার আমাকে দিন।")
        except Exception:
            pass
        await _safe_edit(q, f"{pe('banned')} User কে আবার পাঠাতে বলা হইছে।")

    elif d.startswith("proof_"):
        parts = d.split("_")
        tid = parts[2] if len(parts) > 2 else "N/A"
        await q.message.reply_text(f"⦿ Screenshot দিন ID {tid}")

    elif d.startswith("joindone_"):
        parts = d.split("_")
        tid = parts[2] if len(parts) > 2 else user_trader_map.get(user.id, "N/A")
        try:
            m = await context.bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user.id)
            if m.status in ("member", "administrator", "creator"):
                try:
                    await q.answer("✓ Join Done")
                except Exception:
                    pass
                await _safe_edit(q,
                    f"<b>● {pe('warning')} ভাই, একবার Admin কে ID টা পাঠিয়ে রাখুন।\nপরে সমস্যা হলে এই ID দিয়েই ঠিক করে দিবো।</b>\n"
                    "<b>● Channel এ Join করুন — Join ছাড়া বট পাবেন না।</b>\n\n"
                    f"{pe('yes')} হ্যাঁ আপনি Join হয়েছেন, Admin এর Approved এর জন্য ৫-১০ মিনিট একটু Wait করেন।")
            else:
                await q.answer("🚫 আপনি চ্যানেলে Join হন নাই।", show_alert=True)
        except Exception:
            try:
                await q.answer("🚫 আপনি চ্যানেলে Join হন নাই।", show_alert=True)
            except Exception:
                pass

    elif d.startswith("dpyM_"):
        raw = d[len("dpyM_"):]
        sp = raw.split("_")
        uid = sp[0]
        trader_id = sp[1] if len(sp) > 1 else "N/A"
        try:
            kb_admin = [[pbtn("Approve Amount", callback_data=f"ap_{uid}_{trader_id}", style="success", emoji="approved"),
                         pbtn("Custom Msg", callback_data=f"cm_{uid}", style="primary", emoji="edit")],
                        [pbtn("Reject", callback_data=f"rj_{uid}", style="danger", emoji="close")]]
            await context.bot.send_message(chat_id=ADMIN_ID,
                text=f" Media + Deposit Claim User {uid} ID {trader_id}",
                reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
            await _safe_edit(q, f" Media claim sent ID {esc(trader_id)}")
        except Exception as e:
            await _safe_edit(q, f"Fail {esc(e)}")

    elif d.startswith("dpnM_"):
        raw = d[len("dpnM_"):]
        trader_id = raw.split("_")[1] if "_" in raw else "N/A"
        await _safe_edit(q, f"{pe('banned')} Deposit না ID {esc(trader_id)}")

    elif d.startswith("dpy_"):
        parts = d.split("_")
        uid = parts[1] if len(parts) > 1 else str(user.id)
        trader_id = parts[2] if len(parts) > 2 else "N/A"
        try:
            kb_admin = [[pbtn("Deposit Select", callback_data=f"ap_{uid}_{trader_id}", style="success", emoji="deposit"),
                         pbtn("Custom Msg", callback_data=f"cm_{uid}", style="primary", emoji="edit")],
                        [pbtn("Reject", callback_data=f"rj_{uid}", style="danger", emoji="close")]]
            await context.bot.send_message(chat_id=ADMIN_ID,
                text=f"{pe('deposit')} User Claims Deposit\nUser {uid} Trader {trader_id}",
                reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
            await _safe_edit(q, f" Claim sent Admin ID {esc(trader_id)}")
        except Exception as e:
            await _safe_edit(q, f"Fail {esc(e)}")

    elif d.startswith("dpn_"):
        parts = d.split("_")
        trader_id = parts[2] if len(parts) > 2 else "N/A"
        link_txt = f" Link: {esc(AFFILIATE_LINK)}" if AFFILIATE_LINK else ""
        await _safe_edit(q, f"{pe('banned')} Deposit করেন নাই ID {esc(trader_id)}{link_txt}")

    elif d.startswith("cmwrite_"):
        if user.id != ADMIN_ID:
            return
        uid = d.split("_")[1]
        pending_custom_msg[ADMIN_ID] = int(uid)
        await _safe_edit(q, f"{pe('edit')} Type Mode ON Member {uid} কে কি পাঠাবো? লিখুন।:")

    elif d.startswith("cmdep_"):
        if user.id != ADMIN_ID:
            return
        uid = d.split("_")[1]
        msg = f"{pe('mail')} Deposit Not Found\nLink থেকে Account করে যে কোনো $ Amount deposit koren\nLink: {AFFILIATE_LINK}"
        try:
            await context.bot.send_message(chat_id=int(uid), text=msg, disable_web_page_preview=True, parse_mode='HTML')
            await _safe_edit(q, f"{pe('next')} Sent to {uid}")
        except Exception as e:
            await _safe_edit(q, f"{pe('banned')} {esc(e)}")

    elif d.startswith("cmnolink_"):
        if user.id != ADMIN_ID:
            return
        uid = d.split("_")[1]
        msg = f"{pe('banned')} Link theke na\nNew account khulun: {AFFILIATE_LINK}"
        try:
            await context.bot.send_message(chat_id=int(uid), text=msg, disable_web_page_preview=True, parse_mode='HTML')
            await _safe_edit(q, f"{pe('ghost')} Sent to {uid}")
        except Exception as e:
            await _safe_edit(q, f"{pe('banned')} {esc(e)}")

    elif d.startswith("cmscreen_"):
        if user.id != ADMIN_ID:
            return
        uid = d.split("_")[1]
        try:
            await context.bot.send_message(chat_id=int(uid), text=f"{pe('camera')} Screenshot din Deposit History", parse_mode='HTML')
            await _safe_edit(q, f" Sent to {uid}")
        except Exception as e:
            await _safe_edit(q, f"{pe('banned')} {esc(e)}")

    elif d.startswith("cm_"):
        if user.id != ADMIN_ID:
            return
        uid = d.split("_")[1]
        kb_custom = [
            [pbtn("Deposit nai", callback_data=f"cmdep_{uid}", style="danger", emoji="no"),
             pbtn("Link theke na", callback_data=f"cmnolink_{uid}", style="danger", emoji="no")],
            [pbtn("Screenshot chai", callback_data=f"cmscreen_{uid}", style="primary", emoji="screenshot"),
             pbtn("Nije likhbo", callback_data=f"cmwrite_{uid}", style="success", emoji="edit")],
            [pbtn("Back", callback_data=f"ap_{uid}_{user_trader_map.get(int(uid), 'N/A') if str(uid).isdigit() else 'N/A'}",
                  style="primary", emoji="back")],
        ]
        await _safe_edit(q, f"{pe('edit')} Custom Select Member {uid}", reply_markup=InlineKeyboardMarkup(kb_custom))

    elif d == "admin_panel":
        if user.id != ADMIN_ID:
            return
        await _safe_edit(q,
            f"{pe('settings')} <b>𝐀𝐝𝐦𝐢𝐧 𝐏𝐚𝐧𝐞𝐥</b>\n\n<b>Tokens:</b> {len(approved_tokens)}\n"
            f"<b>Admin ID:</b> <code>{ADMIN_ID}</code>\n\n"
            f"<b>{pe('sparkles')} 𝘼𝙡𝙡 𝙪𝙨𝙚𝙧𝙨 𝙤𝙣 𝙩𝙝𝙞𝙨 𝙥𝙖𝙜𝙚, 𝙬𝙞𝙩𝙝 𝙩𝙤𝙠𝙚𝙣𝙨 {pe('sparkles')} || 🇧🇩{pe('sparkles')} টোকেনসহ — এই পেজে সকল ব্যবহারকারী আছে {pe('sparkles')}🇧🇩</b>",
            reply_markup=_admin_panel_kb())

    elif d == "admin_stats":
        if user.id != ADMIN_ID:
            return
        users = get_all_premium_users()
        active = len([u for u in users if u.get("status") == "active"])
        susp = len([u for u in users if u.get("status") == "suspended"])
        await _safe_edit(q,
            f"{pe('copy')} <b>STATS</b>\n\n<b>Total Tokens:</b> {len(approved_tokens)}\n"
            f"<b>Active:</b> {active}\n<b>Suspended:</b> {susp}\n<b>Admin:</b> {ADMIN_ID}",
            reply_markup=InlineKeyboardMarkup([[pbtn("Back", callback_data="admin_panel", style="primary", emoji="back")]]))

    elif d == "list_all_tokens":
        if user.id != ADMIN_ID:
            return
        users = get_all_premium_users()
        if not users:
            await _safe_edit(q, "𓀁 No premium users yet - Token nai, tai khali dekhay.",
                reply_markup=InlineKeyboardMarkup([[pbtn("Back", callback_data="admin_panel", style="primary", emoji="back")]]))
            return
        txt = f"{pe('menu')} <b>All Tokens ({len(users)})</b>\n\n"
        for idx, u in enumerate(users[:15]):
            txt += (f"{idx+1}. Trader:{esc(u.get('trader_id', '-'))} | User:{esc(u.get('user_id', '-'))} | "
                    f"${esc(u.get('amount', '-'))} | {esc(u.get('status', '-'))} | {u['token'][:8]}...\n")
        if len(users) > 15:
            txt += f"\n... +{len(users)-15} more - Search diye khujo\n"
        await _safe_edit(q, txt,
            reply_markup=InlineKeyboardMarkup([
                [pbtn("Manage Premium Users", callback_data="manage_premium", style="primary", emoji="users")],
                [pbtn("Back", callback_data="admin_panel", style="primary", emoji="back")],
            ]))

    elif d == "manage_premium":
        if user.id != ADMIN_ID:
            return
        pending_search_user.pop(ADMIN_ID, None)
        users = get_all_premium_users()
        if not users:
            await _safe_edit(q, "𓀁 No premium users yet",
                reply_markup=InlineKeyboardMarkup([[pbtn("Back", callback_data="admin_panel", style="primary", emoji="back")]]))
            return
        text = f"{pe('users')} <b>Premium Users ({len(users)})</b>\n\n"
        kb = []
        for idx, u in enumerate(users[:15]):
            trader = u.get("trader_id", "N/A")
            status = u.get("status", "active")
            text += (f"{idx+1}. ID:{esc(trader)} | User:{esc(u.get('user_id', 'N/A'))} | "
                     f"${esc(u.get('amount', '0'))} | {esc(status)} | {u['token'][:8]}...\n")
            kb.append([
                pbtn(f"Delete {trader}", callback_data=f"delprem_{u['token'][:16]}", style="danger", emoji="delete"),
                pbtn(f"Suspend {trader}" if status == "active" else f"Unsuspend {trader}",
                     callback_data=f"susprem_{u['token'][:16]}",
                     style="danger" if status == "active" else "success",
                     emoji="suspended" if status == "active" else "play"),
            ])
        if len(users) > 15:
            text += f"\n... +{len(users)-15} more - Search diye khujo\n"
        kb.append([pbtn("Refresh", callback_data="manage_premium", style="success", emoji="refresh"),
                   pbtn("Delete All", callback_data="del_all_premium", style="danger", emoji="delete")])
        kb.append([pbtn("Back", callback_data="admin_panel", style="primary", emoji="back"),
                   pbtn("Search User", callback_data="search_premium", style="success", emoji="search")])
        await _safe_edit(q, text, reply_markup=InlineKeyboardMarkup(kb))

    elif d == "search_premium":
        if user.id != ADMIN_ID:
            return
        pending_search_user[ADMIN_ID] = True
        await _safe_edit(q, f"{pe('search')} Search User\n\nTrader ID / User ID / Name / Username পাঠান:",
            reply_markup=InlineKeyboardMarkup([[pbtn("Back", callback_data="manage_premium", style="primary", emoji="back")]]))

    elif d.startswith("delprem_"):
        if user.id != ADMIN_ID:
            return
        token_part = d.split("_", 1)[1]
        full_token = find_token_by_prefix(token_part)
        if full_token:
            trader = approved_tokens[full_token].get("trader_id", "N/A")
            user_id = approved_tokens[full_token].get("user_id", "N/A")
            delete_premium_token(full_token)
            try:
                await context.bot.send_message(chat_id=int(user_id),
                    text=f"{pe('banned')} Your premium access (Trader ID {trader}) has been revoked by admin.\n\nContact admin via bot to request again.", parse_mode='HTML')
            except Exception:
                pass
            await _safe_edit(q, f" Deleted premium for Trader {esc(trader)} (User {esc(user_id)})\nToken {esc(token_part)}... removed\nUser can request again via bot.",
                reply_markup=InlineKeyboardMarkup([[pbtn("Back", callback_data="manage_premium", style="primary", emoji="back")]]))
        else:
            await _safe_edit(q, f"{pe('banned')} Token not found: {esc(token_part)}")

    elif d.startswith("susprem_"):
        if user.id != ADMIN_ID:
            return
        token_part = d.split("_", 1)[1]
        full_token = find_token_by_prefix(token_part)
        if full_token:
            data = approved_tokens[full_token]
            trader = data.get("trader_id", "N/A")
            user_id = data.get("user_id", "N/A")
            if data.get("status") == "active":
                suspend_premium_token(full_token)
                try:
                    await context.bot.send_message(chat_id=int(user_id),
                        text=f"Ⅱ Your premium access (Trader ID {trader}) has been suspended by admin.\nContact admin for details.")
                except Exception:
                    pass
                await _safe_edit(q, f"Ⅱ Suspended Trader {esc(trader)} (User {esc(user_id)})\nThey cannot use premium now.\nUse Unsuspend to restore.",
                    reply_markup=InlineKeyboardMarkup([[pbtn("Back", callback_data="manage_premium", style="primary", emoji="back")]]))
            else:
                unsuspend_premium_token(full_token)
                try:
                    await context.bot.send_message(chat_id=int(user_id),
                        text=f"▷ Your premium access (Trader ID {trader}) has been restored! ")
                except Exception:
                    pass
                await _safe_edit(q, f"▷ Unsuspended Trader {esc(trader)} (User {esc(user_id)})\nAccess restored.",
                    reply_markup=InlineKeyboardMarkup([[pbtn("Back", callback_data="manage_premium", style="primary", emoji="back")]]))
        else:
            await _safe_edit(q, f"{pe('banned')} Token not found: {esc(token_part)}")

    elif d == "del_all_premium":
        if user.id != ADMIN_ID:
            return
        kb = [[pbtn("Yes Delete ALL", callback_data="confirm_del_all", style="danger", emoji="delete")],
              [pbtn("Cancel", callback_data="manage_premium", style="success", emoji="verified")]]
        await _safe_edit(q, f"⊗⊘ Delete ALL {len(approved_tokens)} premium users?\nThis cannot be undone!\nUsers will need to request again.",
            reply_markup=InlineKeyboardMarkup(kb))

    elif d == "confirm_del_all":
        if user.id != ADMIN_ID:
            return
        count = len(approved_tokens)
        with _tokens_lock:
            approved_tokens.clear()
        save_tokens()
        await _safe_edit(q, f"⊗⊘ Deleted ALL {count} premium users\nThey can request again via bot.",
            reply_markup=InlineKeyboardMarkup([[pbtn("Back", callback_data="admin_panel", style="primary", emoji="back")]]))

    elif d == "back_admin":
        if user.id != ADMIN_ID:
            return
        await _safe_edit(q, f"{pe('settings')} Admin Panel", reply_markup=_admin_panel_kb())

    elif d.startswith("ap_"):
        if user.id != ADMIN_ID:
            return
        parts = d.split("_")
        uid = parts[1] if len(parts) > 1 else "N/A"
        trader_id = parts[2] if len(parts) > 2 else "N/A"
        if trader_id == "N/A" and str(uid).isdigit():
            trader_id = user_trader_map.get(int(uid), "N/A")
        amounts = [[0, 10, 20, 30], [40, 50, 60, 70], [80, 90, 100, 150],
                   [200, 250, 300, 500], [1000, 5, 15, 25]]
        kb = []
        for row in amounts:
            kb.append([
                pbtn(f"${a} FREE" if a == 0 else f"${a}",
                     callback_data=f"dep_{uid}_{trader_id}_{a}",
                     style="success" if a == 0 else "primary", emoji="deposit")
                for a in row
            ])
        kb.append([pbtn("Custom Msg", callback_data=f"cm_{uid}", style="primary", emoji="edit"),
                   pbtn("Reject", callback_data=f"rj_{uid}", style="danger", emoji="close"),
                   pbtn("Manage Premium", callback_data="manage_premium", style="primary", emoji="users")])
        await _safe_edit(q, f"＄＄ Deposit Select {esc(trader_id)} User {esc(uid)}",
                         reply_markup=InlineKeyboardMarkup(kb))

    elif d.startswith("dep_"):
        if user.id != ADMIN_ID:
            return
        try:
            parts = d.split("_")
            uid, trader_id, amount = parts[1], parts[2], parts[3]
            # Ager active token thakle notun token banabo na, oitai pathabo.
            existing = None
            for tok, data in tokens_for_user(uid):
                if data.get("status") == "active":
                    existing = tok
                    break
            if existing:
                premium_token = existing
            else:
                _uname = _fname = None
                _uinfo = user_username_map.get(int(uid)) if str(uid).isdigit() else None
                if isinstance(_uinfo, dict):
                    _uname = _uinfo.get("username")
                    _fname = _uinfo.get("first_name")
                if not _uname and not _fname:
                    try:
                        _chat = await context.bot.get_chat(int(uid))
                        _uname = _chat.username
                        _fname = _chat.first_name
                    except Exception:
                        pass
                premium_token = create_premium_token(trader_id, uid, amount,
                                                     username=_uname, full_name=_fname)
            premium_link = f"{WEBSITE_URL}/?access={premium_token}"
            kb = [
                [pbtn("PREMIUM ACCESS", url=premium_link, style="success", emoji="unlock")],
                [pbtn("Website", url=premium_link, style="primary", emoji="website")],
                [pbtn("Guide", callback_data="bookmark_guide", style="primary", emoji="help"),
                 pbtn("Channel", url=CHANNEL_LINK, style="primary", emoji="channel"),
                 pbtn("Academy", url=ACADEMY_LINK, style="primary", emoji="sparkles")],
            ]
            msg = f"""{pe('sparkles')} <b>𝐂𝐎𝐍𝐆𝐑𝐀𝐓𝐔𝐋𝐀𝐓𝐈𝐎𝐍𝐒</b> {pe('sparkles')}
{pe('diamond')} <b>𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐀𝐂𝐂𝐄𝐒𝐒 𝐔𝐍𝐋𝐎𝐂𝐊𝐄𝐃</b> {pe('diamond')} {pe('sparkles')}

{pe('id_card')} 𝗧𝗿𝗮𝗱𝗲𝗿 𝗜𝗱: <code>{esc(trader_id)}</code>
{pe('diamond')} 𝗧𝗶𝗲𝗿 : 𝗩𝗜𝗣 / 𝗘𝗹𝗶𝘁𝗲 𝗔𝗰𝗰𝗲𝘀𝘀
{pe('deposit')} 𝗗𝗲𝗽𝗼𝘀𝗶𝘁: ${esc(amount)}
{pe('verified')} 𝗦𝘁𝗮𝘁𝘂𝘀 : 𝗔𝗰𝘁𝗶𝘃𝗲 &amp; 𝗩𝗲𝗿𝗶𝗳𝗶𝗲𝗱

{pe('unlock')} 𝗬𝗼𝘂𝗿 𝗦𝗽𝗲𝗰𝗶𝗮𝗹 / 𝗣𝗿𝗲𝗺𝗶𝘂𝗺 𝗟𝗶𝗻𝗸
<code>{esc(premium_link)}</code>


সাধারণ লিংকে শুধু বেসিক আপডেট আর সীমিত অ্যাক্সেস থাকে—কিন্তু এই প্রাইভেট লিংকে আপনার জন্য উন্মুক্ত হচ্ছে সব Exclusive Channel, Priority Support এবং VIP সুবিধা।


- GHOST Team 
"""
            try:
                if os.path.exists('approved_sticker.jpg'):
                    with open('approved_sticker.jpg', 'rb') as sticker:
                        await context.bot.send_photo(chat_id=int(uid), photo=sticker,
                                                     caption=f" ID {trader_id} ${amount}")
            except Exception:
                pass
            await context.bot.send_message(chat_id=int(uid), text=msg,
                reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')
            await _safe_edit(q, f"{pe('yes')} Approved {esc(trader_id)} ${esc(amount)} -> {esc(uid)}\n{esc(premium_link)}")
        except Exception as e:
            logging.error(f"dep fail {traceback.format_exc()}")
            await _safe_edit(q, f"{pe('close')} Error {esc(e)}")

    elif d.startswith("rj_"):
        if user.id != ADMIN_ID:
            return
        uid = d.split("_")[1]
        try:
            await context.bot.send_message(chat_id=int(uid),
                text=f"{pe('close')} Rejected - Create New Account From The link", parse_mode='HTML')
            await _safe_edit(q, f"{pe('close')} Rejected")
        except Exception as e:
            await _safe_edit(q, f"Fail {esc(e)}")

    elif d == "bookmark_guide":
        guide = ("Bookmarklet: javascript:(function(){var s=document.createElement('script');"
                 f"s.src='{WEBSITE_URL}/ghost.js?v='+Date.now();document.body.appendChild(s);}})();")
        await q.message.reply_text(guide)

# ---------------- Run ----------------
def run_flask():
    port = int(os.environ.get("PORT", 10000))
    flask_app.run(host="0.0.0.0", port=port, use_reloader=False, threaded=True)

def run_bot():
    if not BOT_TOKEN:
        logging.error("BOT_TOKEN missing")
        return
    while True:
        try:
            app = ApplicationBuilder().token(BOT_TOKEN).build()
            app.add_handler(CommandHandler("start", start))
            app.add_handler(CommandHandler("admin", admin_command))
            app.add_handler(CommandHandler("myid", myid))
            app.add_handler(CommandHandler("help", help_command))
            app.add_handler(CommandHandler("privacy", privacy_command))
            app.add_handler(CommandHandler("description", description_command))
            app.add_handler(CommandHandler("myprofile", my_profile_command))
            app.add_handler(CommandHandler("win", set_result))
            app.add_handler(CommandHandler("loss", set_result))
            app.add_handler(CommandHandler("test_leave", test_leave))
            # Backup: admin private media -> storage. Group media proof hisebe jabe na.
            app.add_handler(MessageHandler(
                filters.ChatType.PRIVATE & (filters.PHOTO | filters.VIDEO | filters.Document.ALL | filters.ANIMATION),
                storage_backup))
            app.add_handler(MessageHandler(filters.UpdateType.CHANNEL_POST, signal_backup))
            app.add_handler(MessageHandler(filters.UpdateType.EDITED_CHANNEL_POST, signal_backup))
            app.add_handler(ChatMemberHandler(member_join_backup, ChatMemberHandler.CHAT_MEMBER))
            app.add_handler(ChatMemberHandler(on_leave, ChatMemberHandler.CHAT_MEMBER))
            app.add_handler(MessageHandler(filters.TEXT & filters.ChatType.GROUPS, group_msg_backup))
            app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
            app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO | filters.Sticker.ALL |
                                           filters.Document.ALL | filters.ANIMATION, handle_media))
            app.add_handler(CallbackQueryHandler(callbacks))
            logging.info(f"Bot polling ADMIN_ID={ADMIN_ID}")
            if app.job_queue:
                app.job_queue.run_repeating(check_leaves, interval=300, first=10)
            app.run_polling(allowed_updates=["message", "channel_post", "chat_member",
                                             "edited_channel_post", "callback_query"])
            break
        except Exception as e:
            logging.error(f"Bot polling crash (Timeout/Conflict), 5s por retry: {e}")
            time.sleep(5)
            continue

if __name__ == "__main__":
    if not BOT_TOKEN:
        print("BOT_TOKEN missing - running Flask only (Bot off, Website + API on)")
        run_flask()
    else:
        threading.Thread(target=run_flask, daemon=True).start()
        run_bot()
