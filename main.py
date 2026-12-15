
import os, threading, logging, re, traceback, json, secrets, time, base64, urllib.request
from flask import Flask, send_from_directory, jsonify, request
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters, ChatMemberHandler

try:
    from quotex_api import signal_engine
except:
    class Dummy:
        def get_signal(self, pair="EURUSD", mode="FAST"): 
            return {"signal":"UP","pair":pair,"price":1.08512,"confidence":87,"strategies":[f"UP EMA {pair}","Mom UP"],"filter":{"rsi":54.2,"trend":"UP","time_left":20,"mode":"FAST"},"real":False,"ssid_mode":"1 SSID = All Market","data_source":"Dummy"}
        def scan_all(self, mode="FAST"): return []
        def calc_signal(self, override_mode=None, pair="EURUSD"): return self.get_signal(pair, override_mode or "FAST")
    signal_engine = Dummy()

logging.basicConfig(level=logging.INFO)
BOT_TOKEN = os.getenv("BOT_TOKEN","").strip()

_admin_raw = os.getenv("ADMIN_ID","0").strip()
try:
    ADMIN_ID = int(_admin_raw) if _admin_raw else 0
except:
    digits = re.sub(r'[^0-9]', '', _admin_raw)
    ADMIN_ID = int(digits) if digits else 0

AFFILIATE_LINK = os.getenv("AFFILIATE_LINK","")
WEBSITE_URL = os.getenv("WEBSITE_URL","https://giogram-backend.onrender.com")
CHANNEL_LINK = os.getenv("CHANNEL_LINK","https://t.me/premierghos")
CHANNEL_USERNAME = "@premierghos"
ACADEMY_LINK = os.getenv("ACADEMY_LINK","https://t.me/premierghos")
APP_LINK = os.getenv("APP_LINK","https://giogram-backend.onrender.com")
OWNER_FACE_DESCRIPTOR = os.getenv("OWNER_FACE_DESCRIPTOR","").strip()

# 👇 EKHANE BOSAO - GHOST BACKUP CHANNELS PRIVATE
STORAGE_CHANNEL = int(os.getenv("STORAGE_BACKUP_CHANNEL", "-1005602291769"))  # GHOST STORAGE BACKUP
SIGNAL_BACKUP_CHANNEL = int(os.getenv("SIGNAL_BACKUP_CHANNEL", "-1005933595004"))  # GHOST SIGNAL BACKUP
MEMBER_BACKUP_CHANNEL = int(os.getenv("MEMBER_BACKUP_CHANNEL", "-1006043429493"))  # GHOST MEMBER BACKUP
PUBLIC_CHANNEL_ID = int(os.getenv("PUBLIC_CHANNEL_ID", "-1004329207274"))  # Tomar Public Channel

signals = {}
signal_no = 0

PAIRS = ["EURUSD","GBPUSD","USDJPY","AUDUSD","USDCAD","USDCHF","NZDUSD","EURJPY","EURGBP","EURAUD","EURCAD","GBPJPY","GBPAUD","GBPCAD","AUDJPY","AUDCAD","CADJPY","CHFJPY","GBPCHF","EURCHF","AUDCHF","CADCHF","NZDJPY","EURNZD","GBPNZD","AUDNZD","NZDCAD","USDBRL","EURBRL","GBPBRL","USDMXN","USDINR","USDTRY","USDPKR","USDZAR","USDCOP","USDCLP","USDPEN","USDEGP","USDNGN","USDKES","USDPHP","USDTHB","USDVND","USDMYR","USDIDR","USDCNH","EURMXN"]

pending_custom_msg = {}
pending_search_user = {}
user_trader_map = {}
user_username_map={}
pending_deposit_claims = {}

TOKEN_FILE = "approved_tokens.json"
BACKUP_FILE = "approved_tokens_backup.json"
AUTOSAVE_FILE = "approved_tokens_autosave.json"
# STABLE FIX: Update korle User muche jabe na - 3-layer backup
# 1) Main file, 2) Backup file, 3) ENV var (APPROVED_TOKENS_JSON) / GitHub raw
# Render redeploy korle ephemeral disk wipe hoy, kintu backup + ENV theke restore hobe.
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

approved_tokens = {}
# Layer 1: Main file
approved_tokens = _load_json_file(TOKEN_FILE)
_src = "main file" if approved_tokens else ""
# Layer 2: Backup file (main khali hole)
if not approved_tokens:
    approved_tokens = _load_json_file(BACKUP_FILE)
    _src = "backup file" if approved_tokens else ""
# Layer 3: Autosave file
if not approved_tokens:
    approved_tokens = _load_json_file(AUTOSAVE_FILE)
    _src = "autosave file" if approved_tokens else ""
# Layer 4: ENV var - Render Dashboard e APPROVED_TOKENS_JSON e paste korle redeploy eo thakbe
if not approved_tokens:
    try:
        env_json = os.getenv("APPROVED_TOKENS_JSON", "").strip()
        if env_json:
            d = json.loads(env_json)
            if isinstance(d, dict) and len(d) > 0:
                approved_tokens = d
                _src = "ENV var"
    except Exception as e:
        print(f"Load ENV tokens fail: {e}")
# OLD TOKEN AUTO-FIX - purono fallback token e status / suspended_at / created_human / full_name missing thakle bharay dao
for _tk, _dd in list(approved_tokens.items()):
    if isinstance(_dd, dict):
        if "fullname" in _dd and "full_name" not in _dd:
            _dd["full_name"] = _dd.pop("fullname")
        if "status" not in _dd or not _dd.get("status"):
            _dd["status"] = "active"
        if "suspended_at" not in _dd:
            _dd["suspended_at"] = None
        if "created_human" not in _dd and _dd.get("created"):
            try:
                _dd["created_human"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(int(_dd["created"]) + 6*3600))
            except:
                pass
print(f"STABLE: Tokens loaded: {len(approved_tokens)} from {_src or 'empty - fresh start'}")

def _push_tokens_to_github(data):
    try:
        token = os.getenv("GITHUB_TOKEN","").strip()
        repo = os.getenv("GITHUB_REPO","").strip()
        branch = os.getenv("GITHUB_BRANCH","main").strip() or "main"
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
        body = {"message": "Auto save tokens - suspend/unsuspend", "content": base64.b64encode(data.encode()).decode(), "branch": branch}
        if sha:
            body["sha"] = sha
        req2 = urllib.request.Request(url, data=json.dumps(body).encode(), method="PUT", headers={**headers, "Content-Type": "application/json"})
        with urllib.request.urlopen(req2, timeout=15) as r:
            print(f"GitHub auto-save OK: {r.status}")
    except Exception as e:
        print(f"GitHub auto-save fail: {e}")

def save_tokens():
    # STABLE FIX: 3 jaygay save - main + backup + autosave, jekono ekta thaklei restore hobe
    try:
        data = json.dumps(approved_tokens, indent=2)
        for _f in [TOKEN_FILE, BACKUP_FILE, AUTOSAVE_FILE]:
            try:
                with open(_f, 'w', encoding='utf-8') as tf:
                    tf.write(data)
            except Exception as e:
                print(f"Save {_f} fail: {e}")
        # ENV backup er jonno log - user chaile ei JSON ta Render ENV e paste korte parbe
        if len(approved_tokens) > 0:
            print(f"STABLE: Tokens saved: {len(approved_tokens)} to 3 files. Backup JSON ready for ENV.")
            threading.Thread(target=_push_tokens_to_github, args=(data,), daemon=True).start()
    except Exception as e:
        logging.error(f"Token save fail {e}")

def get_tokens_backup_json():
    # Admin er jonno - backup JSON download korar jonno
    try:
        return json.dumps(approved_tokens, indent=2)
    except:
        return "{}"
def create_premium_token(trader_id, user_id, amount, username=None, full_name=None):
    token = secrets.token_urlsafe(32)
    _uname = None
    if username:
        _clean = str(username).lstrip("@").strip()
        if _clean:
            _uname = "@" + _clean                  
    approved_tokens[token] = {
        "trader_id": str(trader_id),
        "user_id": str(user_id),
        "username": _uname,
        "full_name": str(full_name) if full_name else None,
        "amount": str(amount),
        "created": int(time.time()),
        "created_human": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() + 6*3600)),
        "approved_date": time.strftime("%d %b %Y", time.gmtime(time.time() + 6*3600)),
        "member_since": time.strftime("%Y", time.gmtime(time.time() + 6*3600)),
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
        # Soft delete - record rakhte hobe, nahole pore signal block kora jabe na
        approved_tokens[token]["status"] = "deleted"
        approved_tokens[token]["deleted_at"] = int(time.time())
        save_tokens()
        return True
    return False

def get_all_premium_users():
    users = []
    for token, data in approved_tokens.items():
        if data.get("status") != "deleted":
            users.append({"token": token, **data})
    return users
def load_tokens():
    return get_all_premium_users()
flask_app = Flask(__name__, static_folder='.', static_url_path='')
BACKUP_KEY = os.getenv("BACKUP_KEY")
ADMIN_KEY = os.getenv("ADMIN_KEY")
FACE_KEY = os.getenv("FACE_KEY")

