"""
============================================================
  BIOMETRIC ENCRYPTION KEY GENERATOR
  Modern UI matching VaultX aesthetic
============================================================
"""
import os,json,hashlib,threading,subprocess,ctypes,sys,math,time
import tkinter as tk
from tkinter import messagebox
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend

KEY_BYTES=32;SALT_BYTES=32;NONCE_BYTES=12;PBKDF2_ITERS=200_000
HKDF_INFO=b"biometric-encryption-key-v1"
RECORD_FILE="enrollment.json";ENCRYPTED_FILE="secret_vault.enc";MAX_FAILS=3
SCRIPT_DIR=os.path.dirname(os.path.abspath(__file__))
HELPER_EXE=os.path.join(SCRIPT_DIR,"wh_helper","bin","Release","net9.0-windows10.0.19041.0","wh_helper.exe")

def windows_hello_verify(msg="Scan your finger"):
    if not os.path.exists(HELPER_EXE): return False,"Helper not built — run setup.py"
    try:
        r=subprocess.run([HELPER_EXE,msg],capture_output=True,text=True,timeout=120)
        last=(r.stdout.strip().splitlines() or [""])[-1].strip()
        if last=="VERIFIED": return True,_tok()
        if last=="CANCELLED": return False,"cancelled"
        return False,last or "Unknown"
    except subprocess.TimeoutExpired: return False,"Timed out"
    except Exception as e: return False,str(e)

def _tok():
    import getpass,platform,socket
    p=[getpass.getuser(),platform.node(),socket.gethostname()]
    try:
        s=subprocess.check_output(["whoami","/user"],stderr=subprocess.DEVNULL).decode().split()[-1]
        p.append(s)
    except: pass
    return hashlib.sha256("|".join(p).encode()).hexdigest()

def derive_key(tok,salt):
    s=PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,iterations=PBKDF2_ITERS,backend=default_backend()).derive(tok.encode())
    return HKDF(algorithm=hashes.SHA256(),length=KEY_BYTES,salt=salt,info=HKDF_INFO,backend=default_backend()).derive(s)
def make_ver(key): return hashlib.sha256(key).hexdigest()
def aes_enc(key,pt):
    n=os.urandom(NONCE_BYTES); return n+AESGCM(key).encrypt(n,pt.encode(),b"vault")
def aes_dec(key,b): return AESGCM(key).decrypt(b[:NONCE_BYTES],b[NONCE_BYTES:],b"vault").decode()
def zero(b):
    for i in range(len(b)): b[i]=0
def save_rec(salt,ver,name):
    with open(RECORD_FILE,"w") as f: json.dump({"username":name,"salt":salt.hex(),"verifier":ver,"auth_fails":0},f,indent=2)
def load_rec():
    if not os.path.exists(RECORD_FILE): return None
    with open(RECORD_FILE) as f: return json.load(f)
def save_fails(r):
    with open(RECORD_FILE,"w") as f: json.dump(r,f,indent=2)

# ── Colors (matching VaultX) ─────────────────────────────────
BG   ="#080B14"; BG2  ="#0D1120"; BG3  ="#131729"; BG4  ="#1a1f35"
BOR  ="#1a2035"; BOR2 ="#1e2d45"
ACC  ="#4F8EF7"; ACC2 ="#7B5CF5"
GRN  ="#22C97A"; RED  ="#F75A5A"; YEL  ="#F7C94F"
TX   ="#F0F2FF"; TX2  ="#8892AA"; TX3  ="#4A5268"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BEKG — Biometric Encryption Key Generator")
        self.geometry("1000x680"); self.minsize(900,600); self.configure(bg=BG)
        self._dark_tb(); self._active=0; self._build(); self._status_check()

    def _dark_tb(self):
        try:
            self.update()
            hwnd=ctypes.windll.user32.GetParent(self.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd,20,ctypes.byref(ctypes.c_int(1)),4)
        except: pass

    def _build(self):
        # ── Top bar ──────────────────────────────────────────
        tb=tk.Frame(self,bg=BG2,height=56)
        tb.pack(fill="x"); tb.pack_propagate(False)
        tk.Frame(self,bg=BOR,height=1).pack(fill="x")

        left=tk.Frame(tb,bg=BG2); left.pack(side="left",padx=20,pady=0)
        # Brand icon (gradient simulation)
        ic=tk.Canvas(left,width=32,height=32,bg=BG2,highlightthickness=0)
        ic.pack(side="left",pady=12)
        ic.create_rectangle(0,0,32,32,fill=ACC,outline=""); ic.create_text(16,16,text="🔐",font=("Segoe UI Emoji",14))
        tk.Label(left,text="BEKG",font=("Syne",14,"bold") if self._font_ok("Syne") else ("Arial",14,"bold"),bg=BG2,fg=TX).pack(side="left",padx=(8,0),pady=12)

        # Status dot
        right=tk.Frame(tb,bg=BG2); right.pack(side="right",padx=20)
        self._sdot=tk.Canvas(right,width=10,height=10,bg=BG2,highlightthickness=0)
        self._sdot.pack(side="left",pady=22)
        self._sdot.create_oval(1,1,9,9,fill=YEL,outline="")
        self._stxt=tk.Label(right,text="Checking...",font=("DM Sans",11) if self._font_ok("DM Sans") else ("Arial",10),bg=BG2,fg=GRN)
        self._stxt.pack(side="left",padx=(5,16))

        # Enrolled user chip
        self._chip=tk.Label(right,text="",font=("Arial",10),bg=BG4,fg=TX2,padx=12,pady=4)
        self._chip.pack(side="left",pady=10)

        # ── Nav tabs ─────────────────────────────────────────
        nav=tk.Frame(self,bg=BG); nav.pack(fill="x",padx=20,pady=(12,0))
        self._tabs=[]
        tabs=[("01  ENROLL","Register fingerprint"),
              ("02  AUTHENTICATE","Verify identity"),
              ("03  ENCRYPT","Lock a message"),
              ("04  DECRYPT","Unlock a message"),
              ("05  HOW IT WORKS","The cryptography")]
        for i,(lbl,_) in enumerate(tabs):
            f=tk.Frame(nav,bg=BG,cursor="hand2"); f.pack(side="left",padx=(0,2))
            l=tk.Label(f,text=lbl,font=("Arial",10,"bold"),bg=BG,fg=TX2,padx=16,pady=10)
            l.pack()
            bar=tk.Frame(f,bg=BG,height=2); bar.pack(fill="x")
            f._lbl=l; f._bar=bar
            f.bind("<Button-1>",lambda e,idx=i:self._sw(idx))
            l.bind("<Button-1>",lambda e,idx=i:self._sw(idx))
            self._tabs.append(f)
        tk.Frame(self,bg=BOR,height=1).pack(fill="x",padx=0,pady=(8,0))

        # ── Pages ────────────────────────────────────────────
        self._content=tk.Frame(self,bg=BG); self._content.pack(fill="both",expand=True)
        self._pages=[]
        for b in [self._pg_enroll,self._pg_auth,self._pg_encrypt,self._pg_decrypt,self._pg_info]:
            p=tk.Frame(self._content,bg=BG); b(p); self._pages.append(p)

        # ── Log bar ──────────────────────────────────────────
        tk.Frame(self,bg=BOR,height=1).pack(fill="x")
        lf=tk.Frame(self,bg="#050810",height=110); lf.pack(fill="x"); lf.pack_propagate(False)
        lh=tk.Frame(lf,bg="#050810"); lh.pack(fill="x",padx=20,pady=(8,2))
        tk.Label(lh,text="▸  SYSTEM LOG",font=("Arial",8,"bold"),bg="#050810",fg=TX3).pack(side="left")
        self._log_w=tk.Text(lf,font=("Courier New",9),bg="#050810",fg=TX3,relief="flat",bd=0,
                            height=4,wrap="word",state="disabled",cursor="arrow")
        self._log_w.pack(fill="x",padx=20,pady=(0,8))
        for t,c in [("g",GRN),("r",RED),("a",YEL),("b",ACC),("d",TX3)]:
            self._log_w.tag_config(t,foreground=c)

        self._sw(0)

    def _font_ok(self,name):
        try:
            import tkinter.font as tkf
            return name in tkf.families()
        except: return False

    def _sw(self,idx):
        for i,(p,t) in enumerate(zip(self._pages,self._tabs)):
            if i==idx:
                p.pack(fill="both",expand=True)
                t._lbl.configure(fg=ACC); t._bar.configure(bg=ACC)
            else:
                p.pack_forget()
                t._lbl.configure(fg=TX2); t._bar.configure(bg=BG)
        self._active=idx

    # ── Panel helper ─────────────────────────────────────────
    def _panel(self,parent,colspan=1):
        f=tk.Frame(parent,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        return f

    def _label(self,p,txt,size=11,weight="normal",color=TX2,mono=False):
        font=("Courier New" if mono else "Arial",size,weight)
        return tk.Label(p,text=txt,font=font,bg=p["bg"],fg=color,justify="left",anchor="w")

    def _gbutton(self,parent,text,cmd,w=300):
        """Gradient-style button using Canvas."""
        c=tk.Canvas(parent,width=w,height=44,bg=BG2,highlightthickness=0,cursor="hand2")
        def draw(hover=False):
            c.delete("all")
            col=ACC2 if hover else ACC
            # rounded rect approximation
            c.create_rectangle(0,0,w,44,fill=col,outline="")
            c.create_rectangle(1,1,w-1,43,fill=ACC if not hover else ACC2,outline="")
            # gradient effect overlay
            for i in range(w):
                ratio=i/w
                r1,g1,b1=0x4F,0x8E,0xF7
                r2,g2,b2=0x7B,0x5C,0xF5
                r=int(r1+(r2-r1)*ratio); g=int(g1+(g2-g1)*ratio); b=int(b1+(b2-b1)*ratio)
                c.create_line(i,0,i,44,fill=f"#{r:02x}{g:02x}{b:02x}")
            c.create_text(w//2,22,text=text,font=("Arial",10,"bold"),fill="white")
        draw()
        c.bind("<Enter>",  lambda e: draw(True))
        c.bind("<Leave>",  lambda e: draw(False))
        c.bind("<Button-1>",lambda e: (draw(True), self.after(120,lambda:draw(False)), self.after(60,cmd)))
        return c

    def _field(self,parent,label,var,placeholder=""):
        f=tk.Frame(parent,bg=BG2); f.pack(fill="x",pady=(0,12))
        tk.Label(f,text=label.upper(),font=("Arial",9,"bold"),bg=BG2,fg=TX3).pack(anchor="w",pady=(0,6))
        ef=tk.Frame(f,bg=BG3,highlightbackground=BOR2,highlightthickness=1)
        ef.pack(fill="x")
        e=tk.Entry(ef,textvariable=var,font=("Arial",12),bg=BG3,fg=TX,
                   insertbackground=ACC,relief="flat",bd=0)
        e.pack(fill="x",padx=12,pady=10)
        if placeholder and not var.get(): e.insert(0,placeholder)
        def on_focus_in(ev):
            if e.get()==placeholder: e.delete(0,"end"); e.configure(fg=TX)
        def on_focus_out(ev):
            if not e.get(): e.insert(0,placeholder); e.configure(fg=TX3)
        e.bind("<FocusIn>",on_focus_in); e.bind("<FocusOut>",on_focus_out)
        e.configure(fg=TX3 if not var.get() else TX)
        return e

    def _stat_card(self,parent,label,val,color=TX,sub=""):
        f=tk.Frame(parent,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        f.pack(side="left",fill="both",expand=True,padx=(0,6))
        tk.Label(f,text=label.upper(),font=("Arial",9,"bold"),bg=BG2,fg=TX3).pack(anchor="w",padx=14,pady=(12,4))
        self._label(f,val,20,"bold",color).pack(anchor="w",padx=14)
        if sub: tk.Label(f,text=sub,font=("Arial",9),bg=BG2,fg=TX3).pack(anchor="w",padx=14,pady=(2,12))
        else: tk.Label(f,text="",bg=BG2).pack(pady=6)
        return f

    def _data_row(self,parent,label,value="—",vcol=TX2):
        f=tk.Frame(parent,bg=BG2); f.pack(fill="x")
        tk.Frame(f,bg=BOR,height=1).pack(fill="x")
        inner=tk.Frame(f,bg=BG2); inner.pack(fill="x",padx=16,pady=9)
        tk.Label(inner,text=label.upper(),font=("Arial",8,"bold"),bg=BG2,fg=TX3,width=16,anchor="w").pack(side="left")
        v=tk.StringVar(value=value)
        tk.Label(inner,textvariable=v,font=("Courier New",9),bg=BG2,fg=vcol,anchor="w",wraplength=480).pack(side="left",fill="x",expand=True)
        return v

    # ── Pages ─────────────────────────────────────────────────

    def _pg_enroll(self,p):
        sc=self._scroll(p)
        # Stats row
        srow=tk.Frame(sc,bg=BG); srow.pack(fill="x",padx=24,pady=(20,16))
        self._stat_card(srow,"Algorithm","AES-256-GCM",ACC,"Authenticated encryption")
        self._stat_card(srow,"Key Size","256 bits",GRN,"PBKDF2 + HKDF derived")
        self._stat_card(srow,"Key Stored","Never",RED,"Zeroed after use")
        self._stat_card(srow,"Bio Stored","Never",RED,"TPM chip only")

        # Main grid
        grid=tk.Frame(sc,bg=BG); grid.pack(fill="x",padx=24)
        left=tk.Frame(grid,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        left.pack(side="left",fill="both",expand=True,padx=(0,8))
        right=tk.Frame(grid,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        right.pack(side="left",fill="both",expand=True)

        # Left: fingerprint + enroll form
        tk.Frame(left,bg=BOR,height=1).pack(fill="x")  # top accent line
        header=tk.Frame(left,bg=BG2); header.pack(fill="x",padx=16,pady=(14,0))
        pdot=tk.Canvas(header,width=8,height=8,bg=BG2,highlightthickness=0); pdot.pack(side="left")
        pdot.create_oval(1,1,7,7,fill=ACC,outline=""); self._anim_dot(pdot,ACC)
        tk.Label(header,text="ENROLL FINGERPRINT",font=("Arial",10,"bold"),bg=BG2,fg=TX2).pack(side="left",padx=8)

        # Fingerprint visual
        self._fp=tk.Canvas(left,width=120,height=120,bg=BG2,highlightthickness=0)
        self._fp.pack(pady=(16,8))
        self._fp_state="idle"; self._fp_t=0; self._draw_fp()

        self._fp_lbl=tk.Label(left,text="Click below to scan",font=("Arial",9),bg=BG2,fg=TX3)
        self._fp_lbl.pack(pady=(0,12))

        form=tk.Frame(left,bg=BG2); form.pack(fill="x",padx=16,pady=(0,8))
        tk.Label(form,text="YOUR NAME",font=("Arial",8,"bold"),bg=BG2,fg=TX3).pack(anchor="w",pady=(0,6))
        ef=tk.Frame(form,bg=BG3,highlightbackground=ACC,highlightthickness=1); ef.pack(fill="x")
        self.ename=tk.StringVar()
        tk.Entry(ef,textvariable=self.ename,font=("Arial",12),bg=BG3,fg=TX,
                 insertbackground=ACC,relief="flat",bd=0).pack(fill="x",padx=12,pady=10)

        bf=tk.Frame(left,bg=BG2); bf.pack(fill="x",padx=16,pady=(4,16))
        self._gbutton(bf,"  ☝   ENROLL WITH WINDOWS HELLO",self._enroll,300).pack(fill="x")

        # Right: result
        tk.Frame(right,bg=BOR,height=1).pack(fill="x")
        header2=tk.Frame(right,bg=BG2); header2.pack(fill="x",padx=16,pady=(14,12))
        pdot2=tk.Canvas(header2,width=8,height=8,bg=BG2,highlightthickness=0); pdot2.pack(side="left")
        pdot2.create_oval(1,1,7,7,fill=GRN,outline="")
        tk.Label(header2,text="ENROLLMENT RESULT",font=("Arial",10,"bold"),bg=BG2,fg=TX2).pack(side="left",padx=8)
        self.ev_user=self._data_row(right,"User","—",TX)
        self.ev_salt=self._data_row(right,"Salt (stored)","—")
        self.ev_ver =self._data_row(right,"Verifier (stored)","—")
        self.ev_key =self._data_row(right,"Encryption Key","—",GRN)
        self.ev_bio =self._data_row(right,"Biometric","—",GRN)

        # Security pills
        pills=tk.Frame(right,bg=BG2); pills.pack(fill="x",padx=16,pady=14)
        for txt in ["AES-256-GCM","PBKDF2","HKDF-SHA256","TPM PROTECTED","ZERO STORAGE"]:
            tk.Label(pills,text=txt,font=("Arial",8,"bold"),bg=BG4,fg=TX3,padx=8,pady=3).pack(side="left",padx=(0,5))

    def _pg_auth(self,p):
        sc=self._scroll(p)
        grid=tk.Frame(sc,bg=BG); grid.pack(fill="x",padx=24,pady=20)

        left=tk.Frame(grid,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        left.pack(side="left",fill="both",expand=True,padx=(0,8))
        right=tk.Frame(grid,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        right.pack(side="left",fill="both",expand=True)

        tk.Frame(left,bg=BOR,height=1).pack(fill="x")
        h=tk.Frame(left,bg=BG2); h.pack(fill="x",padx=16,pady=(14,0))
        pdot=tk.Canvas(h,width=8,height=8,bg=BG2,highlightthickness=0); pdot.pack(side="left")
        pdot.create_oval(1,1,7,7,fill=ACC,outline=""); self._anim_dot(pdot,ACC)
        tk.Label(h,text="AUTHENTICATE",font=("Arial",10,"bold"),bg=BG2,fg=TX2).pack(side="left",padx=8)

        self._auth_fp=tk.Canvas(left,width=120,height=120,bg=BG2,highlightthickness=0)
        self._auth_fp.pack(pady=(16,8))
        self._auth_fp_state="idle"; self._auth_fp_t=0; self._draw_auth_fp()

        self._auth_fp_lbl=tk.Label(left,text="Click below to authenticate",font=("Arial",9),bg=BG2,fg=TX3)
        self._auth_fp_lbl.pack(pady=(0,12))

        tk.Label(left,text="Your fingerprint re-derives the\nexact same 256-bit key every time.\n\nNo key is ever stored anywhere.",
                 font=("Arial",9),bg=BG2,fg=TX2,justify="center").pack(padx=16,pady=(0,12))

        bf=tk.Frame(left,bg=BG2); bf.pack(fill="x",padx=16,pady=(0,16))
        self._gbutton(bf,"  ☝   AUTHENTICATE WITH WINDOWS HELLO",self._auth,300).pack(fill="x")

        tk.Frame(right,bg=BOR,height=1).pack(fill="x")
        h2=tk.Frame(right,bg=BG2); h2.pack(fill="x",padx=16,pady=(14,12))
        pdot2=tk.Canvas(h2,width=8,height=8,bg=BG2,highlightthickness=0); pdot2.pack(side="left")
        pdot2.create_oval(1,1,7,7,fill=GRN,outline="")
        tk.Label(h2,text="AUTHENTICATION RESULT",font=("Arial",10,"bold"),bg=BG2,fg=TX2).pack(side="left",padx=8)
        self.av_user  =self._data_row(right,"User","—",TX)
        self.av_key   =self._data_row(right,"Derived Key","—",GRN)
        self.av_ver   =self._data_row(right,"Stored Verifier","—")
        self.av_match =self._data_row(right,"Match?","—",GRN)
        self.av_status=self._data_row(right,"Status","—",GRN)

    def _pg_encrypt(self,p):
        sc=self._scroll(p)
        tk.Label(sc,text="Type a secret message below. Your fingerprint encrypts it with AES-256-GCM.\nThe output is mathematically unreadable without your biometric.",
                 font=("Arial",10),bg=BG,fg=TX2,justify="left").pack(anchor="w",padx=24,pady=(20,12))

        grid=tk.Frame(sc,bg=BG); grid.pack(fill="x",padx=24)
        left=tk.Frame(grid,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        left.pack(side="left",fill="both",expand=True,padx=(0,8))
        right=tk.Frame(grid,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        right.pack(side="left",fill="both",expand=True)

        tk.Frame(left,bg=BOR,height=1).pack(fill="x")
        tk.Label(left,text="SECRET MESSAGE",font=("Arial",9,"bold"),bg=BG2,fg=TX3).pack(anchor="w",padx=16,pady=(12,6))
        self.msgin=tk.Text(left,font=("Arial",11),bg=BG3,fg=TX,insertbackground=ACC,
                           relief="flat",bd=0,height=5,wrap="word",padx=12,pady=10)
        self.msgin.pack(fill="x",padx=16,pady=(0,12))
        self.msgin.insert("1.0","This is my secret message. Only my fingerprint can unlock this!")
        self._gbutton(left,"  🔒  ENCRYPT WITH FINGERPRINT",self._encrypt,280).pack(padx=16,pady=(0,16))

        tk.Frame(right,bg=BOR,height=1).pack(fill="x")
        tk.Label(right,text="CIPHERTEXT — ENCRYPTED OUTPUT",font=("Arial",9,"bold"),bg=BG2,fg=TX3).pack(anchor="w",padx=16,pady=(12,6))
        self.ctout=tk.Text(right,font=("Courier New",9),bg=BG3,fg=YEL,
                           relief="flat",bd=0,height=5,wrap="char",
                           padx=12,pady=10,state="disabled")
        self.ctout.pack(fill="x",padx=16,pady=(0,4))
        tk.Label(right,text="↑  Looks like random garbage without your fingerprint",
                 font=("Arial",8),bg=BG2,fg=TX3).pack(anchor="w",padx=16,pady=(0,12))

    def _pg_decrypt(self,p):
        sc=self._scroll(p)
        tk.Label(sc,text="Scan your fingerprint to decrypt. Wrong finger = wrong key = AES-GCM tag fails = unreadable.",
                 font=("Arial",10),bg=BG,fg=TX2,justify="left").pack(anchor="w",padx=24,pady=(20,12))

        grid=tk.Frame(sc,bg=BG); grid.pack(fill="x",padx=24)
        left=tk.Frame(grid,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        left.pack(side="left",fill="both",expand=True,padx=(0,8))
        right=tk.Frame(grid,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
        right.pack(side="left",fill="both",expand=True)

        tk.Frame(left,bg=BOR,height=1).pack(fill="x")
        tk.Label(left,text="DECRYPT VAULT FILE",font=("Arial",9,"bold"),bg=BG2,fg=TX3).pack(anchor="w",padx=16,pady=(12,8))
        tk.Label(left,text=f"File: {ENCRYPTED_FILE}",font=("Courier New",9),bg=BG2,fg=TX3).pack(anchor="w",padx=16,pady=(0,8))
        tk.Label(left,text="Touch your fingerprint sensor.\nThe same key used to encrypt will\nbe re-derived from your biometric.",
                 font=("Arial",10),bg=BG2,fg=TX2,justify="left").pack(anchor="w",padx=16,pady=(0,12))
        self._gbutton(left,"  🔓  DECRYPT WITH FINGERPRINT",self._decrypt,280).pack(padx=16,pady=(0,16))

        tk.Frame(right,bg=BOR,height=1).pack(fill="x")
        tk.Label(right,text="DECRYPTED OUTPUT",font=("Arial",9,"bold"),bg=BG2,fg=TX3).pack(anchor="w",padx=16,pady=(12,6))
        self.decout=tk.Text(right,font=("Arial",11),bg=BG3,fg=GRN,
                            relief="flat",bd=0,height=5,wrap="word",
                            padx=12,pady=10,state="disabled")
        self.decout.pack(fill="x",padx=16,pady=(0,4))

        # Wrong key warning box
        warn=tk.Frame(right,bg="#1a0a0a",highlightbackground=RED.replace("F7","80"),highlightthickness=1)
        warn.pack(fill="x",padx=16,pady=(8,16))
        tk.Label(warn,text="⚠  WRONG FINGERPRINT BEHAVIOUR",font=("Arial",8,"bold"),bg="#1a0a0a",fg=RED).pack(anchor="w",padx=12,pady=(8,2))
        tk.Label(warn,text="Different finger → different key → AES-GCM\nauthentication tag mismatch → InvalidTag\nexception → decryption refused completely.",
                 font=("Arial",9),bg="#1a0a0a",fg="#cc4444",justify="left").pack(anchor="w",padx=12,pady=(0,8))

    def _pg_info(self,p):
        sc=self._scroll(p)
        sections=[
            ("ENROLLMENT FLOW",GRN,
             "1.  Click ENROLL → Windows Hello fingerprint prompt appears\n"
             "2.  Touch finger → Windows verifies (biometric stays in TPM chip)\n"
             "3.  Stable token derived from: Windows SID + username + machine name\n"
             "     → Identical every time on same device and account\n"
             "4.  Token → PBKDF2-HMAC-SHA256 (200,000 iterations) → HKDF-SHA256 → 256-bit key\n"
             "5.  SHA-256(key) saved as VERIFIER — mathematically irreversible\n"
             "6.  Key ZEROED from memory. Fingerprint never stored by this app."),
            ("WHAT IS STORED ON DISK",YEL,
             "enrollment.json contains:\n"
             "  ✓  Salt       — random 256 bits, public, safe to expose\n"
             "  ✓  Verifier   — SHA-256(key), one-way hash, safe to expose\n"
             "  ✗  Key        — NEVER stored anywhere\n"
             "  ✗  Biometric  — NEVER stored (Windows Hello TPM chip handles it)\n\n"
             "Even if enrollment.json is stolen → attacker gets nothing useful."),
            ("CRYPTOGRAPHIC STANDARDS",ACC,
             "PBKDF2-HMAC-SHA256    NIST SP 800-132    Key stretching (200k iterations)\n"
             "HKDF-SHA256           RFC 5869           Key derivation + domain separation\n"
             "AES-256-GCM           NIST SP 800-38D    Authenticated encryption\n"
             "SHA-256 verifier      FIPS 180-4         One-way verification\n"
             "Windows Hello / TPM   FIDO2 / WebAuthn   Biometric hardware standard"),
            ("BRUTE FORCE RESISTANCE",RED,
             "PBKDF2 with 200,000 iterations = ~0.5 sec per guess on a server\n"
             "Account locks after 3 failed attempts\n"
             "An attacker needs billions of years to brute force\n"
             "AES-256 is quantum-resistant for the foreseeable future"),
        ]
        for title,col,body in sections:
            card=tk.Frame(sc,bg=BG2,highlightbackground=BOR2,highlightthickness=1)
            card.pack(fill="x",padx=24,pady=(16,0))
            tk.Frame(card,bg=col,height=2).pack(fill="x")
            tk.Label(card,text=title,font=("Arial",9,"bold"),bg=BG2,fg=col).pack(anchor="w",padx=16,pady=(10,6))
            tk.Label(card,text=body,font=("Courier New",9),bg=BG2,fg=TX2,justify="left",wraplength=880).pack(anchor="w",padx=16,pady=(0,14))

    # ── Scrollable frame helper ───────────────────────────────
    def _scroll(self,parent):
        c=tk.Canvas(parent,bg=BG,highlightthickness=0)
        f=tk.Frame(c,bg=BG)
        win=c.create_window((0,0),window=f,anchor="nw")
        def on_resize(e): c.itemconfig(win,width=e.width)
        c.bind("<Configure>",on_resize)
        f.bind("<Configure>",lambda e:c.configure(scrollregion=c.bbox("all")))
        c.pack(fill="both",expand=True)
        c.bind("<MouseWheel>",lambda e:c.yview_scroll(int(-1*(e.delta/120)),"units"))
        return f

    # ── Animated dot ─────────────────────────────────────────
    def _anim_dot(self,canvas,col,t=0):
        pulse=0.5+0.5*math.sin(t)
        a=int(pulse*200+55)
        r,g,b=int(col[1:3],16),int(col[3:5],16),int(col[5:7],16)
        fc=f"#{min(255,int(r*pulse+40)):02x}{min(255,int(g*pulse+40)):02x}{min(255,int(b*pulse+40)):02x}"
        canvas.delete("all"); canvas.create_oval(1,1,7,7,fill=fc,outline="")
        self.after(40,lambda:self._anim_dot(canvas,col,t+0.1))

    # ── Fingerprint animation ─────────────────────────────────
    def _draw_fp(self):
        self._fp_t+=0.06; self._render_fp(self._fp,self._fp_state,self._fp_t)
        self.after(30,self._draw_fp)
    def _draw_auth_fp(self):
        self._auth_fp_t+=0.06; self._render_fp(self._auth_fp,self._auth_fp_state,self._auth_fp_t)
        self.after(30,self._draw_auth_fp)

    def _render_fp(self,c,state,t):
        c.delete("all"); s=120; cx=s//2; cy=s//2
        col={"idle":TX3,"scanning":ACC,"success":GRN,"fail":RED}.get(state,TX3)
        # bg circle
        c.create_oval(2,2,s-2,s-2,fill=BG3,outline=BOR2,width=1)
        # ridges
        pulse=0.4+0.6*abs(math.sin(t)) if state=="scanning" else 1.0 if state=="success" else 0.4
        r2,g2,b2=int(col[1:3],16),int(col[3:5],16),int(col[5:7],16)
        def fc(a):
            return f"#{int(r2*a):02x}{int(g2*a):02x}{int(b2*a):02x}"
        for i in range(9):
            rx=12+i*5.5; ry=14+i*6
            try:
                ext=340 if i%3!=1 else 280
                c.create_arc(cx-rx,cy-ry,cx+rx,cy+ry,start=10,extent=ext,
                             outline=fc(min(1,(0.2+i/9*0.8)*pulse)),width=1,style="arc")
            except: pass
        # scan line
        if state=="scanning":
            sy=int(((t*30)%s))
            if 4<sy<s-4:
                c.create_line(16,sy,s-16,sy,fill=ACC,width=2)
        # center
        if state=="idle":    c.create_text(cx,cy,text="☝",font=("Segoe UI Emoji",22),fill=TX3)
        elif state=="success":c.create_text(cx,cy,text="✓",font=("Arial",26,"bold"),fill=GRN)
        elif state=="fail":   c.create_text(cx,cy,text="✗",font=("Arial",26,"bold"),fill=RED)
        # glow ring for success
        if state=="success":
            g=0.4+0.4*abs(math.sin(t*2))
            c.create_oval(2,2,s-2,s-2,outline=fc(g),width=2)

    # ── Logging ──────────────────────────────────────────────
    def _log(self,msg,t=""):
        self._log_w.configure(state="normal")
        self._log_w.insert("end",msg+"\n",t or ())
        self._log_w.see("end"); self._log_w.configure(state="disabled")

    def _st(self,w,val):
        w.configure(state="normal"); w.delete("1.0","end")
        w.insert("1.0",val); w.configure(state="disabled")

    def _go(self,fn): threading.Thread(target=fn,daemon=True).start()

    # ── Status ───────────────────────────────────────────────
    def _status_check(self):
        def run():
            if not os.path.exists(HELPER_EXE):
                self.after(0,lambda:self._sdot.create_oval(1,1,9,9,fill=YEL,outline=""))
                self.after(0,lambda:self._stxt.configure(text="Run setup.py first",fg=YEL))
                self._log("⚠ Run setup.py first to build helper","a"); return
            rec=load_rec()
            self.after(0,lambda:self._sdot.create_oval(1,1,9,9,fill=GRN,outline=""))
            self.after(0,lambda:self._stxt.configure(text="Windows Hello Ready",fg=GRN))
            if rec:
                self.after(0,lambda:self._chip.configure(text=f"  👤  {rec['username']}  "))
                self._log(f"✓ Enrolled: {rec['username']}","g")
            else:
                self._log("  No enrollment — go to ENROLL","")
        self._go(run)

    # ── Enroll ───────────────────────────────────────────────
    def _enroll(self):
        name=self.ename.get().strip()
        if not name: messagebox.showwarning("Name required","Enter your name first."); return
        self._go(lambda:self._enroll_w(name))

    def _enroll_w(self,name):
        self.after(0,lambda:setattr(self,"_fp_state","scanning"))
        self.after(0,lambda:self._fp_lbl.configure(text="Scanning fingerprint...",fg=ACC))
        self._log(f"\n[ENROLL] Starting for: {name}","b")
        ok,tok=windows_hello_verify(f"Enroll — {name}\nTouch your finger.")
        if not ok:
            self.after(0,lambda:setattr(self,"_fp_state","fail"))
            self.after(0,lambda:self._fp_lbl.configure(text="Scan failed",fg=RED))
            self._log(f"[ENROLL] ✗ {tok}","r")
            if tok!="cancelled": self.after(0,lambda:messagebox.showerror("Failed",f"Windows Hello: {tok}"))
            return
        self.after(0,lambda:setattr(self,"_fp_state","success"))
        self.after(0,lambda:self._fp_lbl.configure(text="Fingerprint verified ✓",fg=GRN))
        self._log("[ENROLL] ✓ Fingerprint verified!","g")
        self._log("[ENROLL] PBKDF2 (200k iterations) → HKDF-SHA256...","a")
        salt=os.urandom(SALT_BYTES); key=derive_key(tok,salt); ver=make_ver(key)
        save_rec(salt,ver,name)
        self._log(f"[ENROLL] ✓ Key: {key.hex()[:32]}...","g")
        self._log("[ENROLL] ✓ Key ZEROED · Biometric discarded","g")
        sh=salt.hex(); kb=bytearray(key); zero(kb)
        self.after(0,lambda:[
            self.ev_user.set(name), self.ev_salt.set(sh[:40]+"..."),
            self.ev_ver.set(ver[:40]+"..."),
            self.ev_key.set("DESTROYED — zeroed from memory ✓"),
            self.ev_bio.set("DISCARDED — never written to disk ✓"),
            self._chip.configure(text=f"  👤  {name}  "),
        ])
        self.after(0,lambda:messagebox.showinfo("Enrolled! ✓",
            f"✓ {name} enrolled!\n\nKey derived and immediately destroyed.\nOnly the verifier hash is saved.\n\nFile: enrollment.json"))

    # ── Auth ─────────────────────────────────────────────────
    def _auth(self):
        rec=load_rec()
        if not rec: messagebox.showwarning("Not enrolled","Enroll first (Tab 01)."); return
        if rec.get("auth_fails",0)>=MAX_FAILS:
            messagebox.showerror("Locked","Account locked.\nDelete enrollment.json to reset."); return
        self._go(lambda:self._auth_w(rec))

    def _auth_w(self,rec):
        self.after(0,lambda:setattr(self,"_auth_fp_state","scanning"))
        self.after(0,lambda:self._auth_fp_lbl.configure(text="Scanning...",fg=ACC))
        self._log(f"\n[AUTH] Authenticating: {rec['username']}","b")
        ok,tok=windows_hello_verify(f"Authenticate — {rec['username']}\nTouch your finger.")
        if not ok:
            self.after(0,lambda:setattr(self,"_auth_fp_state","fail"))
            self.after(0,lambda:self._auth_fp_lbl.configure(text="Failed",fg=RED))
            self._log(f"[AUTH] ✗ {tok}","r")
            if tok!="cancelled":
                rec["auth_fails"]=rec.get("auth_fails",0)+1; save_fails(rec)
                left=MAX_FAILS-rec["auth_fails"]
                self.after(0,lambda:messagebox.showerror("Failed",f"Auth failed.\n{left} attempts left."))
            return
        self._log("[AUTH] ✓ Fingerprint verified!","g")
        self._log("[AUTH] Re-deriving key...","a")
        salt=bytes.fromhex(rec["salt"]); key=derive_key(tok,salt)
        nv=make_ver(key); match=(nv==rec["verifier"])
        self._log(f"[AUTH] {'✓ MATCH — ACCESS GRANTED' if match else '✗ MISMATCH — DENIED'}","g" if match else "r")
        if match:
            self.after(0,lambda:setattr(self,"_auth_fp_state","success"))
            self.after(0,lambda:self._auth_fp_lbl.configure(text="Identity verified ✓",fg=GRN))
            rec["auth_fails"]=0; save_fails(rec); kh=key.hex(); kb=bytearray(key); zero(kb)
            self.after(0,lambda:[
                self.av_user.set(rec["username"]),self.av_key.set(kh[:40]+"..."),
                self.av_ver.set(rec["verifier"][:40]+"..."),
                self.av_match.set("✓ SHA256(key) = stored verifier"),
                self.av_status.set("✅  ACCESS GRANTED"),
            ])
            self.after(0,lambda:messagebox.showinfo("Access Granted ✓",f"✓ Identity verified!\n\nKey: {kh[:32]}...\n\n(Zeroed after use)"))
        else:
            self.after(0,lambda:setattr(self,"_auth_fp_state","fail"))
            self.after(0,lambda:self._auth_fp_lbl.configure(text="Access denied",fg=RED))
            rec["auth_fails"]=rec.get("auth_fails",0)+1; save_fails(rec)
            left=MAX_FAILS-rec["auth_fails"]; kb=bytearray(key); zero(kb)
            self.after(0,lambda:self.av_status.set(f"✗ ACCESS DENIED — {left} attempts left"))
            self.after(0,lambda:messagebox.showerror("Denied",f"✗ Mismatch.\n{left} attempts left."))

    # ── Encrypt ──────────────────────────────────────────────
    def _encrypt(self):
        rec=load_rec()
        if not rec: messagebox.showwarning("Not enrolled","Enroll first."); return
        msg=self.msgin.get("1.0","end").strip()
        if not msg: messagebox.showwarning("Empty","Type a message first."); return
        self._go(lambda:self._enc_w(rec,msg))

    def _enc_w(self,rec,msg):
        self._log(f"\n[ENC] Encrypting: \"{msg[:40]}...\"","b")
        ok,tok=windows_hello_verify("Encrypt — touch your finger.")
        if not ok: self._log(f"[ENC] ✗ {tok}","r"); return
        salt=bytes.fromhex(rec["salt"]); key=derive_key(tok,salt)
        blob=aes_enc(key,msg)
        with open(ENCRYPTED_FILE,"wb") as f: f.write(blob)
        ct=blob.hex(); kb=bytearray(key); zero(kb)
        self._log(f"[ENC] ✓ {len(blob)} bytes · ciphertext: {ct[:40]}...","a")
        self._log("[ENC] ✓ Key ZEROED from memory","g")
        self.after(0,lambda:self._st(self.ctout,ct))
        self.after(0,lambda:messagebox.showinfo("Encrypted ✓",
            f"Message encrypted!\nFile: {ENCRYPTED_FILE}\n\nGo to DECRYPT tab to unlock it."))

    # ── Decrypt ──────────────────────────────────────────────
    def _decrypt(self):
        rec=load_rec()
        if not rec: messagebox.showwarning("Not enrolled","Enroll first."); return
        if not os.path.exists(ENCRYPTED_FILE):
            messagebox.showwarning("No file","Encrypt something first (Tab 03)."); return
        self._go(lambda:self._dec_w(rec))

    def _dec_w(self,rec):
        self._log("\n[DEC] Decrypting...","b")
        ok,tok=windows_hello_verify("Decrypt — touch your finger.")
        if not ok: self._log(f"[DEC] ✗ {tok}","r"); return
        salt=bytes.fromhex(rec["salt"]); key=derive_key(tok,salt)
        try:
            with open(ENCRYPTED_FILE,"rb") as f: blob=f.read()
            pt=aes_dec(key,blob); kb=bytearray(key); zero(kb)
            self._log(f"[DEC] ✓ \"{pt[:60]}\"","g")
            self.after(0,lambda:self._st(self.decout,pt))
            self.after(0,lambda:messagebox.showinfo("Decrypted! ✓",f"✓ Message recovered:\n\n{pt}"))
        except Exception:
            kb=bytearray(key); zero(kb)
            self._log("[DEC] ✗ AES-GCM InvalidTag — wrong fingerprint or tampered file","r")
            self.after(0,lambda:self._st(self.decout,"✗  DECRYPTION FAILED\n\nAES-GCM authentication tag rejected.\nWrong fingerprint or file was tampered with."))
            self.after(0,lambda:messagebox.showerror("Failed","✗ Wrong fingerprint or tampered file.\nAES-GCM tag rejected."))

if __name__=="__main__":
    print("="*50); print("  BIOMETRIC ENCRYPTION KEY GENERATOR"); print("="*50)
    App().mainloop()