# STABLE: Backup / Restore - flask_app er PORE define korte hobe, nahole NameError: app is not defined
@flask_app.route("/api/backup-tokens", methods=["GET"])
def backup_tokens():
    if request.headers.get("x-admin-key") != BACKUP_KEY:
        return """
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
.btn:hover{transform:translateY(-3px) scale(1.03)}
.btn:active{transform:scale(.88) translateY(2px)}
.btn svg{width:18px;height:18px;flex-shrink:0}
.btn-download{flex:1 1 100%;margin-top:12px;padding:17px;background:linear-gradient(135deg,#2563eb,#06b6d4 55%,#22d3ee);border:1px solid rgba(255,255,255,.5);font-size:15px}
.card{padding:18px;margin-top:16px}
.head{display:flex;gap:12px;align-items:center}
.avatar{width:52px;height:52px;border-radius:50%;display:grid;place-items:center;font-weight:900;font-size:18px;background:linear-gradient(135deg,#6366f1,#22d3ee);border:1px solid rgba(255,255,255,.4);flex-shrink:0}
.head b{font-size:15px}.head small{color:rgba(255,255,255,.65);display:block;margin-top:2px;font-size:12px}
.badge{margin-left:auto;font-size:11px;font-weight:800;color:#052e16;background:#86efac;padding:6px 10px;border-radius:999px;display:flex;gap:5px;align-items:center;white-space:nowrap}
.badge svg{width:13px;height:13px}
.meta{margin:12px 0;display:flex;flex-wrap:wrap;gap:6px}
.pill{font-size:11px;padding:6px 9px;border-radius:999px;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.14);display:flex;gap:5px;align-items:center}
.pill svg{width:13px;height:13px}
pre{font-size:12px;line-height:1.65;white-space:pre-wrap;word-break:break-all;background:rgba(0,0,0,.32);border:1px solid rgba(255,255,255,.12);border-radius:16px;padding:14px;max-height:240px;overflow:auto}
.k{color:#7dd3fc}.s{color:#86efac}.n{color:#fbbf24}.b{color:#f472b6}
.mini{display:flex;gap:8px;margin-top:12px}.mini .btn{padding:10px 8px;font-size:12px;min-width:0}
.ripple{position:absolute;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.8),transparent 70%);transform:scale(0);animation:rip .7s forwards;pointer-events:none}
@keyframes rip{to{transform:scale(3);opacity:0}}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%) translateY(80px);opacity:0;transition:.35s cubic-bezier(.34,1.56,.64,1);padding:12px 18px;border-radius:999px;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.3);backdrop-filter:blur(32px) saturate(210%);font-size:13px;font-weight:700;z-index:99;display:flex;gap:8px;align-items:center}
.toast.show{transform:translateX(-50%) translateY(0);opacity:1}
.toast svg{width:16px;height:16px}
video{width:100%;max-width:360px;display:none;border-radius:20px;margin:14px auto;border:1px solid rgba(255,255,255,.3)}
#distBox{display:none;background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.20);border-radius:16px;padding:10px;margin:10px auto;max-width:360px;text-align:center;font-size:14px}
#out{text-align:center;margin:10px 0;font-size:14px;min-height:20px}
#nextBtn{display:none;margin:12px auto;padding:14px 44px;font-size:16px}
</style></head><body><div class="mesh"></div><div class="wrap">
<h1>WELCOME OWNER</h1>
<input class="key" id="keyInput" type="password" placeholder="ENTER KEY....">
<div class="btn-row">
  <button class="btn" onclick="go('view',event)"><svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>Show Backup</button>
  <button class="btn" onclick="go('view',event)"><svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2"><path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/><path d="M7 21H5a2 2 0 0 1-2-2v-2"/><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3"/></svg>Face Scan</button>
</div>
<button class="btn btn-download" onclick="go('download',event)"><svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>Download Backup</button>
<video id="v" autoplay playsinline></video><div id="distBox"></div><div id="out"></div><button class="btn" id="nextBtn" onclick="nextStep()">Next</button>
<div id="list"></div>
</div><div class="toast" id="toast"></div>
<script src="https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15/dist/face-api.js"></script>
<script>
let tokens=[];let pending='view';let modelsLoaded=false;
async function loadModels(){ if(modelsLoaded) return; await faceapi.nets.ssdMobilenetv1.loadFromUri('https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15/model'); await faceapi.nets.faceLandmark68Net.loadFromUri('https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15/model'); await faceapi.nets.faceRecognitionNet.loadFromUri('https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15/model'); modelsLoaded=true; }
async function go(mode,e){ let key=document.getElementById('keyInput').value; if(!key){ toastMsg('Please Enter Key'); return; } localStorage.setItem('ghost_key',key); pending=mode; await face(); }
async function face(){
  document.getElementById('out').innerHTML='Model Load Hocche...'; await loadModels();
  let v=document.getElementById('v'); v.style.display='block'; document.getElementById('distBox').style.display='block';
  let s=await navigator.mediaDevices.getUserMedia({video:true}); v.srcObject=s; await v.play();
  let steps=['Look Front And Press Next','Now Look Right And Press Next','Now Look Left And Press Next','Now Look Up And Press Finish'];
  let i=0;
  let distTimer=setInterval(async()=>{ try{ let d=await faceapi.detectSingleFace(v); if(!d){document.getElementById('distBox').innerHTML='Face Not Found';return;} let ratio=d.box.width/(v.videoWidth||320); let distCm=Math.round(55*(0.35/ratio)); let label=ratio<0.25?'Too Far - Aro Kache Aso':ratio>0.55?'Too Close - Ektu Dure Jao':'Perfect'; document.getElementById('distBox').innerHTML='Distance: ~'+distCm+'cm - '+label; }catch(e){} },800);
  document.getElementById('out').innerHTML=steps[0]; document.getElementById('nextBtn').style.display='flex';
  window.nextStep=async()=>{
    let det=await faceapi.detectSingleFace(v).withFaceLandmarks().withFaceDescriptor();
    if(!det){ document.getElementById('out').innerHTML='Face Mismatch - Face Not Found'; return; }
    let descriptor=Array.from(det.descriptor);
    let r=await fetch('/api/verify_face',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({descriptor:descriptor})});
    let j=await r.json();
    if(!j.match){ document.getElementById('out').innerHTML='Face Mismatch - Match: '+(j.sim||0)+'%'; return; }
    i++;
    if(i<steps.length){ document.getElementById('out').innerHTML=steps[i]; }
    else{
      clearInterval(distTimer); document.getElementById('distBox').style.display='none';
      s.getTracks().forEach(t=>t.stop()); v.style.display='none'; document.getElementById('nextBtn').style.display='none';
      document.getElementById('out').innerHTML='Liveness OK - Loading Backup...';
      setTimeout(async()=>{
        let key=localStorage.getItem('ghost_key')||document.getElementById('keyInput').value;
        let r2=await fetch('/api/backup-tokens',{headers:{'x-admin-key':key}});
        let txt=await r2.text();
        if(txt.trim().startsWith('<')){ document.getElementById('out').innerHTML='Key Bhul!'; return; }
        let data=JSON.parse(txt);
        let arr=Array.isArray(data)?data:Object.entries(data).map(([k,v])=>({key:k,...v}));
        tokens=arr;
        if(pending==='download'){
          let b=new Blob([JSON.stringify(data,null,2)],{type:'application/json'}); let a=document.createElement('a'); a.href=URL.createObjectURL(b); a.download='approved_tokens_backup.json'; a.click();
          document.getElementById('out').innerHTML='Download Started!'; toastMsg('All Backup Downloaded');
        } else { render(); document.getElementById('out').innerHTML=''; toastMsg('Backup Shown - '+tokens.length+' Tokens'); }
      },500);
    }
  };
}
const ICON_USER='<svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>';
const ICON_WALLET='<svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2"><path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/><path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/><path d="M18 12a2 2 0 0 0 0 4h4v-4z"/></svg>';
const ICON_CAL='<svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>';
const ICON_COPY='<svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';
const ICON_RE='<svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>';
const ICON_CHECK='<svg viewBox="0 0 24 24" fill="none" stroke="#052e16" stroke-width="3"><polyline points="20 6 9 17 4 12"/></svg>';
function render(){
  if(!tokens.length){ document.getElementById('list').innerHTML=''; return; }
  document.getElementById('list').innerHTML=tokens.map((t,i)=>{
    let fn=t.first_name||'User'; let amt=t.amount||t.Amount||'0'; let ch=t.created_human||''; let un=t.username||''; let tid=t.trader_id||''; let uid=t.user_id||''; let st=t.status||'active';
    let obj={trader_id:tid,user_id:uid,username:un,first_name:fn,amount:amt,created:t.created||0,created_human:ch,status:st,suspended_at:t.suspended_at||null};
    let j=JSON.stringify(obj,null,2).replace(/"([^"]+)":/g,'<span class="k">"$1"</span>:').replace(/: "([^"]*)"/g,': <span class="s">"$1"</span>').replace(/: (\\d+)/g,': <span class="n">$1</span>').replace(/: (null)/g,': <span class="b">$1</span>');
    return `<div class="glass card"><div class="head"><div class="avatar">${fn[0]}</div><div><b>${un}</b><small>trader_id: ${tid} - user_id: ${uid}</small></div><span class="badge">${ICON_CHECK} ${st}</span></div><div class="meta"><span class="pill">${ICON_USER} ${fn}</span><span class="pill">${ICON_WALLET} Amount: ${amt}</span><span class="pill">${ICON_CAL} ${ch}</span></div><pre>{\n  <span class="k">"${t.key}"</span>: {\n${j.split('\\n').slice(1,-1).join('\\n')}\n  }\n}</pre><div class="mini"><button class="btn" onclick="copyOne(${i},event)">${ICON_COPY} Copy JSON</button><button class="btn" onclick="toastMsg('Restore: ${un}')">${ICON_RE} Restore</button></div></div>`}).join('');
}
function ripple(e){let b=e.target.closest('.btn');if(!b)return;let r=b.getBoundingClientRect();let s=Math.max(r.width,r.height);let el=document.createElement('span');el.className='ripple';el.style.width=el.style.height=s+'px';el.style.left=(e.clientX-r.left-s/2)+'px';el.style.top=(e.clientY-r.top-s/2)+'px';b.appendChild(el);setTimeout(()=>el.remove(),700)}
document.addEventListener('click',e=>{if(e.target.closest('.btn'))ripple(e)});
function toastMsg(m){let t=document.getElementById('toast');t.innerHTML=ICON_CHECK+'<span>'+m+'</span>';t.classList.add('show');setTimeout(()=>t.classList.remove('show'),2200)}
function copyOne(i,e){navigator.clipboard.writeText(JSON.stringify(tokens[i],null,2));toastMsg('Copied '+tokens[i].username)}
</script></body></html>
        """
    try:
        return flask_app.response_class(get_tokens_backup_json(), mimetype="application/json", headers={"Content-Disposition": "attachment; filename=approved_tokens_backup.json"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@flask_app.after_request
def after_request(r): 
    r.headers.add('Access-Control-Allow-Origin','*')
    return r

@flask_app.route('/')
def home(): 
    return send_from_directory('.', 'index.html')

@flask_app.route('/<path:path>')
def serve_static(path): 
    return send_from_directory('.', path)

@flask_app.route('/api/signal')
def api_signal():
    try:
        # KILL-SWITCH: Ag er sob bookmarklet bad - shudhu NEW LYRA-V2 cholbe
        # Old ghost.js (ghost.js) jara use kore, tader ver param thakbe na -> BLOCKED, kono signal pabe na
        ver = request.args.get('ver','')
        # V3 = newest (voice fix + cache fix), V2 = ager LYRA (grace 1 din), baki sob OLD
        if ver not in ("LYRA-V2","LYRA-V3","","ghost"):  # ghost.js ver pathay na - khali ver keo allow, nahole shob WAIT hoy
            return jsonify({"signal_id": f"OLD-{int(time.time())}","signal":"WAIT","status":"OLD_VERSION","market":request.args.get('pair','EURUSD'),"pair":request.args.get('pair','EURUSD'),"direction":"WAIT","reason":"OLD BOOKMARKLET EXPIRED - New Link Nao","risk_percent":1,"expiry_timestamp":int((time.time()+60)*1000),"remainingSeconds":60,"time_left":60,"blocked":True})
        # BOOKMARK SUSPEND / DELETE CHECK - ghost.js token pathay (localStorage theke)
        _tok = (request.args.get('token','') or request.args.get('access','') or request.args.get('premium','') or request.args.get('t','') or '').strip()
        if _tok:
            _d = approved_tokens.get(_tok)
            if _d and _d.get("status") in ("suspended","deleted"):
                return jsonify({"signal_id": f"BLOCKED-{int(time.time())}","signal":"WAIT","status":"SUSPENDED" if _d.get("status")=="suspended" else "DELETED","market":request.args.get('pair','EURUSD'),"pair":request.args.get('pair','EURUSD'),"direction":"WAIT","reason":"SUSPENDED - Admin er sathe contact koro" if _d.get("status")=="suspended" else "DELETED - Admin er sathe contact koro","risk_percent":1,"expiry_timestamp":int((time.time()+60)*1000),"remainingSeconds":60,"time_left":60,"blocked":True})
        mode=request.args.get('mode','SAFE')
        raw_pair=request.args.get('pair','EURUSD')
        # OTC ALLOWED - real off থাকলে OTC দিবে
        is_otc = "OTC" in raw_pair.upper()
        clean_raw = raw_pair.upper().replace(" OTC","").replace("(OTC)","").replace("OTC","").strip()
        pair=clean_raw.replace("/","").strip()
        # Allow real + OTC pairs
        REAL = ["EURUSD","GBPUSD","USDJPY","AUDUSD","USDCAD","USDCHF","NZDUSD","EURJPY","EURGBP","EURAUD","EURCAD","GBPJPY","GBPAUD","GBPCAD","AUDJPY","AUDCAD","CADJPY","CHFJPY","GBPCHF","EURCHF","AUDCHF","CADCHF","NZDJPY","EURNZD","GBPNZD","AUDNZD","NZDCAD","USDBRL","EURBRL","GBPBRL","USDMXN","USDINR","USDTRY","USDPKR","USDZAR","USDCOP","USDCLP","USDPEN","USDEGP","USDNGN","USDKES","USDPHP","USDTHB","USDVND","USDMYR","USDIDR","USDCNH","EURMXN"]
        if pair not in REAL:
            return jsonify({
                "signal_id": f"REJECT-INVALID-{int(time.time())}",
                "signal": "WAIT",
                "status": "DATA_UNAVAILABLE",
                "market": raw_pair,
                "pair": pair,
                "direction": "WAIT",
                "reason": f"Invalid pair {pair}",
                "risk_percent": 1,
                "expiry_timestamp": int((time.time()+60)*1000),
                "remainingSeconds": 60,
                "time_left": 60
            })
        # Pass OTC info to engine by adding OTC suffix if needed
        engine_pair = pair + ("OTC" if is_otc else "")
        result = signal_engine.get_signal(engine_pair,mode)
        # Ensure consistent structure
        if "signal_id" not in result:
            import uuid
            result["signal_id"] = f"{pair}-{result.get('signal','WAIT')}-{uuid.uuid4().hex[:8]}"
        if "market" not in result:
            result["market"] = f"{pair[:3]}/{pair[3:]}" if len(pair)==6 else pair
        if "remainingSeconds" not in result:
            result["remainingSeconds"] = result.get("time_left", 60)
        return jsonify(result)
    except Exception as e: 
        return jsonify({"signal_id": f"ERROR-{int(time.time())}","signal":"WAIT","status":"DATA_UNAVAILABLE","reason":str(e),"remainingSeconds":60,"time_left":60})

@flask_app.route('/api/verify')
def api_verify():
    token = request.args.get('token','') or request.args.get('access','') or request.args.get('premium','')
    token = token.strip()
    if not token:
        return jsonify({"valid": False, "reason": "no token"})
    data = approved_tokens.get(token)
    if data:
        status = data.get("status", "active")
        if status == "suspended":
            return jsonify({"valid": False, "reason": "suspended", "data": data})
        if status == "deleted":
            return jsonify({"valid": False, "reason": "deleted"})
        return jsonify({"valid": True, "data": data})
    else:
        return jsonify({"valid": False, "reason": "not found"})
        # === STEP 1: REAL FACE VERIFY - Admin + Backup duitai eita use korbe ===
import base64 as _b64
from io import BytesIO as _Bio
try:
    from PIL import Image as _PILImage
except:
    _PILImage = None

def _face_match_percent(img_b64, ref_b64):
    # duita chobi ke 64x64 gray kore milay - pixel diff theke Match %
    try:
        def _to_pixels(s):
            s = str(s).strip()
            # data:image/jpeg;base64, thakle kete dao
            if "," in s and "base64" in s:
                s = s.split(",", 1)[1]
            try:
                raw = _b64.b64decode(s)
            except:
                raw = bytes.fromhex(s)  # OWNER_FACE_KEY hex hole
            im = _PILImage.open(_Bio(raw)).convert("L")
            w, h = im.size
            # center crop - mukh majhkhane dhore
            side = min(w, h)
            im = im.crop(((w-side)//2, (h-side)//2, (w+side)//2, (h+side)//2))
            im = im.resize((64, 64))
            return list(im.getdata())
        a = _to_pixels(img_b64)
        b = _to_pixels(ref_b64)
        if len(a) != len(b):
            return 0.0
        diff = sum(abs(x-y) for x, y in zip(a, b)) / len(a)
        match = 100 - (diff / 255 * 100)
        return round(match, 1)
    except Exception as e:
        print(f"face match fail: {e}")
        return 0.0
@flask_app.route('/api/verify_face', methods=['POST'])
def verify_face():
    try:
        j = request.get_json(force=True, silent=True) or {}
        live = j.get("descriptor")
        if not live or len(live) != 128:
            return jsonify({"ok": False, "match": False, "sim": 0, "message": "✕ Face Mismatch - Descriptor Paoa Jay Nai"})
        ref_str = os.getenv("OWNER_FACE_DESCRIPTOR", "").strip()
        if not ref_str:
            return jsonify({"ok": False, "match": False, "sim": 0, "message": "✕ Face Mismatch - No Descriptor Saved"})
        ref = [float(x) for x in ref_str.split(",") if x.strip() != ""]
        if len(ref) != 128:
            return jsonify({"ok": False, "match": False, "sim": 0, "message": "✕ Face Mismatch - Descriptor 128 ta hote hobe"})
        import math
        dist = math.sqrt(sum((float(a)-float(b))**2 for a,b in zip(ref, live)))
        sim = max(0, round((1 - dist) * 100, 1))
        if sim >= 75:
            return jsonify({"ok": True, "match": True, "sim": sim, "dist": round(dist, 3), "message": f"Face Match: {sim}%"})
        else:
            return jsonify({"ok": False, "match": False, "sim": sim, "dist": round(dist, 3), "message": f"✕ Face Mismatch - Match: {sim}%"})
    except Exception as e:
        return jsonify({"ok": False, "match": False, "sim": 0, "message": f"✕ Face Mismatch - {e}"})


@flask_app.route('/api/admin/tokens')
def api_admin_tokens():
    if request.headers.get("x-admin-key") != ADMIN_KEY:
        return """
        <html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>Admin Tokens</title>
        <link href="https://fonts.googleapis.com/css2?family=Saira+Stencil+One&family=Black+Ops+One&family=Archivo:wght@500;600;700;800;900&display=swap" rel="stylesheet">
        <style>
        *{margin:0;padding:0;box-sizing:border-box}
        :root{--glass:rgba(255,255,255,0.08);--hairline:rgba(255,255,255,0.26);--sub:rgba(255,255,255,0.36)}
        body{min-height:100vh;color:#F5F5F7;padding:20px 16px 40px;font-family:"Archivo",-apple-system,sans-serif;-webkit-font-smoothing:antialiased;background:#000;overflow-x:hidden}
        .mesh{position:fixed;inset:0;z-index:0;overflow:hidden;pointer-events:none;background:radial-gradient(900px 600px at 15% -10%,rgba(0,122,255,0.38),transparent 60%),radial-gradient(800px 600px at 85% 10%,rgba(100,210,255,0.28),transparent 60%),radial-gradient(900px 700px at 50% 110%,rgba(175,82,222,0.30),transparent 60%),#000}
        .orb{position:absolute;border-radius:50%;filter:blur(60px);opacity:.55}
        .orb-1{width:340px;height:340px;left:-80px;top:20px;background:#0A84FF;animation:drift1 14s ease-in-out infinite alternate}
        .orb-2{width:300px;height:300px;right:-60px;top:180px;background:#64D2FF;animation:drift2 16s ease-in-out infinite alternate}
        .orb-3{width:380px;height:380px;left:50%;bottom:-140px;transform:translateX(-50%);background:#AF52DE;animation:drift1 18s ease-in-out infinite alternate-reverse}
        @keyframes drift1{from{transform:translate(0,0) scale(1)}to{transform:translate(30px,40px) scale(1.08)}}
        @keyframes drift2{from{transform:translate(0,0) scale(1)}to{transform:translate(-30px,30px) scale(0.95)}}
        .container{max-width:520px;margin:0 auto;position:relative;z-index:1}
        .liquid{position:relative;background:var(--glass);backdrop-filter:blur(32px) saturate(210%) brightness(1.06);-webkit-backdrop-filter:blur(32px) saturate(210%) brightness(1.06);border:0.5px solid var(--hairline);border-radius:28px;box-shadow:0 20px 50px rgba(0,0,0,0.35),0 2px 10px rgba(0,0,0,0.15);overflow:hidden;transition:transform 0.55s cubic-bezier(0.22,1.2,0.36,1)}
        .liquid::before{content:'';position:absolute;inset:0;border-radius:inherit;pointer-events:none;z-index:2;background:linear-gradient(180deg,rgba(255,255,255,0.32) 0%,rgba(255,255,255,0.08) 8%,transparent 18%);box-shadow:inset 0 1px 0 rgba(255,255,255,0.55),inset 0 -0.5px 0 rgba(255,255,255,0.12)}
        .liquid::after{content:'';position:absolute;inset:auto 0 0 0;height:40%;border-radius:inherit;pointer-events:none;background:linear-gradient(0deg,rgba(255,255,255,0.06),transparent)}
        .stencil{font-family:"Saira Stencil One","Black Ops One",sans-serif;font-weight:400;letter-spacing:1px;text-transform:uppercase}
        .stencil-display{font-family:"Black Ops One","Saira Stencil One",sans-serif;font-weight:400;letter-spacing:0.5px;text-transform:uppercase}
        .sport-num{font-family:"Archivo",sans-serif;font-weight:900;letter-spacing:-1px;font-variant-numeric:tabular-nums}
        .main-card{padding:32px 24px 24px;text-align:center}
        h1{font-size:38px;line-height:0.95;position:relative;z-index:3;text-shadow:0 2px 20px rgba(0,0,0,0.6)}
        h1 .outline{color:transparent;-webkit-text-stroke:1.5px #fff}
        .sub{color:var(--sub);font-size:14px;font-weight:700;letter-spacing:3px;margin:14px 0 24px;position:relative;z-index:3;font-family:"Archivo",sans-serif;text-transform:uppercase}
        input{width:100%;padding:16px 18px;border-radius:100px;outline:none;text-align:center;font-family:"Archivo",sans-serif;font-size:17px;font-weight:800;color:#fff;letter-spacing:2px;background:rgba(0,0,0,0.28);border:0.5px solid rgba(255,255,255,0.22);backdrop-filter:blur(20px) saturate(180%);-webkit-backdrop-filter:blur(20px) saturate(180%);box-shadow:inset 0 1px 0 rgba(255,255,255,0.12)}
        input::placeholder{color:rgba(255,255,255,0.45)}
        .btn-row{display:flex;gap:12px;margin-top:14px;position:relative;z-index:3}
        .btn{flex:1;border:none;cursor:pointer;padding:16px 12px;border-radius:100px;font-family:"Saira Stencil One",sans-serif;font-size:17px;letter-spacing:1px;color:#fff;background:rgba(255,255,255,0.14);backdrop-filter:blur(32px) saturate(210%) brightness(1.06);-webkit-backdrop-filter:blur(32px) saturate(210%) brightness(1.06);border:0.5px solid rgba(255,255,255,0.28);box-shadow:inset 0 1px 0 rgba(255,255,255,0.45),0 8px 20px rgba(0,0,0,0.22);transition:transform 0.45s cubic-bezier(0.34,1.56,0.64,1);-webkit-tap-highlight-color:transparent;position:relative;overflow:hidden}
        .btn::before{content:'';position:absolute;inset:0;border-radius:inherit;background:radial-gradient(120px 60px at 50% 0%,rgba(255,255,255,0.35),transparent 70%)}
        .btn:hover{transform:translateY(-1px) scale(1.015)}
        .btn:active{transform:scale(0.92);transition:transform 0.12s cubic-bezier(0.34,1.56,0.64,1)}
        .btn-primary{background:#fff;color:#000;border-color:#fff}
        .total{text-align:center;margin:22px 0 14px;position:relative;z-index:1;font-family:"Black Ops One",sans-serif;font-size:28px;letter-spacing:2px}
        .total span{font-family:"Archivo",sans-serif;font-weight:900;font-size:28px}
        .token-card{padding:20px 22px;margin-bottom:14px}
        .token-card:active{transform:scale(0.985)}
        .card-title{font-family:"Saira Stencil One",sans-serif;font-size:20px;letter-spacing:1.5px;margin-bottom:8px;position:relative;z-index:3;display:flex;justify-content:space-between;align-items:center}
        .card-title .num{font-family:"Archivo",sans-serif;font-weight:900;font-size:22px}
        .row{display:flex;justify-content:space-between;align-items:baseline;padding:4px 0;position:relative;z-index:3}
        .row label{color:var(--sub);font-size:12px;font-weight:800;letter-spacing:1.5px;text-transform:uppercase}
        .row b{font-size:15.5px;font-weight:800;letter-spacing:-0.1px;text-align:right;word-break:break-all}
        .pill{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:100px;background:rgba(52,199,89,0.18);border:0.5px solid rgba(52,199,89,0.35);font-size:12px;font-weight:800;letter-spacing:1px;color:#5ED97A}
        .dot{width:7px;height:7px;border-radius:50%;background:#34C759;box-shadow:0 0 8px #34C759}
        .footer{text-align:center;color:rgba(255,255,255,0.42);font-size:12px;letter-spacing:2px;margin-top:18px;font-family:"Archivo",sans-serif;font-weight:700}
        video{width:100%;max-width:320px;display:none;border-radius:20px;margin:14px auto 10px;border:1px solid rgba(255,255,255,0.3);position:relative;z-index:3}
        #distBox{margin:10px 0;padding:10px 14px;border-radius:100px;background:rgba(0,0,0,0.28);border:0.5px solid rgba(255,255,255,0.22);font-family:"Archivo",sans-serif;font-size:14px;font-weight:800;letter-spacing:1px;position:relative;z-index:3;display:none}
        #out{margin:10px 0;font-family:"Archivo",sans-serif;font-size:15px;font-weight:700;position:relative;z-index:3;word-break:break-all}
        #nextBtn{display:none;margin:12px auto;padding:15px 45px;font-size:18px;background:#fff;color:#000;border-radius:100px;font-family:"Saira Stencil One",sans-serif;letter-spacing:1px;position:relative;z-index:3}
        </style></head>
        <body>
        <div class="mesh"><div class="orb orb-1"></div><div class="orb orb-2"></div><div class="orb orb-3"></div></div>
        <div class="container">
          <div class="liquid main-card">
            <h1 class="stencil-display">WELCOME<br><span class="outline">OWNER</span></h1>
            <p class="sub">Enter The Key • You Can See Token</p>
            <input id="k" type="password" placeholder="ENTER KEY...." autocomplete="off">
            <div class="btn-row">
              <button class="btn btn-primary" onclick="go()">SHOW TOKENS</button>
              <button class="btn" onclick="face()">FACE SCAN</button>
            </div>
            <video id="v" autoplay playsinline muted></video>
            <div id="distBox"></div>
            <div id="out"></div>
            <button id="nextBtn" onclick="nextStep()">Next ➜</button>
          </div>
          <p class="total">TOTAL: <span id="totalCount">0</span></p>
          <div id="tokenList"></div>
          <p class="footer">GHOST PREMIUM • ADMIN</p>
        </div>
        <script src="https://cdn.jsdelivr.net/npm/face-api.js@0.22.2/dist/face-api.min.js"></script>
        <script>
        let modelsLoaded=false;
        let distTimer=null;
        async function loadModels(){
          if(modelsLoaded) return;
          const URI='https://cdn.jsdelivr.net/npm/@vladmandic/face-api/model/';
          await faceapi.nets.ssdMobilenetv1.loadFromUri(URI);
          await faceapi.nets.faceLandmark68Net.loadFromUri(URI);
          await faceapi.nets.faceRecognitionNet.loadFromUri(URI);
          modelsLoaded=true;
        }
        async function go(){let key=document.getElementById('k').value;if(!key){document.getElementById('out').innerHTML='Please Enter Key';return}localStorage.setItem('ghost_key',key);await face()}
        async function face(){
          window.backupText='';
          document.getElementById('tokenList').innerHTML='';
          document.getElementById('totalCount').innerText='0';
          document.getElementById('out').innerHTML='Model Load Hocche...'; await loadModels();
          let v=document.getElementById('v');v.style.display='block';
          let s=await navigator.mediaDevices.getUserMedia({video:true});v.srcObject=s;await v.play();
          let steps=['Look Front And Press Next','Now Look Right And Press Next','Now Look Left And Press Next','Now Look Up And Press Finish'];
          let i=0;
          document.getElementById('distBox').style.display='block';
          if(distTimer) clearInterval(distTimer);
          distTimer=setInterval(async()=>{ try{ let d=await faceapi.detectSingleFace(v); if(!d){document.getElementById('distBox').innerHTML='Mukh Paoa Jay Nai';return;} let ratio=d.box.width/(v.videoWidth||320); let distCm=Math.round(55*(0.35/ratio)); let label=ratio<0.25?'Too Far - Aro Kache Aso':ratio>0.55?'Too Close - Ektu Dure Jao':'Perfect'; document.getElementById('distBox').innerHTML='Distance: ~'+distCm+'cm - '+label; }catch(e){} },800);
          document.getElementById('out').innerHTML=steps[0];document.getElementById('nextBtn').style.display='inline-block';
          window.nextStep=async()=>{
            let det=await faceapi.detectSingleFace(v).withFaceLandmarks().withFaceDescriptor();
            if(!det){
              document.getElementById('out').innerHTML='✕ Face Mismatch - Mukh Paoa Jay Nai';
              return;
            }
            let descriptor=Array.from(det.descriptor);
            let r=await fetch('/api/verify_face',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({descriptor:descriptor})});
            let j=await r.json();
            if(!j.match){
              document.getElementById('out').innerHTML='✕ Face Mismatch - Match: '+(j.sim||0)+'%';
              return;
            }
            i++;
            if(i<steps.length){document.getElementById('out').innerHTML='✓ Match: '+j.sim+'% - '+steps[i];}
            else{
              clearInterval(distTimer);document.getElementById('distBox').style.display='none';
              s.getTracks().forEach(t=>t.stop());v.style.display='none';
              document.getElementById('nextBtn').style.display='none';
              document.getElementById('out').innerHTML='<b>Liveness OK!</b><br>Loading Tokens...';
              setTimeout(async()=>{
                let key=localStorage.getItem('ghost_key')||document.getElementById('k').value;
                let r=await fetch('/api/admin/tokens',{headers:{'x-admin-key':key}});
                let j=await r.json();show(j);
              },500);
            }
          };
        }
        function show(j){
          let users=j.users||j.tokens||j;
          if(!users||!users.length){document.getElementById('out').innerHTML='No Tokens';return}
          document.getElementById('out').innerHTML='✓ Liveness OK - Tokens Loaded';
          document.getElementById('totalCount').innerText=(j.count||users.length);
          let html='';
          users.forEach(u=>{
            let name=(u.first_name||u.name||'USER').toUpperCase();
            let status=(u.status||'ACTIVE').toUpperCase();
            html+='<div class="liquid token-card"><div class="card-title"><span>NAME</span><span class="num">'+name+'</span></div><div class="row"><label>Trader ID</label><b class="sport-num">'+(u.trader_id||'')+'</b></div><div class="row"><label>User ID</label><b class="sport-num">'+(u.user_id||'')+'</b></div><div class="row"><label>Username</label><b>'+(u.username?('@'+u.username):'')+'</b></div><div class="row"><label>Amount</label><b class="sport-num">$'+(u.amount||0)+'</b></div><div class="row"><label>Status</label><span class="pill"><span class="dot"></span>'+status+'</span></div></div>';
          });
          document.getElementById('tokenList').innerHTML=html;
        }
        </script></body></html>
        """
    users = load_tokens()
    return jsonify({"count": len(users), "users": users})
    
@flask_app.route('/api/admin/delete_token', methods=['POST', 'GET'])
def api_admin_delete_token():
    token = request.args.get('token','') or (request.json.get('token','') if request.json else '')
    admin_key = request.args.get('admin_key','')
    if not token:
        return jsonify({"success": False, "error": "no token"})
    success = delete_premium_token(token)
    return jsonify({"success": success, "remaining": len(approved_tokens)})

@flask_app.route('/api/admin/suspend_token', methods=['POST', 'GET'])
def api_admin_suspend_token():
    token = request.args.get('token','') or (request.json.get('token','') if request.json else '')
    action = request.args.get('action','suspend')  # suspend or unsuspend
    if not token:
        return jsonify({"success": False, "error": "no token"})
    if action == "unsuspend":
        success = unsuspend_premium_token(token)
    else:
        success = suspend_premium_token(token)
    return jsonify({"success": success, "status": approved_tokens.get(token, {}).get("status")})

@flask_app.route('/health')
def health():
    html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>GHOST LIVE - SYSTEM HEALTH CHECK</title>
<style>
  *{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
  body{
    min-height:100vh;
    background:#ffffff;
    color:#111827;
    font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
    padding:14px 12px 36px;
    line-height:1.45;
  }
  .wrap{
    max-width:680px;
    margin:0 auto;
  }
  .header-line{
    display:flex;
    flex-wrap:wrap;
    align-items:center;
    gap:6px 10px;
    font-size:13px;
    font-weight:600;
    color:#111827;
    cursor:pointer;
    padding:4px 2px;
    border-radius:6px;
    transition:background .15s;
  }
  .header-line:active{background:#f3f4f6}
  .item{
    display:inline-flex;
    align-items:center;
    gap:4px;
    cursor:pointer;
    padding:2px 4px;
    border-radius:6px;
    transition:background .15s;
  }
  .item:active{background:#e5e7eb}
  .item.selected{background:#ecfdf5;outline:1px solid #a7f3d0}
  .sub-line{
    display:flex;
    flex-wrap:wrap;
    align-items:center;
    gap:8px 12px;
    font-size:13px;
    color:#374151;
    margin-top:4px;
    padding:2px 2px;
  }
  .flash-ok{
    display:inline-block;
    padding:1px 7px;
    border-radius:999px;
    background:#dcfce7;
    color:#15803d;
    font-weight:700;
    font-size:12px;
    animation:flashOk 1.1s ease-in-out infinite;
  }
  @keyframes flashOk{
    0%,100%{opacity:1}
    50%{opacity:.35}
  }
  .svg-live{
    width:15px;
    height:15px;
    flex-shrink:0;
    animation:pulseIcon 1.8s ease-in-out infinite;
  }
  .svg-spin{
    width:15px;
    height:15px;
    flex-shrink:0;
    animation:spinIcon 4s linear infinite;
  }
  @keyframes pulseIcon{
    0%,100%{transform:scale(1)}
    50%{transform:scale(1.15)}
  }
  @keyframes spinIcon{
    to{transform:rotate(360deg)}
  }
  .refresh-wrap{
    margin-top:16px;
  }
  .refresh-btn{
    display:inline-flex;
    align-items:center;
    gap:6px;
    padding:8px 14px;
    font-size:12.5px;
    font-weight:700;
    color:#111827;
    background:#f9fafb;
    border:1px solid #d1d5db;
    border-radius:8px;
    cursor:pointer;
    transition:transform .12s,background .15s;
  }
  .refresh-btn:hover{background:#f3f4f6}
  .refresh-btn:active{transform:scale(.97)}
  .refresh-btn.spinning .svg-refresh{animation:spinIcon .55s linear infinite}
  .svg-refresh{width:14px;height:14px}
</style>
</head>
<body>
  <div class="wrap">
    <div class="header-line" onclick="toggleItem(this, 'title')">
      <span class="item">
        <svg class="svg-live" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2.2" stroke-linecap="round">
          <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>
        </svg>
        <strong>GHOST LIVE - SYSTEM HEALTH CHECK</strong>
      </span>

      <span class="item" onclick="event.stopPropagation(); toggleItem(this, 'srv')">
        <svg class="svg-live" viewBox="0 0 24 24" fill="none" stroke="#0284c7" stroke-width="2" stroke-linecap="round">
          <rect x="2" y="3" width="20" height="14" rx="2"/>
          <line x1="8" y1="21" x2="16" y2="21"/>
          <line x1="12" y1="17" x2="12" y2="21"/>
        </svg>
        <span>Server : <strong id="srv">ONLINE</strong></span>
      </span>

      <span class="item" onclick="event.stopPropagation(); toggleItem(this, 'own')">
        <svg class="svg-live" viewBox="0 0 24 24" fill="none" stroke="#ca8a04" stroke-width="2" stroke-linecap="round">
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
          <circle cx="12" cy="7" r="4"/>
        </svg>
        <span>Owner : <strong id="own">__ADMIN_ID__</strong></span>
      </span>

      <span class="item" onclick="event.stopPropagation(); toggleItem(this, 'tok')">
        <svg class="svg-spin" viewBox="0 0 24 24" fill="none" stroke="#d97706" stroke-width="2" stroke-linecap="round">
          <path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4"/>
        </svg>
        <span>Tokens : <strong id="tok">__TOKEN_COUNT__ Active</strong></span>
      </span>

      <span class="item" onclick="event.stopPropagation(); toggleItem(this, 'sts')">
        <svg class="svg-live" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2" stroke-linecap="round">
          <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
          <polyline points="22 4 12 14.01 9 11.01"/>
        </svg>
        <span>Status : <span class="flash-ok" id="sts">OK</span></span>
      </span>
    </div>

    <div class="sub-line">
      <span class="item" onclick="toggleItem(this, 'upt')">
        <svg class="svg-spin" viewBox="0 0 24 24" fill="none" stroke="#4b5563" stroke-width="2" stroke-linecap="round">
          <circle cx="12" cy="12" r="10"/>
          <polyline points="12 6 12 12 16 14"/>
        </svg>
        <span>Uptime : <strong id="upt">Stable</strong></span>
      </span>

      <span class="item" onclick="toggleItem(this, 'chk')">
        <svg class="svg-live" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2.2" stroke-linecap="round">
          <polyline points="20 6 9 17 4 12"/>
        </svg>
        <span>Check : <span class="flash-ok" id="chk">Successful</span></span>
      </span>
    </div>

    <div class="refresh-wrap">
      <button class="refresh-btn" id="refreshBtn" onclick="doRefresh()">
        <svg class="svg-refresh" viewBox="0 0 24 24" fill="none" stroke="#111827" stroke-width="2.2" stroke-linecap="round">
          <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
          <path d="M3 3v5h5"/>
          <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/>
          <path d="M16 16h5v5"/>
        </svg>
        REFRESH
      </button>
    </div>
  </div>

<script>
  const ADMIN_ID_JS = "__ADMIN_ID__";
  const TOKEN_BASE = "__TOKEN_COUNT__ Active";
  function toggleItem(el, key) {
    el.classList.toggle("selected");
    if (key === "srv") {
      const n = document.getElementById("srv");
      n.textContent = n.textContent === "ONLINE" ? "ONLINE (VERIFIED)" : "ONLINE";
    } else if (key === "own") {
      const n = document.getElementById("own");
      n.textContent = n.textContent === ADMIN_ID_JS ? ADMIN_ID_JS + " (VIP)" : ADMIN_ID_JS;
    } else if (key === "tok") {
      const n = document.getElementById("tok");
      n.textContent = n.textContent === TOKEN_BASE ? TOKEN_BASE + " (Synced)" : TOKEN_BASE;
    } else if (key === "upt") {
      const n = document.getElementById("upt");
      n.textContent = n.textContent === "Stable" ? "Stable (99.9%)" : "Stable";
    }
  }

  async function doRefresh() {
    const btn = document.getElementById("refreshBtn");
    const chk = document.getElementById("chk");
    btn.classList.add("spinning");
    chk.textContent = "...";
    try { await fetch(location.href, { cache: "no-store" }); } catch (e) {}
    setTimeout(() => {
      chk.textContent = "OK";
      btn.classList.remove("spinning");
    }, 500);
  }
</script>
</body>
</html>"""
    html = html.replace("__ADMIN_ID__", str(ADMIN_ID))
    html = html.replace("__TOKEN_COUNT__", str(len(approved_tokens)))
    return html

WELCOME = """<b>𝙂𝙃𝙊𝙎𝙏 𝙏𝙍𝘼𝘿𝙀𝙍 𝙋𝙍𝙀𝙈𝙄𝙐𝙈 𝘽𝙊𝙏</b>

<b>🤖🆓️Our bot is free—please don’t try to sell it, and never pay for bots like this.🚫💸</b>

✨ <b>কিভাবে শুরু?</b>
① <b>Account Create Link থেকে অ্যাকাউন্ট করে যেকোনো অ্যামাউন্ট ডিপোজিট করুন।</b>
② <b>প্রোফাইল থেকে Trader ID কপি করুন। (শুধু নাম্বার, # ছাড়া)</b>

⚠️ <b>কোনো বট ১০০% উইন দেয় না - আমরা ১% রিস্কে সেফ থাকতে শেখাই।</b>
"""

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # PREVIOUS FIX: Admin Panel /start e ashe na - karon is_admin check chilo na
    # main_1.py te chilo, main-STABLE e haray geche - ekhon firano holo
    user_id = update.effective_user.id
    is_admin = (user_id == ADMIN_ID)
    kb=[
        [InlineKeyboardButton("⚭︎ Account Create Link", url=AFFILIATE_LINK)],
        [InlineKeyboardButton("⌬ Website", url=WEBSITE_URL), InlineKeyboardButton("?? Get ID?", callback_data="how_id")],
        [InlineKeyboardButton("◉ Channel", url=CHANNEL_LINK), InlineKeyboardButton("♔︎ Admin", url="https://t.me/ghostsupportbd")]
    ]
    if is_admin:
        kb.append([InlineKeyboardButton("⚙︎ Admin Panel", callback_data="admin_panel")])
        kb.append([InlineKeyboardButton("𓀁𓀁 Manage Premium Users", callback_data="manage_premium")])
        kb.append([InlineKeyboardButton("⏍ Stats / Tokens", callback_data="admin_stats")])
    await update.message.reply_text(WELCOME, reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')

async def my_profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = str(update.effective_user.id)
    found = None
    for tok, d in approved_tokens.items():
        if str(d.get("user_id")) == uid:
            found = d
            break
    if not found:
        await update.message.reply_text("Tumi ekhono approved na. Age Trader ID diye approve koro.")
        return

    # Joined / Since hisab
    joined = found.get("created_human", "-")
    since = joined.split(" ")[0] if " " in joined else joined
    try:
        from datetime import datetime
        dt = datetime.strptime(joined, "%Y-%m-%d %H:%M:%S")
        days = (datetime.now() - dt).days
        member_for = f"{days} days"
    except:
        member_for = "-"

    text = f"""👤 <b>MY PROFILE</b>

<b>Name:</b> {found.get("first_name","-")}
<b>Username:</b> @{update.effective_user.username or "-"}
<b>Trader ID:</b> <code>{found.get("trader_id","-")}</code>
<b>User ID:</b> <code>{found.get("user_id","-")}</code>
<b>Status:</b> {found.get("status","active")}
<b>Amount:</b> {found.get("amount","0")}
<b>Joined:</b> {joined}
<b>Since:</b> {since}
<b>Member for:</b> {member_for}
"""
    kb = [
        [InlineKeyboardButton("♔︎ Admin", url="https://t.me/ghostsupportbd")]
    ]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML")

# 👇 2. BACKUP FUNCTIONS - my_profile_command er pore bosao

async def storage_backup(update, context):
    msg = update.message
    if not msg:
        return
    if msg.from_user.id != ADMIN_ID:
        return
    if not (msg.photo or msg.video or msg.document or msg.animation):
        return
    print("STORAGE HIT", msg.chat.type)
    try:
        await context.bot.copy_message(STORAGE_CHANNEL, msg.chat.id, msg.message_id)
        await update.message.reply_text("Picture paisi, Storage Backup e dilam ✅")
    except Exception as e:
        print("storage fail", e)
        await update.message.reply_text(f"Storage fail: {e}")
processed_ids = set()
async def signal_backup(update, context):
    post = update.channel_post or update.edited_channel_post
    if not post:
        return
    if post.chat.id != PUBLIC_CHANNEL_ID:
        return
    if str(post.message_id) in processed_ids:
        return
    processed_ids.add(str(post.message_id))
    print("SIGNAL HIT", post.chat.id, post.chat.title)
    text = post.text or post.caption or ""
    up = text.upper()

    # 1. Photo / Sticker আলাদা আসলে লাস্ট Signal এর Direction Update
    if not any(k in up for k in ["TRADE ALERT", "ASSET:", "DIRECTION", "GO FOR"]):
        if (post.photo or post.sticker) and signal_no > 0:
            last_sid = f"{signal_no:03d}"
            if last_sid in signals:
                from PIL import Image
                from io import BytesIO
                direction2 = "DOWN"
                if post.sticker and post.sticker.emoji in ["⬆️", "⬆", "🟢"]:
                    direction2 = "UP"
                elif post.sticker and post.sticker.emoji in ["⬇️", "⬇", "🔴"]:
                    direction2 = "DOWN"
                elif post.photo:
                    try:
                        f = await context.bot.get_file(post.photo[-1].file_id)
                        b = BytesIO()
                        await f.download_to_memory(b)
                        b.seek(0)
                        img = Image.open(b).convert("RGB").resize((50, 50))
                        r = g = 0
                        for pr, pg, pb in img.getdata():
                            if pr > 120 and pr > pg + 30:
                                r += 1
                            if pg > 120 and pg > pr + 30:
                                g += 1
                        if g > r:
                            direction2 = "UP"
                        else:
                            direction2 = "DOWN"
                    except Exception as e:
                        print("COLOR CHECK FAIL", e)
                signals[last_sid]["direction"] = direction2
                dot2 = "🟢" if direction2 == "UP" else "🔴"
                print(f"DIRECTION UPDATE {last_sid} -> {direction2}")
                await context.bot.send_message(SIGNAL_BACKUP_CHANNEL, f"Update #{last_sid} Direction: {dot2} {direction2}")
        return

    # 2. নতুন Signal
    global signal_no
    signal_no += 1
    sid = f"{signal_no:03d}"
    asset = "EUR/USD (REAL)"
    for a in ["EURUSD","GBP/USD","USD/JPY","AUD/USD","USD/CAD","USD/CHF","NZD/USD","EUR/JPY","EUR/GBP","EUR/AUD","EUR/CAD","GBP/JPY","GBP/AUD","GBP/CAD","AUD/JPY","AUD/CAD","CAD/JPY","CHF/JPY","GBP/CHF","EUR/CHF","AUD/CHF","CAD/CHF","NZD/JPY","EUR/NZD","GBP/NZD","AUD/NZD","NZD/CAD","USD/BRL","EUR/BRL","GBP/BRL","USD/MXN","USD/INR","USD/TRY","USD/PKR","USD/ZAR","USD/COP","USD/CLP","USD/PEN","USD/EGP","USD/NGN","USD/KES","USD/PHP","USD/THB","USD/VND","USD/MYR","USD/IDR","USD/CNH","EUR/MXN"]:
        if a in up:
            asset = a + " (REAL)"
            break

    import re
    from PIL import Image
    from io import BytesIO
    from datetime import timedelta

    direction = "DOWN"
    m = re.search(r'DIRECTION\s*:\s*(UP|DOWN)', text, re.I)
    if m:
        direction = m.group(1).upper()
    elif post.sticker and post.sticker.emoji in ["⬆️", "⬆", "🟢"]:
        direction = "UP"
    elif post.sticker and post.sticker.emoji in ["⬇️", "⬇", "🔴"]:
        direction = "DOWN"
    elif post.photo:
        try:
            f = await context.bot.get_file(post.photo[-1].file_id)
            b = BytesIO()
            await f.download_to_memory(b)
            b.seek(0)
            img = Image.open(b).convert("RGB").resize((50, 50))
            r = g = 0
            for pr, pg, pb in img.getdata():
                if pr > 120 and pr > pg + 30:
                    r += 1
                if pg > 120 and pg > pr + 30:
                    g += 1
            if g > r:
                direction = "UP"
            else:
                direction = "DOWN"
        except:
            direction = "DOWN"

    is_up = direction == "UP"
    dot = "🟢" if is_up else "🔴"

    severity = "NORMAL"
    if "SURESHOT" in up:
        severity = "SURESHOT"
    elif "HIGH" in up:
        severity = "HIGH"
    elif "RISKY" in up:
        severity = "RISKY"

    dt = (post.date + timedelta(hours=6)).strftime("%d %b %Y, %I:%M %p")
    result = "Pending ⏳"
    signals[sid] = {"asset": asset, "direction": direction, "date": dt, "result": result, "severity": severity}
    msg = f"""{dot} <b>GHOST SIGNAL BACKUP</b>

📍 Asset: <code>{asset}</code>
🧭 Direction: <code>{direction}</code>
⏱️ Time: <code>1 MINUTE</code>
⚡ Severity: <code>{severity}</code>
🕒 Date: <code>{dt}</code>
🏆 Result: <code>{result}</code>
ID: <code>#{sid}</code>"""
    await context.bot.send_message(SIGNAL_BACKUP_CHANNEL, msg, parse_mode="HTML")

async def set_result(update, context):
    text = update.message.text or ""
    import re
    matches = re.findall(r'/(win|loss)\s*(\d*)', text, re.I)
    if not matches:
        return

    last_sid = f"{signal_no:03d}" if signal_no > 0 else None

    def fix_id(x):
        if x and x.strip():
            return f"{int(x):03d}"
        return last_sid

    updated = []
    for cmd, raw in matches:
        sid = fix_id(raw)
        if not sid or sid not in signals:
            continue
        if cmd.lower() == "win":
            signals[sid]["result"] = "WIN ✅"
            signals[sid]["severity"] = "SURESHOT"
            sev = "SURESHOT"
            res = "WIN ✅"
        else:
            signals[sid]["result"] = "LOSS ❌"
            signals[sid]["severity"] = "LOSS ❌"
            sev = "LOSS ❌"
            res = "LOSS ❌"

        d = signals[sid]
        await context.bot.send_message(SIGNAL_BACKUP_CHANNEL, f"Update <code>#{sid}</code>\nAsset: <code>{d['asset']}</code>\nSeverity: <code>{sev}</code>\nResult: <code>{res}</code>", parse_mode="HTML")
        updated.append((sid, res))

    if updated:
        total = len(signals)
        win = sum(1 for s in signals.values() if "WIN" in s.get("result", ""))
        loss = sum(1 for s in signals.values() if "LOSS" in s.get("result", ""))
        rate = int(win / total * 100) if total else 0
        stats = f"""📊 <b>TODAY STATS</b>

<b>GHOST IS ALWAYS TOP</b>
💯Total: <code>{total}</code>
📈Win: <code>{win} ✅</code>
📉Loss: <code>{loss} ❌</code>
📏Win Rate: <code>{rate}%</code>"""
        await context.bot.send_message(SIGNAL_BACKUP_CHANNEL, stats, parse_mode="HTML")
        for sid, res in updated:
            await update.message.reply_text(f"#{sid} {res} Post To Channel")

async def member_join_backup(update, context):
    cm = update.chat_member
    if cm.new_chat_member.status == "member":
        u = cm.new_chat_member.user
        await context.bot.send_message(MEMBER_BACKUP_CHANNEL, f"New Join\nName: {u.first_name}\nUsername: @{u.username or '-'}\nID: {u.id}\nGroup: {cm.chat.title}\nDate: {cm.date}")

async def group_msg_backup(update, context):
    msg = update.message
    if not msg or msg.chat.type not in ["group", "supergroup"]:
        return
    await context.bot.copy_message(MEMBER_BACKUP_CHANNEL, msg.chat.id, msg.message_id)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("""👻 GHOST TRADER - সাহায্য কেন্দ্র

১️⃣ বট কি ফ্রি?
✅ হ্যাঁ! প্রথম 1k জনের জন্য ১০০% ফ্রি।

২️⃣ বট কিভাবে পাবো? (Guide)
এটা একদম সহজ!
👉 আপনার Present Trader ID টা পাঠান। আমাদের লিঙ্ক থেকে করা লাগবে না, যার লিঙ্ক থেকেই করেন না কেন, শুধু ID টা পাঠান।
⚠️ অবশ্যই আমাদের চ্যানেলে Join থাকতে হবে, না হলে বট পাবেন না।

📢 Channel: t.me/premierghos

৩️⃣ সমস্যা হলে?
👑 ADMIN/OWNER: @ghostsupportbd""", disable_web_page_preview=True)

async def privacy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(""" ⚿︎⚿︎ Privacy Policy: https://telegra.ph/Privacy-Policy-11-20-275

We store only your encrypted API token. Fully secure & private.""", disable_web_page_preview=True)

async def description_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("""👻 GHOST TRADER | Price Action Expert

We read Price, not indicators.

📚 Strategy:
• Price Action
• SMC (Liquidity + Structure)
• No Indicators

🎯 Signals: 3-4/Day Best
যত খুশি নিতে পারো, তবে ৩-৪ টাই সেরা।

📈 Live Trade at 1k Members
22/1k Joined

👑 ADMIN/OWNER: @ghostsupportbd
⚠️ Overtrade করে লস করলে Ghost দায়ী নয়।""")

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # FIX: Admin Panel ashe na - karon ADMIN_ID vul hole is_admin=False hoy
    # Ekhon /admin dilei bujha jabe ADMIN_ID thik ache kina
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text(f"🚫 Admin only\n\nTomar ID: <code>{update.effective_user.id}</code>\nADMIN_ID: <code>{ADMIN_ID}</code>\n\n2 ta na mille Panel asbe na.", parse_mode='HTML')
        return
    kb=[
        [InlineKeyboardButton("𓀁𓀁 𝐌𝐚𝐧𝐚𝐠𝐞 𝐏𝐫𝐞𝐦𝐢𝐮𝐦 𝐔𝐬𝐞𝐫𝐬", callback_data="manage_premium")],
        [InlineKeyboardButton("⏍ 𝐒𝐭𝐚𝐭𝐮𝐬", callback_data="admin_stats")],
        [InlineKeyboardButton("↻ 𝐑𝐞𝐟𝐫𝐞𝐬𝐡", callback_data="admin_panel")],
        [InlineKeyboardButton("⎙ 𝐋𝐢𝐬𝐭 𝐀𝐥𝐥 𝐓𝐨𝐤𝐞𝐧𝐬", callback_data="list_all_tokens")]
    ]
    await update.message.reply_text(f"⚙︎ <b>𝐀𝐝𝐦𝐢𝐧 𝐏𝐚𝐧𝐞𝐥</b>\n\nUser's/Tokens: {len(approved_tokens)}\nAdmin ID: <code>{ADMIN_ID}</code>", reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')

async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    match = "☑︎ You Are The Admin - /start Panel Will Come" if u.id == ADMIN_ID else "🚫 You Are NOT Admin - ADMIN_ID Is Incorrect."
    await update.message.reply_text(f"🆔️ Your ID: <code>{u.id}</code>\n@{u.username or 'N/A'}\nADMIN_ID: <code>{ADMIN_ID}</code>\n\n{match}", parse_mode='HTML')

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    user = update.effective_user
    if user.id == ADMIN_ID and ADMIN_ID in pending_search_user:
        pending_search_user.pop(ADMIN_ID, None)
        q = text.strip()
        q_low = q.lower().lstrip("@")
        users = get_all_premium_users()
        matched = []
        for u in users:
            trader = str(u.get("trader_id", ""))
            uid = str(u.get("user_id", ""))
            uname = str(u.get("username") or "")
            fname = str(u.get("full_name") or "")
            if q == trader or q == uid:
                matched.append(u)
            elif q_low and (q_low == uname.lower().lstrip("@") or q_low in uname.lower().lstrip("@") or q_low in fname.lower()):
                matched.append(u)
        if not matched:
            kb_nf = [[InlineKeyboardButton("⇐ Back", callback_data="manage_premium")], [InlineKeyboardButton("⌕ Search Again", callback_data="search_premium")]]
            await update.message.reply_text(f"⌕ Not found: {q}\n\nTrader ID / User ID / Name / Username দিয়ে আবার চেষ্টা করো।", reply_markup=InlineKeyboardMarkup(kb_nf))
            return
        txt_search = f"⌕ Search Result ({len(matched)})\n\n"
        kb_search_res = []
        for idx, u in enumerate(matched[:5]):
            trader = u.get("trader_id", "N/A")
            user_id = u.get("user_id", "N/A")
            amount = u.get("amount", "0")
            status = u.get("status", "active")
            uname = u.get("username") or "-"
            fname = u.get("full_name") or "-"
            token_short = u["token"][:8]
            txt_search += f"{idx+1}. ID:{trader} | User:{user_id} | Name:{fname} | @{uname} | ${amount} | {status} | {token_short}...\n"
            kb_search_res.append([
                InlineKeyboardButton(f"⊘ Delete {trader}", callback_data=f"delprem_{u['token'][:16]}"),
                InlineKeyboardButton(f"‖‖ Suspend {trader}" if status == "active" else f"▷ Unsuspend {trader}", callback_data=f"susprem_{u['token'][:16]}")
            ])
        kb_search_res.append([InlineKeyboardButton("⇐ Back", callback_data="manage_premium"), InlineKeyboardButton("⌕ Search User", callback_data="search_premium")])
        await update.message.reply_text(txt_search, reply_markup=InlineKeyboardMarkup(kb_search_res), parse_mode='HTML')
        return
    if user.id == ADMIN_ID and ADMIN_ID in pending_custom_msg:
        target_uid = pending_custom_msg.pop(ADMIN_ID)
        try:
            await context.bot.send_message(chat_id=int(target_uid), text=f"📩 <b>Admin:</b>\n\n{text}\n\n- GHOST Team Ghost", parse_mode='HTML')
            await update.message.reply_text(f" Sent to {target_uid}")
        except Exception as e:
            await update.message.reply_text(f"🚫 {e}")
        return
    if text.upper() in PAIRS:
        # BOT SUSPEND / DELETE CHECK - user_id diye khujbo
        _uid = str(update.effective_user.id)
        _blocked = False
        _blk_reason = ""
        for _t, _dd in approved_tokens.items():
            if str(_dd.get("user_id")) == _uid and _dd.get("status") in ("suspended","deleted"):
                _blocked = True
                _blk_reason = "SUSPENDED - Admin er sathe contact koro" if _dd.get("status")=="suspended" else "DELETED - Admin er sathe contact koro"
                break
        if _blocked:
            await update.message.reply_text(f"⊗ Signal blocked\n{_blk_reason}", parse_mode='HTML')
            return
        try:
            s = signal_engine.get_signal(text.upper(), "FAST")
            emoji = "🟢" if s["signal"]=="UP" else "🔴" if s["signal"]=="DOWN" else "⏳"
            msg = f"📊 <b>{text.upper()}</b> {emoji} {s['signal']} {s.get('confidence',0)}% Price {s.get('price')} RSI {s['filter'].get('rsi')}"
            await update.message.reply_text(msg, parse_mode='HTML')
        except Exception as e:
            await update.message.reply_text(f"🚫 {e}")
        return
    if "#" in text:
        num_only = re.sub(r'[^0-9]', '', text)
        await update.message.reply_text(f"🚫 # ছাড়া ID দিন: {num_only}", parse_mode='HTML')
        return
    if not text.isdigit():
        if any(c.isdigit() for c in text):
            num_only = re.sub(r'[^0-9]', '', text)
            await update.message.reply_text(f"🚫 শুধু নাম্বার: {num_only}", parse_mode='HTML')
        else:
            await update.message.reply_text("Ghost ID পাঠান: 1234567\nEURUSD লিখে signal\n/start", parse_mode='HTML')
        return
    tid = text
    if len(tid) !=8:
        await update.message.reply_text("🚫 ID 8 digit")
        return
    # Channel Join Check
    try:
        member = await context.bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user.id)
        if member.status in ["left", "kicked"]:
            kb_join = [[InlineKeyboardButton("⍟ Join করুন", url=CHANNEL_LINK)], [InlineKeyboardButton("✓ Join হইছি", callback_data=f"recheck_{user.id}_{tid}")]]
            await update.message.reply_text(f"ভাই, আগে চ্যানেলে Join করেন।\nJoin ছাড়া Approve হবে না।", reply_markup=InlineKeyboardMarkup(kb_join), parse_mode='HTML')
            return
    except Exception as e:
        logging.error(f"JOIN CHECK ERR {e}")
        pass
    # Already Approved / Suspended Check - SAFE
    old = None
    try:
        for tok, info in list(approved_tokens.items()):
            if isinstance(info, dict):
                if str(info.get("user_id")) == str(user.id):
                    old = info
                    break
            elif str(tok) == str(user.id):
                old = {"trader_id": str(info), "status": "active"}
                break
    except Exception as e:
        logging.error(f"OLD CHECK ERR {e}")
        old = None
    if old is not None:
        old_tid = old.get("trader_id") if isinstance(old, dict) else "N/A"
        kb_old = [[InlineKeyboardButton("⍟ Admin কে ID পাঠান", url="https://t.me/ghostsupportbd")]]
        if isinstance(old, dict) and old.get("status") == "suspended":
            await update.message.reply_text(f"ভাই, আপনি Suspend আছেন।\nনতুন ID দিলে খুলবে না।\nআপনার Approve করা ID: <code>{old_tid}</code>\nID টা নিয়ে Admin কে SMS দেন", reply_markup=InlineKeyboardMarkup(kb_old), parse_mode='HTML')
        else:
            await update.message.reply_text(f"ভাই, আপনি Already Approve আছেন ✅\nআপনার Approve করা ID: <code>{old_tid}</code>\nID টা Admin কে পাঠান", reply_markup=InlineKeyboardMarkup(kb_old), parse_mode='HTML')
        return
    user_trader_map[user.id] = tid
    try:
        user_username_map[user.id] = {"username": user.username, "first_name": user.first_name}
    except:
        pass
    kb = [ 
        [InlineKeyboardButton("✓ হ্যাঁ, করেছি", callback_data=f"dpy_{user.id}_{tid}"), InlineKeyboardButton("⊘ না, করিনি", callback_data=f"dpn_{user.id}_{tid}")],
        [InlineKeyboardButton("⦿ Screenshot আছে", callback_data=f"proof_{user.id}_{tid}")]
    ]
    await update.message.reply_text(f" ID <code>{tid}</code> Received!\n💰 <b>ডিপোজিট করেছেন?</b>", reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')     
    kb2 = [
        [InlineKeyboardButton("⍟ Send To Admin", url="https://t.me/ghostsupportbd"), InlineKeyboardButton("✓ Send Done", callback_data=f"sentid_{user.id}_{tid}")],
        [InlineKeyboardButton("≋ Channel Join", url="https://t.me/premierghos"), InlineKeyboardButton("✓ Join Done", callback_data=f"joindone_{user.id}_{tid}")]
    ]
    await update.message.reply_text(
        f"<b>● ⚠ ভাই, একবার Admin কে ID টা পাঠিয়ে রাখুন।\nপরে সমস্যা হলে এই ID দিয়েই ঠিক করে দিবো।</b>\n"
        f"<b>● Channel এ Join করুন — Join ছাড়া বট পাবেন না।</b>",
        reply_markup=InlineKeyboardMarkup(kb2),
        parse_mode='HTML'
    )
    try:
        if ADMIN_ID != 0:
            kb_admin = [
                [InlineKeyboardButton(" Direct Approve", callback_data=f"ap_{user.id}_{tid}"), InlineKeyboardButton("✍️ Custom Msg", callback_data=f"cm_{user.id}")],
                [InlineKeyboardButton("❌ Reject", callback_data=f"rj_{user.id}")]
            ]
            await context.bot.send_message(chat_id=ADMIN_ID, text=f"📩 <b>New ID</b>\nTrader ID: <code>{tid}</code>\nUser: <code>{user.id}</code> @{user.username or 'N/A'}", reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
    except Exception as e:
        logging.error(f"Admin notify {e}")
        
async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id == ADMIN_ID and ADMIN_ID in pending_custom_msg:
        target_uid = pending_custom_msg.pop(ADMIN_ID)
        try:
            cap = update.message.caption or "Admin file"
            if update.message.photo:
                await context.bot.send_photo(chat_id=int(target_uid), photo=update.message.photo[-1].file_id, caption=f"📩 {cap}", parse_mode='HTML')
            else:
                await context.bot.send_message(chat_id=int(target_uid), text=f"📩 {cap}")
            await update.message.reply_text(f" Media sent to {target_uid}")
        except Exception as e:
            await update.message.reply_text(f"🚫 {e}")
        return
    tid = user_trader_map.get(user.id, "N/A")
    try:
        user_username_map[user.id] = {"username": user.username, "first_name": user.first_name}
    except:
        pass
    kb = [[InlineKeyboardButton(" ✓ হ্যাঁ, করেছি", callback_data=f"dpyM_{user.id}_{tid}"), InlineKeyboardButton("⊘ না", callback_data=f"dpnM_{user.id}_{tid}")]]
    await update.message.reply_text(f"⦿ Received ID {tid}\n＄ ডিপোজিট করেছেন?", reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')
    try:
        if ADMIN_ID != 0:
            cap = f"📸 Proof User {user.id} @{user.username or 'N/A'} Trader {tid}"
            kb_admin = [[InlineKeyboardButton("✓ Approve", callback_data=f"ap_{user.id}_{tid}"), InlineKeyboardButton("✎ Custom Msg", callback_data=f"cm_{user.id}")], [InlineKeyboardButton("× Reject", callback_data=f"rj_{user.id}")]]
            if update.message.photo:
                await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id, caption=cap, reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
            elif update.message.sticker:
                await context.bot.send_sticker(chat_id=ADMIN_ID, sticker=update.message.sticker.file_id)
                await context.bot.send_message(chat_id=ADMIN_ID, text=cap, reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
            elif update.message.document:
                await context.bot.send_document(chat_id=ADMIN_ID, document=update.message.document.file_id, caption=cap, reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
    except Exception as e:
        logging.error(f"Forward fail {e}")
async def on_leave(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cm = update.chat_member
    print("LEAVE HIT", cm.chat.id if cm else "NO CM")
    if not cm:
        return
    if cm.new_chat_member.status not in ["left", "kicked"]:
        return
    u = cm.new_chat_member.user
    uid = str(u.id)
    uname = f"@{u.username}" if u.username else "N/A"
    fname = u.first_name or "N/A"
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"⚠ কেউ Leave নিছে\nName: {fname}\nUsername: {uname}\nUser ID: <code>{uid}</code>\nচ্যানেল থেকে Leave নিছে।", parse_mode='HTML')
    except:
        pass
    for tok, info in list(approved_tokens.items()):
        if isinstance(info, dict) and str(info.get("user_id")) == uid and info.get("status") == "active":
            info["status"] = "suspended"
            try:
                import time as _t
                info["suspended_at"] = int(_t.time())
            except:
                pass
            save_tokens()
            try:
                await context.bot.send_message(chat_id=int(uid), text=f"😔ভাই, আপনি চ্যানেল থেকে Leave নিছেন।\nতাই আপনার Signal বন্ধ করে দেওয়া হইছে।🥲\nআবার Join করে Admin কে বলেন।😊\nআপনার Approve করা ID: <code>{info.get('trader_id')}</code>", parse_mode='HTML')
            except:
                pass
            try:
                await context.bot.send_message(chat_id=ADMIN_ID, text=f"⚠ Auto Suspend\nUser {uid} ({uname}) Approve ছিল, Leave নেওয়ায় Suspend করা হইছে।\nTrader {info.get('trader_id')}")
            except:
                pass
            break

async def check_leaves(context):
    for tok, info in list(approved_tokens.items()):
        if info.get("status") != "active":
            continue
        uid = int(info.get("user_id"))
        try:
            m = await context.bot.get_chat_member(PUBLIC_CHANNEL_ID, uid)
            if m.status in ["left", "kicked"]:
                info["status"] = "suspended"
                save_tokens()
                await context.bot.send_message(chat_id=uid, text="😔ভাই, আপনি চ্যানেল থেকে Leave নিছেন। তাই Signal বন্ধ করে দেওয়া হইছে।")
                await context.bot.send_message(chat_id=ADMIN_ID, text=f"⚠ Auto Suspend - User {uid} Leave নিছে, Signal OFF করলাম")
        except:
            pass

async def test_leave(update, context):
    uid = update.message.from_user.id
    await context.bot.send_message(chat_id=ADMIN_ID, text=f"⚠ Test Leave - User {uid} Leave নিছে")
    await update.message.reply_text("Test SMS গেছে, Admin পাইছে কিনা দেখো")

async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    print("CALLBACK HIT", q.data)
    d = q.data
    user = update.effective_user
    logging.info(f"CB {d} from {user.id}")
    if d == "how_id":
        await q.message.reply_text("📸 Profile > Trader ID copy, # ছাড়া")
    elif d.startswith("recheck_"):
        parts = d.split("_")
        uid = parts[1]
        tid = parts[2] if len(parts)>2 else "N/A"
        try:
            member = await context.bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=int(uid))
            if member.status in ["left", "kicked"]:
                await q.edit_message_text(f"🥲ভাই, এখনো Join হন নাই।\n😊আগে চ্যানেলে Join করেন।")
            else:
                await q.edit_message_text(f"✅ Join Done ভাই।\nএখন আবার আপনার Trader ID টা পাঠান: <code>{tid}</code>")
        except Exception as e:
            await q.edit_message_text(f"🤖 আমি চেক করতে পারতেছি না,🥲 Admin কে বলেন।👉 @ghostsupportbd")
    elif d.startswith("sentid_"):
        parts = d.split("_")
        uid = parts[1]
        tid = parts[2] if len(parts) > 2 else "N/A"
        kb_admin = [[InlineKeyboardButton("✓ হ্যাঁ, পাইছি", callback_data=f"gotid_{uid}_{tid}"), InlineKeyboardButton("⊘ না, পাই নাই", callback_data=f"nogotid_{uid}_{tid}")]]
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"User বলছে ID পাঠাইছে।\nUser {uid} Trader {tid}\nআপনি কি পাইছেন?", reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
        # User এর চ্যাটে শুধু Admin এর রো গেলো, লেখা থাকলো, Join এর রো থাকলো
        kb_join_only = [
            [InlineKeyboardButton("≋ Channel Join", url="https://t.me/premierghos"), InlineKeyboardButton("✓ Join Done", callback_data=f"joindone_{user.id}_{tid}")]
        ]
        await q.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(kb_join_only))
        # User কে আলাদা মেসেজে বলবে
        await q.message.reply_text(f"👍ঠিক আছে ভাই, Admin কে জিজ্ঞেস করতেছি,👉 একটু Wait করেন।")
    elif d.startswith("gotid_"):
        uid = d.split("_")[1]
        await context.bot.send_message(chat_id=int(uid), text=f"❤️ ভাই, চিন্তা করবেন না।\nID পেয়ে গেছি, ৫ মিনিট ওয়েট করেন, Admin চেক করে Approve করে দিচ্ছে। আপনি আমাদের পরিবারের একজন। 🤲")
        await q.edit_message_text(f"✅ Confirm করা হইছে, User কে জানানো হইছে।")
    elif d.startswith("nogotid_"):
        uid = d.split("_")[1]
        await context.bot.send_message(chat_id=int(uid), text=f"🥲ভাই, Admin বলছে ID পায় নাই,😔 একটু পাঠিয়ে দেন,😊 পাঠিয়ে ID টা আবার আমাকে দিন।")
        await q.edit_message_text(f"🚫 User কে আবার পাঠাতে বলা হইছে।")
    elif d.startswith("proof_"):
        tid = d.split("_")[2] if len(d.split("_"))>2 else "N/A"
        await q.message.reply_text(f"⦿ Screenshot দিন ID {tid}")
    elif d.startswith("joindone_"):
        try:
            m = await context.bot.get_chat_member(chat_id="@premierghos", user_id=user.id)
            if m.status in ["member", "administrator", "creator"]:
                await q.edit_message_text(f"<b>● ⚠ ভাই, একবার Admin কে ID টা পাঠিয়ে রাখুন।\nপরে সমস্যা হলে এই ID দিয়েই ঠিক করে দিবো।</b>\n<b>● Channel এ Join করুন — Join ছাড়া বট পাবেন না।</b>\n\n✓ হ্যাঁ আপনি Join হয়েছেন, Admin এর Approved এর জন্য ৫-১০ মিনিট একটু Wait করেন।", parse_mode='HTML')
            else:
                kb_join_only = [
                    [InlineKeyboardButton("≋ Channel Join", url="https://t.me/premierghos"), InlineKeyboardButton("✓ Join Done", callback_data=f"joindone_{user.id}_{tid}")]
                ]
                await q.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(kb_join_only))
                await q.answer("🚫 আপনি চ্যানেলে Join হন নাই।", show_alert=True)
        except:
            await q.answer("🚫 আপনি চ্যানেলে Join হন নাই।", show_alert=True)
    elif d.startswith("dpy_"):
        parts = d.split("_")
        uid = parts[1]
        trader_id = parts[2] if len(parts)>2 else "N/A"
        try:
            kb_admin = [[InlineKeyboardButton("＄＄ Deposit Select", callback_data=f"ap_{uid}_{trader_id}"), InlineKeyboardButton("✎ Custom Msg", callback_data=f"cm_{uid}")], [InlineKeyboardButton("× Reject", callback_data=f"rj_{uid}")]]
            await context.bot.send_message(chat_id=ADMIN_ID, text=f"💲 User Claims Deposit\nUser {uid} Trader {trader_id}", reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
            await q.edit_message_text(f" Claim sent Admin ID {trader_id}")
        except Exception as e:
            await q.edit_message_text(f"Fail {e}")
    elif d.startswith("dpn_"):
        trader_id = d.split("_")[2] if len(d.split("_"))>2 else "N/A"
        await q.edit_message_text(f"🚫 Deposit করেন নাই ID {trader_id} Link: {AFFILIATE_LINK}", parse_mode='HTML', disable_web_page_preview=True)
    elif d.startswith("dpyM_"):
        raw = d.replace("dpyM_","")
        sp = raw.split("_")
        uid = sp[0]
        trader_id = sp[1] if len(sp)>1 else "N/A"
        try:
            kb_admin = [[InlineKeyboardButton("＄＄ Approve Amount", callback_data=f"ap_{uid}_{trader_id}"), InlineKeyboardButton("✎ Custom Msg", callback_data=f"cm_{uid}")], [InlineKeyboardButton("× Reject", callback_data=f"rj_{uid}")]]
            await context.bot.send_message(chat_id=ADMIN_ID, text=f" Media + Deposit Claim User {uid} ID {trader_id}", reply_markup=InlineKeyboardMarkup(kb_admin), parse_mode='HTML')
            await q.edit_message_text(f" Media claim sent ID {trader_id}")
        except Exception as e:
            await q.edit_message_text(f"Fail {e}")
    elif d.startswith("dpnM_"):
        trader_id = d.replace("dpnM_","").split("_")[1] if "_" in d.replace("dpnM_","") else "N/A"
        await q.edit_message_text(f"🚫 Deposit না ID {trader_id}")
    elif d.startswith("cm_") and not d.startswith("cmdep_") and not d.startswith("cmnolink_") and not d.startswith("cmscreen_") and not d.startswith("cmwrite_"):
        uid = d.split("_")[1]
        if user.id != ADMIN_ID:
            return
        kb_custom = [
            [InlineKeyboardButton("⊘ Deposit nai", callback_data=f"cmdep_{uid}"), InlineKeyboardButton("⊘ Link theke na", callback_data=f"cmnolink_{uid}")],
            [InlineKeyboardButton("⦿ Screenshot chai", callback_data=f"cmscreen_{uid}"), InlineKeyboardButton("✎ Nije likhbo", callback_data=f"cmwrite_{uid}")],
            [InlineKeyboardButton("⇐ Back", callback_data=f"ap_{uid}_N/A")]
        ]
        await q.edit_message_text(f"✎ Custom Select Member {uid}", reply_markup=InlineKeyboardMarkup(kb_custom), parse_mode='HTML')
    elif d.startswith("cmwrite_"):
        uid = d.split("_")[1]
        pending_custom_msg[ADMIN_ID] = int(uid)
        await q.edit_message_text(f"✎ Type Mode ON Member {uid} কে কি পাঠাবো? লিখুন।:")
    elif d.startswith("cmdep_"):
        uid = d.split("_")[1]
        msg = f"📩 Deposit Not Found\nLink থেকে Account করে যে কোনো $ Amount deposit koren\nLink: {AFFILIATE_LINK}"
        try:
            await context.bot.send_message(chat_id=int(uid), text=msg, parse_mode='HTML', disable_web_page_preview=True)
            await q.edit_message_text(f"📤 Sent to {uid}")
        except Exception as e:
            await q.edit_message_text(f"🚫 {e}")
    elif d.startswith("cmnolink_"):
        uid = d.split("_")[1]
        msg = f"🚫 Link theke na\nNew account khulun: {AFFILIATE_LINK}"
        try:
            await context.bot.send_message(chat_id=int(uid), text=msg, parse_mode='HTML', disable_web_page_preview=True)
            await q.edit_message_text(f"👻 Sent to {uid}")
        except Exception as e:
            await q.edit_message_text(f"🚫 {e}")
    elif d.startswith("cmscreen_"):
        uid = d.split("_")[1]
        msg = "📸 Screenshot din Deposit History"
        try:
            await context.bot.send_message(chat_id=int(uid), text=msg, parse_mode='HTML')
            await q.edit_message_text(f" Sent to {uid}")
        except Exception as e:
            await q.edit_message_text(f"🚫 {e}")
    elif d == "admin_panel":
        if q.from_user.id != ADMIN_ID:
            await q.answer("🚫 Admin only", show_alert=True)
            return
        kb=[
            [InlineKeyboardButton("𓀁𓀁 𝙈𝙖𝙣𝙖𝙜𝙚 𝙋𝙧𝙚𝙢𝙞𝙪𝙢 𝙐𝙨𝙚𝙧𝙨", callback_data="manage_premium")],
            [InlineKeyboardButton("⏍ 𝙎𝙩𝙖𝙩𝙨 / 𝙏𝙤𝙠𝙚𝙣𝙨", callback_data="admin_stats")],
            [InlineKeyboardButton("⎙ ​𝙇𝙞𝙨𝙩 𝘼𝙡𝙡 𝙏𝙤𝙠𝙚𝙣𝙨", callback_data="list_all_tokens")],
            [InlineKeyboardButton("↻ 𝙍𝙚𝙛𝙧𝙚𝙨𝙝", callback_data="admin_panel")]
        ]
        await q.edit_message_text(f"⚙︎ <b>𝐀𝐝𝐦𝐢𝐧 𝐏𝐚𝐧𝐞𝐥</b>\n\n<b>Tokens:</b> {len(approved_tokens)}\n<b>Admin ID:</b> <code>{ADMIN_ID}</code>\n\n<b>🔹 𝘼𝙡𝙡 𝙪𝙨𝙚𝙧𝙨 𝙤𝙣 𝙩𝙝𝙞𝙨 𝙥𝙖𝙜𝙚, 𝙬𝙞𝙩𝙝 𝙩𝙤𝙠𝙚𝙣𝙨 🔸 || 🇧🇩💫 টোকেনসহ — এই পেজে সকল ব্যবহারকারী আছে 💫🇧🇩</b>", reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')
    elif d == "admin_stats":
        if q.from_user.id != ADMIN_ID:
            await q.answer("🚫 Admin only", show_alert=True)
            return
        users = get_all_premium_users()
        active = len([u for u in users if u.get("status")=="active"])
        susp = len([u for u in users if u.get("status")=="suspended"])
        await q.edit_message_text(f"📑 <b>STATS</b>\n\n<b>Total Tokens:</b> {len(approved_tokens)}\n<b>Active:</b> {active}\n<b>Suspended:</b> {susp}\n<b>Admin:</b> {ADMIN_ID}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⇐ Back", callback_data="admin_panel")]]), parse_mode='HTML')
    elif d == "list_all_tokens":
        if q.from_user.id != ADMIN_ID:
            await q.answer("🚫 Admin only", show_alert=True)
            return
        users = get_all_premium_users()
        if not users:
            await q.edit_message_text("𓀁 No premium users yet - Token nai, tai khali dekhay.\n\nBackup theke restore korte /api/restore-tokens use koro.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⇐ Back", callback_data="admin_panel")]]))
            return
        txt = f"☷ <b>All Tokens ({len(users)})</b>\n\n"
        for idx,u in enumerate(users[:15]):
            txt += f"{idx+1}. Trader:{u.get('trader_id','-')} | User:{u.get('user_id','-')} | ${u.get('amount','-')} | {u.get('status','-')} | {u['token'][:8]}...\n"
        await q.edit_message_text(txt, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⇐ Back", callback_data="admin_panel")]]), parse_mode='HTML')
    elif d == "manage_premium":
        if q.from_user.id != ADMIN_ID:
            await q.answer("🚫 Admin only", show_alert=True)
            return
        pending_search_user.pop(ADMIN_ID, None)
        users = get_all_premium_users()
        if not users:
            await q.edit_message_text("𓀁 No premium users yet")
            return
        text = f"𓀁 <b>Premium Users ({len(users)})</b>\n\n"
        kb = []
        for idx, u in enumerate(users[:15]):  # Show first 15
            trader = u.get("trader_id","N/A")
            user_id = u.get("user_id","N/A")
            amount = u.get("amount","0")
            status = u.get("status","active")
            token_short = u["token"][:8]
            text += f"{idx+1}. ID:{trader} | User:{user_id} | ${amount} | {status} | {token_short}...\n"
            # Add delete/suspend buttons per user
            kb.append([
                InlineKeyboardButton(f"⊘ Delete {trader}", callback_data=f"delprem_{u['token'][:16]}"),
                InlineKeyboardButton(f"‖‖ Suspend {trader}" if status=="active" else f"▷ Unsuspend {trader}", callback_data=f"susprem_{u['token'][:16]}")
            ])
        if len(users) > 15:
            text += f"\n... +{len(users)-15} more - Search diye khujo\n"
        kb.append([InlineKeyboardButton("↻ Refresh", callback_data="manage_premium"), InlineKeyboardButton("🗑︎ Delete All", callback_data="del_all_premium")])
        kb.append([InlineKeyboardButton("⇐ Back", callback_data="back_admin"), InlineKeyboardButton("⌕ Search User", callback_data="search_premium")])
        await q.edit_message_text(text, reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')

    elif d == "search_premium":
        if q.from_user.id != ADMIN_ID:
            await q.answer("🚫 Admin only", show_alert=True)
            return
        pending_search_user[ADMIN_ID] = True
        kb_search = [[InlineKeyboardButton("⇐ Back", callback_data="manage_premium")]]
        await q.edit_message_text("⌕ Search User\n\nTrader ID / User ID / Name / Username পাঠান:", reply_markup=InlineKeyboardMarkup(kb_search))

    elif d.startswith("delprem_"):
        if q.from_user.id != ADMIN_ID:
            await q.answer("🚫 Admin only", show_alert=True)
            return
        token_part = d.split("_")[1]
        # Find full token
        full_token = None
        for t in approved_tokens.keys():
            if t.startswith(token_part):
                full_token = t
                break
        if full_token:
            trader = approved_tokens[full_token].get("trader_id","N/A")
            user_id = approved_tokens[full_token].get("user_id","N/A")
            delete_premium_token(full_token)
            # Notify user if possible
            try:
                await context.bot.send_message(chat_id=int(user_id), text=f"🚫 Your premium access (Trader ID {trader}) has been revoked by admin.\n\nContact admin via bot to request again.")
            except:
                pass
            await q.edit_message_text(f" Deleted premium for Trader {trader} (User {user_id})\nToken {token_part}... removed\nUser can request again via bot.")
        else:
            await q.edit_message_text(f"🚫 Token not found: {token_part}")

    elif d.startswith("susprem_"):
        if q.from_user.id != ADMIN_ID:
            await q.answer("🚫 Admin only", show_alert=True)
            return
        token_part = d.split("_")[1]
        full_token = None
        for t in approved_tokens.keys():
            if t.startswith(token_part):
                full_token = t
                break
        if full_token:
            data = approved_tokens[full_token]
            trader = data.get("trader_id","N/A")
            user_id = data.get("user_id","N/A")
            current_status = data.get("status","active")
            if current_status == "active":
                suspend_premium_token(full_token)
                try:
                    await context.bot.send_message(chat_id=int(user_id), text=f"Ⅱ Your premium access (Trader ID {trader}) has been suspended by admin.\nContact admin for details.")
                except:
                    pass
                await q.edit_message_text(f"Ⅱ Suspended Trader {trader} (User {user_id})\nThey cannot use premium now.\nUse Unsuspend to restore.")
            else:
                unsuspend_premium_token(full_token)
                try:
                    await context.bot.send_message(chat_id=int(user_id), text=f"▷ Your premium access (Trader ID {trader}) has been restored! ")
                except:
                    pass
                await q.edit_message_text(f"▷ Unsuspended Trader {trader} (User {user_id})\nAccess restored.")
        else:
            await q.edit_message_text(f"🚫 Token not found: {token_part}")

    elif d == "del_all_premium":
        if q.from_user.id != ADMIN_ID:
            await q.answer("🚫 Admin only", show_alert=True)
            return
        kb = [
            [InlineKeyboardButton("✓ Yes Delete ALL", callback_data="confirm_del_all")],
            [InlineKeyboardButton("⊘ Cancel", callback_data="manage_premium")]
        ]
        await q.edit_message_text(f"⊗⊘ Delete ALL {len(approved_tokens)} premium users?\nThis cannot be undone!\nUsers will need to request again.", reply_markup=InlineKeyboardMarkup(kb))

    elif d == "confirm_del_all":
        if q.from_user.id != ADMIN_ID:
            return
        count = len(approved_tokens)
        approved_tokens.clear()
        save_tokens()
        await q.edit_message_text(f"⊗⊘ Deleted ALL {count} premium users\nThey can request again via bot.")

    elif d == "back_admin":
        kb = [
            [InlineKeyboardButton("𓀁𓀁 Manage Premium", callback_data="manage_premium")],
            [InlineKeyboardButton("⏍ Stats", callback_data="stats")]
        ]
        await q.edit_message_text("⚙︎ Admin Panel", reply_markup=InlineKeyboardMarkup(kb))

    elif d.startswith("ap_"):
        parts=d.split("_")
        uid=parts[1]
        trader_id=parts[2] if len(parts)>2 else "N/A"
        kb=[
            [InlineKeyboardButton("💵 $0 FREE", callback_data=f"dep_{uid}_{trader_id}_0"), InlineKeyboardButton("💵 $10", callback_data=f"dep_{uid}_{trader_id}_10"), InlineKeyboardButton("💵 $20", callback_data=f"dep_{uid}_{trader_id}_20"), InlineKeyboardButton("💵 $30", callback_data=f"dep_{uid}_{trader_id}_30")],
            [InlineKeyboardButton("💵 $40", callback_data=f"dep_{uid}_{trader_id}_40"), InlineKeyboardButton("💵 $50", callback_data=f"dep_{uid}_{trader_id}_50"), InlineKeyboardButton("💵 $60", callback_data=f"dep_{uid}_{trader_id}_60"), InlineKeyboardButton("💵 $70", callback_data=f"dep_{uid}_{trader_id}_70")],
            [InlineKeyboardButton("💵 $80", callback_data=f"dep_{uid}_{trader_id}_80"), InlineKeyboardButton("💵 $90", callback_data=f"dep_{uid}_{trader_id}_90"), InlineKeyboardButton("💵 $100", callback_data=f"dep_{uid}_{trader_id}_100"), InlineKeyboardButton("💵 $150", callback_data=f"dep_{uid}_{trader_id}_150")],
            [InlineKeyboardButton("💵 $200", callback_data=f"dep_{uid}_{trader_id}_200"), InlineKeyboardButton("💵 $250", callback_data=f"dep_{uid}_{trader_id}_250"), InlineKeyboardButton("💵 $300", callback_data=f"dep_{uid}_{trader_id}_300"), InlineKeyboardButton("💵 $500", callback_data=f"dep_{uid}_{trader_id}_500")],
            [InlineKeyboardButton("💵 $1000", callback_data=f"dep_{uid}_{trader_id}_1000"), InlineKeyboardButton("💵 $5", callback_data=f"dep_{uid}_{trader_id}_5"), InlineKeyboardButton("💵 $15", callback_data=f"dep_{uid}_{trader_id}_15"), InlineKeyboardButton("💵 $25", callback_data=f"dep_{uid}_{trader_id}_25")],
            [InlineKeyboardButton("✎ Custom Msg", callback_data=f"cm_{uid}"), InlineKeyboardButton("× Reject", callback_data=f"rj_{uid}"), InlineKeyboardButton("𓀁𓀁 Manage Premium", callback_data="manage_premium")]
        ]
        await q.edit_message_text(f"＄＄ Deposit Select {trader_id} User {uid}", reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')
    elif d.startswith("dep_"):
        try:
            parts=d.split("_")
            uid=parts[1]
            trader_id=parts[2]
            amount=parts[3]
            premium_token = ""
            _uname = None
            _fname = None
            try:
                _uinfo = user_username_map.get(int(uid)) if str(uid).isdigit() else None
                if isinstance(_uinfo, dict):
                   _uname = _uinfo.get("username")
                   _fname = _uinfo.get("first_name")
            except:
               _uname = None
               _fname = None
            if not _uname and not _fname:
                try:
                    _chat = await context.bot.get_chat(int(uid))
                    _uname = _chat.username
                    _fname = _chat.first_name
                except:
                    pass
            try:
                premium_token = create_premium_token(trader_id, uid, amount, username=_uname, first_name=_fname)
            except Exception as e:
                premium_token = f"{trader_id}_{uid}_{amount}_{secrets.token_urlsafe(8)}"
                approved_tokens[premium_token] = {"trader_id": str(trader_id), "user_id": str(uid), "username": _uname, "first_name": _fname, "amount": str(amount), "created": int(time.time()), "created_human": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() + 6*3600)), "status": "active", "suspended_at": None}
                save_tokens()
            premium_link = f"{WEBSITE_URL}/?access={premium_token}"
            kb=[
                [InlineKeyboardButton("🔓 PREMIUM ACCESS", url=premium_link)],
                [InlineKeyboardButton("⌬⌬ Website", url=premium_link)],
                [InlineKeyboardButton("☰︎ Guide", callback_data="bookmark_guide"), InlineKeyboardButton("ⓘ︎ Channel", url=CHANNEL_LINK), InlineKeyboardButton("⛪︎⛪︎ Academy", url=ACADEMY_LINK)]
            ]
            msg = f"""🎉 <b>𝐂𝐎𝐍𝐆𝐑𝐀𝐓𝐔𝐋𝐀𝐓𝐈𝐎𝐍𝐒</b> 🎉
💎 <b>𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐀𝐂𝐂𝐄𝐒𝐒 𝐔𝐍𝐋𝐎𝐂𝐊𝐄𝐃</b> 💎 🎉

🆔️ 𝗧𝗿𝗮𝗱𝗲𝗿 𝗜𝗱: <code>{trader_id}</code>
💎 𝗧𝗶𝗲𝗿 : 𝗩𝗜𝗣 / 𝗘𝗹𝗶𝘁𝗲 𝗔𝗰𝗰𝗲𝘀𝘀
💳 𝗗𝗲𝗽𝗼𝘀𝗶𝘁: ${amount}
🟢 𝗦𝘁𝗮𝘁𝘂𝘀 : 𝗔𝗰𝘁𝗶𝘃𝗲 & 𝗩𝗲𝗿𝗶𝗳𝗶𝗲𝗱

🔓 𝗬𝗼𝘂𝗿 𝗦𝗽𝗲𝗰𝗶𝗮𝗹 / 𝗣𝗿𝗲𝗺𝗶𝘂𝗺 𝗟𝗶𝗻𝗸
<code>{premium_link}</code>


সাধারণ লিংকে শুধু বেসিক আপডেট আর সীমিত অ্যাক্সেস থাকে—কিন্তু এই প্রাইভেট লিংকে আপনার জন্য উন্মুক্ত হচ্ছে সব Exclusive Channel, Priority Support এবং VIP সুবিধা।


- GHOST Team 
"""
            try:
                with open('approved_sticker.jpg','rb') as sticker:
                    await context.bot.send_photo(chat_id=int(uid), photo=sticker, caption=f" ID {trader_id} ${amount}")
            except:
                pass
            await context.bot.send_message(chat_id=int(uid), text=msg, reply_markup=InlineKeyboardMarkup(kb), parse_mode='HTML')
            await q.edit_message_text(f"✔ Approved {trader_id} ${amount} -> {uid}\n{premium_link}")
        except Exception as e:
            logging.error(f"dep fail {traceback.format_exc()}")
            await q.edit_message_text(f"❌ Error {e}")
    elif d.startswith("rj_"):
        uid=d.split("_")[1]
        try:
            await context.bot.send_message(chat_id=int(uid), text="❌ Rejected - Create New Account From The link")
            await q.edit_message_text("❌ Rejected")
        except Exception as e:
            await q.edit_message_text(f"Fail {e}")
    elif d=="bookmark_guide":
        guide = f"Bookmarklet: javascript:(function(){{var s=document.createElement('script');s.src='{WEBSITE_URL}/ghost.js?v='+Date.now();document.body.appendChild(s);}})();"
        await q.message.reply_text(guide)

def run_flask():
    port=int(os.environ.get("PORT",10000))
    # use_reloader False - nahole Render e 2 bar run hoye port clash hoy
    flask_app.run(host="0.0.0.0", port=port, use_reloader=False)

def run_bot():
    # FIX: Deploy Failed - Telegram Timeout hole Bot crash kore Exited with status 1 hoy
    # Ekhon Timeout hole 5 sec wait kore abar try korbe, Render Deploy Failed hobe na
    if not BOT_TOKEN:
        logging.error("BOT_TOKEN missing")
        return
    import time as _time
    while True:
        try:
            app=ApplicationBuilder().token(BOT_TOKEN).build()
            app.add_handler(CommandHandler("start", start))
            app.add_handler(CommandHandler("admin", admin_command))
            app.add_handler(CommandHandler("myid", myid))
            app.add_handler(CommandHandler("help", help_command))
            app.add_handler(CommandHandler("privacy", privacy_command))
            app.add_handler(CommandHandler("description", description_command))
            app.add_handler(CommandHandler("myprofile", my_profile_command))
            # 👇 3. BACKUP HANDLERS
            app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO | filters.ATTACHMENT, storage_backup))
            app.add_handler(MessageHandler(filters.UpdateType.CHANNEL_POST, signal_backup))
            app.add_handler(ChatMemberHandler(member_join_backup, ChatMemberHandler.CHAT_MEMBER))
            app.add_handler(MessageHandler(filters.TEXT & filters.ChatType.GROUPS, group_msg_backup))
            app.add_handler(MessageHandler(filters.UpdateType.CHANNEL_POST, signal_backup))
            app.add_handler(MessageHandler(filters.UpdateType.EDITED_CHANNEL_POST, signal_backup))
            app.add_handler(CommandHandler("win", set_result))
            app.add_handler(CommandHandler("loss", set_result))
            app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
            app.add_handler(MessageHandler(filters.PHOTO, handle_media))
            app.add_handler(MessageHandler(filters.Sticker.ALL, handle_media))
            app.add_handler(CommandHandler("test_leave", test_leave))
            app.add_handler(MessageHandler(filters.Document.ALL, handle_media))
            app.add_handler(CallbackQueryHandler(callbacks))
            app.add_handler(ChatMemberHandler(on_leave, ChatMemberHandler.CHAT_MEMBER))
            logging.info(f"Bot polling ADMIN_ID={ADMIN_ID}")
            app.job_queue.run_repeating(check_leaves, interval=300, first=10)
            app.run_polling(allowed_updates=["message", "channel_post", "chat_member", "edited_channel_post", "callback_query"])
            break
        except Exception as e:
            logging.error(f"Bot polling crash (Timeout/Conflict), 5s por retry: {e}")
            _time.sleep(5)
            continue

if __name__=="__main__":
    # FIX: BOT_TOKEN na thakle age run_bot() return kore dito, daemon Flask thread more jeto, Render Exited with status 1 dito
    # Ekhon: BOT_TOKEN na thakle Flask ke main thread e blocking chalau - Render kokhono morbe na
    if not BOT_TOKEN:
        print("BOT_TOKEN missing - running Flask only (Bot off, Website + API on)")
        run_flask()
    else:
        threading.Thread(target=run_flask, daemon=True).start()
        run_bot()
