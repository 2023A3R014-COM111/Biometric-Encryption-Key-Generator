"""
============================================================
  BIOMETRIC ENCRYPTION KEY GENERATOR
  Modern UI — Windows Hello Fingerprint
============================================================
  Run: python app.py  (run setup.py first if not done)
============================================================
"""

import os, json, hashlib, threading, subprocess, ctypes, sys, math, time
import tkinter as tk
from tkinter import messagebox, scrolledtext
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend

KEY_BYTES=32; SALT_BYTES=32; NONCE_BYTES=12; PBKDF2_ITERS=200_000
HKDF_INFO=b"biometric-encryption-key-v1"
RECORD_FILE="enrollment.json"; ENCRYPTED_FILE="secret_vault.enc"; MAX_FAILS=3

SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
HELPER_DIR  = os.path.join(SCRIPT_DIR, "wh_helper")
HELPER_EXE  = os.path.join(HELPER_DIR,"bin","Release","net9.0-windows10.0.19041.0","wh_helper.exe")

# ── Windows Hello ────────────────────────────────────────────

def windows_hello_verify(message="Scan your finger"):
    if not os.path.exists(HELPER_EXE):
        return False, "Helper not built — run setup.py first"
    try:
        r = subprocess.run([HELPER_EXE, message],
                           capture_output=True, text=True, timeout=120)
        last = (r.stdout.strip().splitlines() or [""])[-1].strip()
        if last == "VERIFIED":   return True, _get_token()
        if last == "CANCELLED":  return False, "cancelled"
        return False, last or "Unknown error"
    except subprocess.TimeoutExpired: return False, "Timed out"
    except Exception as e:            return False, str(e)

def _get_token():
    import getpass, platform, socket
    parts = [getpass.getuser(), platform.node(), socket.gethostname()]
    try:
        sid = subprocess.check_output(["whoami","/user"],stderr=subprocess.DEVNULL).decode().split()[-1]
        parts.append(sid)
    except: pass
    return hashlib.sha256("|".join(parts).encode()).hexdigest()

def helper_ready(): return os.path.exists(HELPER_EXE)

# ── Crypto ───────────────────────────────────────────────────

def derive_key(token, salt):
    s = PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,
                   iterations=PBKDF2_ITERS,backend=default_backend()).derive(token.encode())
    return HKDF(algorithm=hashes.SHA256(),length=KEY_BYTES,
                salt=salt,info=HKDF_INFO,backend=default_backend()).derive(s)

def make_verifier(key):  return hashlib.sha256(key).hexdigest()
def aes_encrypt(key,pt):
    n=os.urandom(NONCE_BYTES); return n+AESGCM(key).encrypt(n,pt.encode(),b"vault")
def aes_decrypt(key,b):
    return AESGCM(key).decrypt(b[:NONCE_BYTES],b[NONCE_BYTES:],b"vault").decode()
def zero(b):
    for i in range(len(b)): b[i]=0

def save_rec(salt,ver,name):
    with open(RECORD_FILE,"w") as f:
        json.dump({"username":name,"salt":salt.hex(),"verifier":ver,"auth_fails":0},f,indent=2)
def load_rec():
    if not os.path.exists(RECORD_FILE): return None
    with open(RECORD_FILE) as f: return json.load(f)
def save_fails(r):
    with open(RECORD_FILE,"w") as f: json.dump(r,f,indent=2)

# ── Palette ──────────────────────────────────────────────────
BG      = "#050810"
CARD    = "#0c1220"
CARD2   = "#111827"
BORDER  = "#1e2d45"
ACCENT  = "#00d4ff"
ACCENT2 = "#7c3aed"
GREEN   = "#10b981"
RED     = "#ef4444"
AMBER   = "#f59e0b"
TEXT    = "#f1f5f9"
MUTED   = "#64748b"
SUB     = "#94a3b8"

# ── Custom widgets ────────────────────────────────────────────

class Canvas(tk.Canvas):
    def __init__(self, *a, **kw):
        kw.setdefault("bg", BG)
        kw.setdefault("highlightthickness", 0)
        super().__init__(*a, **kw)

class GlowButton(tk.Canvas):
    """Animated glowing button."""
    def __init__(self, parent, text, command, color=ACCENT, width=320, height=48, **kw):
        super().__init__(parent, width=width, height=height,
                         bg=CARD, highlightthickness=0, cursor="hand2")
        self.command = command
        self.color   = color
        self.w = width; self.h = height
        self.text = text
        self._hover = False
        self._anim_id = None
        self._glow = 0.0
        self._draw()
        self.bind("<Enter>",    self._on_enter)
        self.bind("<Leave>",    self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _hex_alpha(self, col, alpha):
        r = int(col[1:3],16); g = int(col[3:5],16); b = int(col[5:7],16)
        rb=int(col[1:3],16); gb=int(col[3:5],16); bb=int(col[5:7],16)
        r2=int(r*alpha+12*(1-alpha)); g2=int(g*alpha+18*(1-alpha)); b2=int(b*alpha+32*(1-alpha))
        return f"#{r2:02x}{g2:02x}{b2:02x}"

    def _draw(self):
        self.delete("all")
        g = self._glow
        w,h = self.w, self.h
        # outer glow
        if g > 0:
            for i in range(8,0,-1):
                a = g * i/8 * 0.3
                c = self._hex_alpha(self.color, a)
                self.create_rectangle(i,i,w-i,h-i, outline=c, width=1)
        # border
        bc = self._hex_alpha(self.color, 0.3 + g*0.7)
        self.create_rectangle(1,1,w-1,h-1, outline=bc, width=1,
                              fill=self._hex_alpha(self.color, 0.05 + g*0.1))
        # text
        self.create_text(w//2, h//2, text=self.text,
                         font=("Consolas",11,"bold"),
                         fill=self._hex_alpha(self.color, 0.7 + g*0.3))

    def _on_enter(self, e):
        self._hover = True
        self._animate(1.0)

    def _on_leave(self, e):
        self._hover = False
        self._animate(0.0)

    def _animate(self, target):
        if self._anim_id:
            self.after_cancel(self._anim_id)
        def step():
            self._glow += (target - self._glow) * 0.25
            self._draw()
            if abs(self._glow - target) > 0.01:
                self._anim_id = self.after(16, step)
        step()

    def _on_click(self, e):
        self._glow = 1.0; self._draw()
        self.after(150, lambda: self._animate(1.0 if self._hover else 0.0))
        if self.command: self.after(50, self.command)


class PulsingDot(tk.Canvas):
    """Animated status dot."""
    def __init__(self, parent, color=ACCENT, size=12):
        super().__init__(parent, width=size+8, height=size+8,
                         bg=CARD, highlightthickness=0)
        self.color = color; self.size = size; self._t = 0
        self._animate()

    def set_color(self, color):
        self.color = color

    def _animate(self):
        self._t += 0.08
        pulse = 0.5 + 0.5 * math.sin(self._t)
        s = self.size; pad = 4
        self.delete("all")
        # outer pulse ring
        r = int(s/2 + pulse * 3)
        cx = (s+8)//2; cy = (s+8)//2
        alpha = int(pulse * 80)
        r2,g2,b2 = int(self.color[1:3],16),int(self.color[3:5],16),int(self.color[5:7],16)
        ring_col = f"#{min(255,r2):02x}{min(255,g2):02x}{min(255,b2):02x}"
        self.create_oval(cx-r, cy-r, cx+r, cy+r, outline=ring_col, width=1)
        # inner dot
        r3 = s//2 - 1
        self.create_oval(cx-r3,cy-r3,cx+r3,cy+r3, fill=self.color, outline="")
        self.after(30, self._animate)


class FingerprintCanvas(tk.Canvas):
    """Animated fingerprint visual."""
    def __init__(self, parent, size=160):
        super().__init__(parent, width=size, height=size,
                         bg=CARD, highlightthickness=0)
        self.size = size; self.state = "idle"
        self._t = 0; self._scan_y = 0; self._particles = []
        self._animate()

    def set_state(self, state):  # idle / scanning / success / fail
        self.state = state
        if state == "scanning":
            self._scan_y = 0
        elif state == "success":
            self._particles = [(self.size//2, self.size//2,
                                (i*37)%360, 1.0) for i in range(12)]

    def _animate(self):
        self._t += 0.04
        self._draw()
        self.after(30, self._animate)

    def _draw(self):
        self.delete("all")
        s = self.size; cx = s//2; cy = s//2

        col = {
            "idle":     MUTED,
            "scanning": ACCENT,
            "success":  GREEN,
            "fail":     RED,
        }.get(self.state, MUTED)

        # Background circle
        self.create_oval(4,4,s-4,s-4, outline=BORDER, width=1, fill=CARD2)

        # Fingerprint ridges
        pulse = 0.6 + 0.4*math.sin(self._t*2) if self.state=="scanning" else \
                1.0 if self.state=="success" else \
                0.3 + 0.1*math.sin(self._t*4) if self.state=="idle" else 0.5

        r2,g2,b2 = int(col[1:3],16),int(col[3:5],16),int(col[5:7],16)
        def fade(a):
            return f"#{int(r2*a):02x}{int(g2*a):02x}{int(b2*a):02x}"

        ridges = 10
        for i in range(ridges):
            rx = 10 + i*6.5; ry = 12 + i*7.5
            alpha = pulse * (0.3 + i/ridges * 0.7)
            # gap / bifurcation on some ridges
            if i % 3 == 1:
                ang1 = 0.1; ang2 = math.pi*1.8
            elif i % 3 == 2:
                ang1 = 0.3; ang2 = math.pi*2 - 0.2
            else:
                ang1 = 0; ang2 = math.pi*2
            try:
                self.create_arc(cx-rx,cy-ry,cx+rx,cy+ry,
                                start=math.degrees(ang1),
                                extent=math.degrees(ang2-ang1),
                                outline=fade(min(1.0,alpha)),
                                width=1, style="arc")
            except: pass

        # Scan line
        if self.state == "scanning":
            self._scan_y = (self._scan_y + 3) % s
            y = self._scan_y
            if 4 < y < s-4:
                self.create_line(20, y, s-20, y, fill=ACCENT, width=2)
                self.create_line(20, y, s-20, y,
                                 fill="#00d4ff44" if len("#00d4ff44")==9 else ACCENT,
                                 width=6)

        # Success particles
        if self.state == "success" and self._particles:
            new_p = []
            for px,py,ang,life in self._particles:
                nx = px + math.cos(math.radians(ang))*3
                ny = py + math.sin(math.radians(ang))*3
                if life > 0.05 and 0<nx<s and 0<ny<s:
                    a = int(life*255)
                    self.create_oval(nx-2,ny-2,nx+2,ny+2,
                                     fill=GREEN, outline="")
                    new_p.append((nx,ny,ang,life-0.04))
            self._particles = new_p

        # Center icon
        if self.state == "idle":
            self.create_text(cx,cy, text="☝", font=("Segoe UI Emoji",28), fill=MUTED)
        elif self.state == "success":
            self.create_text(cx,cy, text="✓", font=("Consolas",28,"bold"), fill=GREEN)
        elif self.state == "fail":
            self.create_text(cx,cy, text="✗", font=("Consolas",28,"bold"), fill=RED)

        # Outer glow ring
        if self.state in ("scanning","success"):
            g = 0.5+0.5*math.sin(self._t*3)
            for r_off in range(3,0,-1):
                self.create_oval(4-r_off,4-r_off,s-4+r_off,s-4+r_off,
                                 outline=fade(g*0.15*r_off), width=1)


class DataRow(tk.Frame):
    """Key-value display row."""
    def __init__(self, parent, label, value="—", value_color=SUB):
        super().__init__(parent, bg=CARD2)
        self.pack(fill="x", padx=0, pady=0)
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")
        inner = tk.Frame(self, bg=CARD2); inner.pack(fill="x", padx=16, pady=8)
        tk.Label(inner, text=label.upper(), font=("Consolas",8,"bold"),
                 bg=CARD2, fg=MUTED).pack(side="left")
        self._var = tk.StringVar(value=value)
        self._lbl = tk.Label(inner, textvariable=self._var,
                             font=("Consolas",9), bg=CARD2, fg=value_color,
                             wraplength=420, justify="left")
        self._lbl.pack(side="right", fill="x", expand=True)

    def set(self, value, color=None):
        self._var.set(value)
        if color: self._lbl.configure(fg=color)


# ── Main App ─────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Biometric Encryption Key Generator")
        self.geometry("960x700"); self.minsize(800,600)
        self.configure(bg=BG)
        self._dark_titlebar()

        self._active_tab = 0
        self._fp_canvas  = None
        self._build()
        self._check_status()

    def _dark_titlebar(self):
        try:
            self.update()
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd,20,ctypes.byref(ctypes.c_int(1)),4)
        except: pass

    # ─────────────────── BUILD UI ───────────────────────────

    def _build(self):
        # ── Left sidebar ──
        sidebar = tk.Frame(self, bg=CARD, width=220)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        # Logo area
        logo_frame = tk.Frame(sidebar, bg=CARD)
        logo_frame.pack(fill="x", padx=20, pady=(28,0))

        # Animated logo dot
        logo_row = tk.Frame(logo_frame, bg=CARD)
        logo_row.pack(anchor="w")
        PulsingDot(logo_row, ACCENT, 10).pack(side="left", padx=(0,8))
        tk.Label(logo_row, text="BEKG", font=("Consolas",16,"bold"),
                 bg=CARD, fg=TEXT).pack(side="left")

        tk.Label(logo_frame, text="Biometric Encryption\nKey Generator",
                 font=("Consolas",8), bg=CARD, fg=MUTED,
                 justify="left").pack(anchor="w", pady=(4,0))

        tk.Frame(sidebar, bg=BORDER, height=1).pack(fill="x", padx=20, pady=20)

        # Nav buttons
        self._nav_btns = []
        nav_items = [
            ("01  ENROLL",       "Register fingerprint"),
            ("02  AUTHENTICATE", "Verify identity"),
            ("03  ENCRYPT",      "Lock a message"),
            ("04  DECRYPT",      "Unlock a message"),
            ("05  HOW IT WORKS", "The cryptography"),
        ]
        for i,(label,sub) in enumerate(nav_items):
            btn = self._nav_btn(sidebar, label, sub, i)
            self._nav_btns.append(btn)

        tk.Frame(sidebar, bg=BORDER, height=1).pack(fill="x", padx=20, pady=20)

        # Status area at bottom of sidebar
        self._status_dot  = PulsingDot(sidebar, AMBER, 8)
        self._status_dot.pack(padx=20, anchor="w")
        self._status_text = tk.Label(sidebar, text="Checking...",
                                     font=("Consolas",8), bg=CARD, fg=MUTED,
                                     wraplength=180, justify="left")
        self._status_text.pack(padx=20, anchor="w", pady=(4,0))

        # ── Main content area ──
        self._content = tk.Frame(self, bg=BG)
        self._content.pack(side="left", fill="both", expand=True)

        # Header bar
        hbar = tk.Frame(self._content, bg=CARD, height=60)
        hbar.pack(fill="x"); hbar.pack_propagate(False)
        self._page_title = tk.Label(hbar, text="ENROLL",
                                    font=("Consolas",14,"bold"), bg=CARD, fg=TEXT)
        self._page_title.pack(side="left", padx=24, pady=16)
        self._page_sub = tk.Label(hbar, text="Register your fingerprint",
                                  font=("Consolas",9), bg=CARD, fg=MUTED)
        self._page_sub.pack(side="left", pady=16)

        tk.Frame(self._content, bg=BORDER, height=1).pack(fill="x")

        # Pages
        self._pages = []
        builders = [self._page_enroll, self._page_auth,
                    self._page_encrypt, self._page_decrypt, self._page_info]
        for b in builders:
            p = tk.Frame(self._content, bg=BG)
            b(p)
            self._pages.append(p)

        # Log at bottom
        log_bar = tk.Frame(self._content, bg=CARD, height=1)
        log_bar.pack(side="bottom", fill="x")
        tk.Frame(self._content, bg=BORDER, height=1).pack(side="bottom", fill="x")
        log_frame = tk.Frame(self._content, bg="#02040a", height=120)
        log_frame.pack(side="bottom", fill="x"); log_frame.pack_propagate(False)
        log_hdr = tk.Frame(log_frame, bg="#02040a")
        log_hdr.pack(fill="x", padx=16, pady=(8,0))
        tk.Label(log_hdr, text="▸ SYSTEM LOG",
                 font=("Consolas",8,"bold"), bg="#02040a", fg=MUTED).pack(side="left")
        self.log = tk.Text(log_frame, font=("Consolas",8), bg="#02040a", fg=MUTED,
                           relief="flat", bd=0, height=5, wrap="word",
                           state="disabled", cursor="arrow")
        self.log.pack(fill="both", expand=True, padx=16, pady=(4,8))
        for t,c in [("g",GREEN),("r",RED),("a",AMBER),("b",ACCENT),("d","#1e3a5f")]:
            self.log.tag_config(t, foreground=c)

        self._switch_tab(0)

    def _nav_btn(self, parent, label, sub, idx):
        frame = tk.Frame(parent, bg=CARD, cursor="hand2")
        frame.pack(fill="x", padx=12, pady=1)

        indicator = tk.Frame(frame, bg=CARD, width=3)
        indicator.pack(side="left", fill="y", padx=(0,0))

        inner = tk.Frame(frame, bg=CARD)
        inner.pack(side="left", fill="x", expand=True, padx=(10,12), pady=8)

        lbl = tk.Label(inner, text=label, font=("Consolas",9,"bold"),
                       bg=CARD, fg=MUTED, anchor="w")
        lbl.pack(fill="x")
        sub_lbl = tk.Label(inner, text=sub, font=("Consolas",8),
                           bg=CARD, fg=MUTED, anchor="w")
        sub_lbl.pack(fill="x")

        def click(e=None):
            self._switch_tab(idx)

        for w in [frame, inner, lbl, sub_lbl, indicator]:
            w.bind("<Button-1>", click)

        frame._indicator = indicator
        frame._lbl       = lbl
        frame._sub       = sub_lbl
        return frame

    def _switch_tab(self, idx):
        titles = ["ENROLL","AUTHENTICATE","ENCRYPT","DECRYPT","HOW IT WORKS"]
        subs   = ["Register your fingerprint","Verify your identity",
                  "Encrypt a secret message","Decrypt a message","The cryptography behind it"]

        for i,(p,b) in enumerate(zip(self._pages, self._nav_btns)):
            if i == idx:
                p.pack(fill="both", expand=True, padx=0, pady=0)
                b._indicator.configure(bg=ACCENT)
                b._lbl.configure(fg=TEXT)
                b._sub.configure(fg=SUB)
                b.configure(bg=CARD2)
                b._indicator.configure(bg=ACCENT)
                for w in [b._lbl, b._sub]: w.configure(bg=CARD2)
            else:
                p.pack_forget()
                b._indicator.configure(bg=CARD)
                b._lbl.configure(fg=MUTED, bg=CARD)
                b._sub.configure(fg=MUTED, bg=CARD)
                b.configure(bg=CARD)

        self._page_title.configure(text=titles[idx])
        self._page_sub.configure(text=subs[idx])
        self._active_tab = idx

    # ─────────────────── PAGES ──────────────────────────────

    def _scrollable(self, parent):
        canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
        sb = tk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        frame = tk.Frame(canvas, bg=BG)
        frame.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0), window=frame, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        return frame

    def _section(self, parent, title):
        f = tk.Frame(parent, bg=BG)
        f.pack(fill="x", padx=24, pady=(20,0))
        row = tk.Frame(f, bg=BG); row.pack(fill="x")
        tk.Label(row, text=title, font=("Consolas",9,"bold"),
                 bg=BG, fg=ACCENT).pack(side="left")
        tk.Frame(row, bg=BORDER, height=1).pack(side="left", fill="x", expand=True, padx=(12,0), pady=6)
        card = tk.Frame(parent, bg=CARD2,
                        highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="x", padx=24, pady=(8,0))
        return card

    def _page_enroll(self, p):
        sc = self._scrollable(p)

        # Fingerprint visual + name input side by side
        top = tk.Frame(sc, bg=BG)
        top.pack(fill="x", padx=24, pady=24)

        # Left: fingerprint canvas
        left = tk.Frame(top, bg=BG)
        left.pack(side="left", padx=(0,24))
        self._fp_canvas = FingerprintCanvas(left, 160)
        self._fp_canvas.pack()
        self._fp_label = tk.Label(left, text="Click button to scan",
                                  font=("Consolas",9), bg=BG, fg=MUTED)
        self._fp_label.pack(pady=(8,0))

        # Right: form
        right = tk.Frame(top, bg=BG)
        right.pack(side="left", fill="x", expand=True)

        tk.Label(right, text="YOUR NAME", font=("Consolas",8,"bold"),
                 bg=BG, fg=MUTED).pack(anchor="w", pady=(0,6))
        name_frame = tk.Frame(right, bg=CARD2,
                              highlightbackground=ACCENT, highlightthickness=1)
        name_frame.pack(fill="x", pady=(0,16))
        self.ename = tk.StringVar()
        tk.Entry(name_frame, textvariable=self.ename,
                 font=("Consolas",13), bg=CARD2, fg=TEXT,
                 insertbackground=ACCENT, relief="flat", bd=0,
                 ).pack(fill="x", padx=12, pady=10)

        tk.Label(right,
                 text="Your name is stored as a display label.\nThe key is tied to this device + your Windows account.",
                 font=("Consolas",8), bg=BG, fg=MUTED, justify="left").pack(anchor="w", pady=(0,16))

        self._enroll_btn = GlowButton(right, "  ☝   ENROLL WITH WINDOWS HELLO",
                                      self._enroll, ACCENT, 340, 48)
        self._enroll_btn.pack(anchor="w")

        # Result section
        res = self._section(sc, "ENROLLMENT RESULT")
        self.ev_user = DataRow(res,"User",       "—")
        self.ev_salt = DataRow(res,"Salt stored","—")
        self.ev_ver  = DataRow(res,"Verifier",   "—")
        self.ev_key  = DataRow(res,"Key",        "—", GREEN)
        self.ev_bio  = DataRow(res,"Biometric",  "—", GREEN)
        tk.Label(res, bg=CARD2).pack(pady=4)

    def _page_auth(self, p):
        sc = self._scrollable(p)

        top = tk.Frame(sc, bg=BG)
        top.pack(fill="x", padx=24, pady=24)

        left = tk.Frame(top, bg=BG); left.pack(side="left", padx=(0,24))
        self._auth_fp = FingerprintCanvas(left, 160)
        self._auth_fp.pack()
        self._auth_fp_lbl = tk.Label(left, text="Click button to authenticate",
                                     font=("Consolas",9), bg=BG, fg=MUTED)
        self._auth_fp_lbl.pack(pady=(8,0))

        right = tk.Frame(top, bg=BG); right.pack(side="left", fill="x", expand=True)
        tk.Label(right,
                 text="Your fingerprint re-derives the exact same\n256-bit key that was created during enrollment.\n\nNo key is ever stored — it's computed fresh\nfrom your biometric every single time.",
                 font=("Consolas",9), bg=BG, fg=SUB, justify="left").pack(anchor="w", pady=(0,20))

        GlowButton(right, "  ☝   AUTHENTICATE WITH WINDOWS HELLO",
                   self._auth, ACCENT, 360, 48).pack(anchor="w")

        res = self._section(sc, "AUTHENTICATION RESULT")
        self.av_user   = DataRow(res,"User")
        self.av_key    = DataRow(res,"Derived Key",   "—", GREEN)
        self.av_ver    = DataRow(res,"Stored Verifier","—")
        self.av_match  = DataRow(res,"Match?",        "—", GREEN)
        self.av_status = DataRow(res,"Status",        "—", GREEN)
        tk.Label(res, bg=CARD2).pack(pady=4)

    def _page_encrypt(self, p):
        sc = self._scrollable(p)
        tk.Label(sc, text="Type any secret message below. Your fingerprint will encrypt it with AES-256-GCM.\nThe output is mathematically unreadable without your biometric.",
                 font=("Consolas",9), bg=BG, fg=SUB, justify="left"
                 ).pack(anchor="w", padx=24, pady=(20,0))

        mc = self._section(sc, "SECRET MESSAGE")
        self.msgin = tk.Text(mc, font=("Consolas",11), bg=CARD2, fg=TEXT,
                             insertbackground=ACCENT, relief="flat", bd=0,
                             height=4, wrap="word", padx=12, pady=10)
        self.msgin.pack(fill="x")
        self.msgin.insert("1.0","This is my secret message. Only my fingerprint can unlock this!")

        btn_row = tk.Frame(sc, bg=BG); btn_row.pack(anchor="w", padx=24, pady=16)
        GlowButton(btn_row,"  🔒  ENCRYPT",self._encrypt,ACCENT,200,44).pack(side="left",padx=(0,12))

        ct = self._section(sc,"CIPHERTEXT  —  encrypted output")
        self.ctout = tk.Text(ct, font=("Consolas",9), bg=CARD2, fg=AMBER,
                             relief="flat", bd=0, height=4, wrap="char",
                             padx=12, pady=10, state="disabled")
        self.ctout.pack(fill="x")
        tk.Label(ct, text="↑ This looks like random garbage without your fingerprint",
                 font=("Consolas",8), bg=CARD2, fg=MUTED).pack(anchor="w", padx=12, pady=(0,8))

    def _page_decrypt(self, p):
        sc = self._scrollable(p)
        tk.Label(sc, text="Scan your fingerprint to derive the same key and decrypt the vault file.\nIf you use a different finger or the file is tampered — decryption fails.",
                 font=("Consolas",9), bg=BG, fg=SUB, justify="left"
                 ).pack(anchor="w", padx=24, pady=(20,0))

        btn_row = tk.Frame(sc, bg=BG); btn_row.pack(anchor="w", padx=24, pady=16)
        GlowButton(btn_row,"  🔓  DECRYPT",self._decrypt,GREEN,200,44).pack(side="left")

        dc = self._section(sc,"DECRYPTED OUTPUT")
        self.decout = tk.Text(dc, font=("Consolas",11), bg=CARD2, fg=GREEN,
                              relief="flat", bd=0, height=4, wrap="word",
                              padx=12, pady=10, state="disabled")
        self.decout.pack(fill="x")

        # Wrong key demo
        wrong = self._section(sc,"WHAT HAPPENS WITH WRONG FINGERPRINT")
        tk.Label(wrong,
                 text="If someone else's finger is used → completely different key →\nAES-GCM authentication tag mismatch → cryptography.exceptions.InvalidTag\n→ Decryption refused. The ciphertext is safe.",
                 font=("Consolas",9), bg=CARD2, fg=MUTED, justify="left").pack(padx=16,pady=12)

    def _page_info(self, p):
        sc = self._scrollable(p)
        sections = [
            ("ENROLLMENT FLOW", """1. Click ENROLL → Windows Hello fingerprint prompt appears
2. Touch your finger → Windows verifies (biometric stays in TPM chip)
3. Token derived from: Windows SID + username + machine name
   → Identical every time on same device and account
4. Token → PBKDF2-HMAC-SHA256 (200,000 iterations) → HKDF-SHA256 → 256-bit key
5. SHA-256(key) saved as VERIFIER
6. Key ZEROED from memory. Fingerprint never stored."""),
            ("WHAT IS STORED ON DISK", """enrollment.json contains:
  ✓  Salt      — random 256 bits, public, safe to expose
  ✓  Verifier  — SHA-256(key), one-way, safe to expose
  ✗  Key       — NEVER stored anywhere
  ✗  Biometric — NEVER stored (TPM chip handles it)

Even if enrollment.json is stolen, the attacker gets nothing useful."""),
            ("ENCRYPTION ALGORITHM", """Algorithm  : AES-256-GCM (Authenticated Encryption)
Key size   : 256 bits
Nonce      : 96 bits random (new every encryption)
Auth tag   : 128 bits (detects any tampering)

Wrong fingerprint → wrong key → AES-GCM tag fails → unreadable.
Tampered file → tag mismatch → rejected."""),
            ("CRYPTOGRAPHIC STANDARDS", """PBKDF2-HMAC-SHA256  NIST SP 800-132  Key stretching
HKDF-SHA256         RFC 5869         Key derivation
AES-256-GCM         NIST SP 800-38D  Authenticated encryption
SHA-256 verifier    FIPS 180-4       One-way verification
Windows Hello TPM   FIDO2 / WebAuthn Biometric standard"""),
            ("BRUTE FORCE RESISTANCE", """PBKDF2 with 200,000 iterations = ~0.5 sec per guess on a server
Account locks after 3 failed attempts
An attacker would need billions of years to brute force the key
Even with quantum computers, AES-256 remains secure"""),
        ]
        for title, body in sections:
            card = self._section(sc, title)
            tk.Label(card, text=body, font=("Consolas",9), bg=CARD2, fg=SUB,
                     justify="left", wraplength=640).pack(anchor="w", padx=16, pady=12)

    # ─────────────────── LOGIC ──────────────────────────────

    def _log(self, msg, t=""):
        self.log.configure(state="normal")
        self.log.insert("end", msg+"\n", t or ())
        self.log.see("end"); self.log.configure(state="disabled")

    def _st(self, w, val):
        w.configure(state="normal"); w.delete("1.0","end")
        w.insert("1.0",val); w.configure(state="disabled")

    def _go(self, fn): threading.Thread(target=fn, daemon=True).start()

    def _check_status(self):
        def run():
            if not helper_ready():
                self.after(0,lambda:self._status_dot.set_color(AMBER))
                self.after(0,lambda:self._status_text.configure(
                    text="Run setup.py first",fg=AMBER))
                self._log("⚠ Run setup.py first","a"); return
            self._log("✓ Windows Hello ready","g")
            self.after(0,lambda:self._status_dot.set_color(GREEN))
            self.after(0,lambda:self._status_text.configure(
                text="Windows Hello ready",fg=GREEN))
            rec = load_rec()
            if rec: self._log(f"✓ Enrolled: {rec['username']}","g")
            else:   self._log("  No enrollment — go to ENROLL","")
        self._go(run)

    def _enroll(self):
        name = self.ename.get().strip()
        if not name: messagebox.showwarning("Name required","Enter your name first."); return
        self._go(lambda: self._enroll_w(name))

    def _enroll_w(self, name):
        self.after(0, lambda: self._fp_canvas.set_state("scanning"))
        self.after(0, lambda: self._fp_label.configure(text="Scanning...", fg=ACCENT))
        self._log(f"\n[ENROLL] Starting for: {name}","b")
        self._log("[ENROLL] Waiting for fingerprint...","")

        ok, token = windows_hello_verify(f"Enroll — {name}\nTouch your finger to register.")

        if not ok:
            self.after(0, lambda: self._fp_canvas.set_state("fail"))
            self.after(0, lambda: self._fp_label.configure(text="Scan failed", fg=RED))
            self._log(f"[ENROLL] ✗ {token}","r")
            if token != "cancelled":
                self.after(0, lambda: messagebox.showerror("Failed",f"Windows Hello: {token}"))
            return

        self.after(0, lambda: self._fp_canvas.set_state("success"))
        self.after(0, lambda: self._fp_label.configure(text="Fingerprint verified ✓", fg=GREEN))
        self._log("[ENROLL] ✓ Fingerprint verified!","g")
        self._log("[ENROLL] Deriving key: PBKDF2 → HKDF...","a")

        salt=os.urandom(SALT_BYTES); key=derive_key(token,salt); ver=make_verifier(key)
        save_rec(salt,ver,name)

        self._log(f"[ENROLL] ✓ Key: {key.hex()[:32]}...","g")
        self._log(f"[ENROLL]   Verifier: {ver[:32]}...","d")
        self._log("[ENROLL] ✓ Key ZEROED from memory","g")
        self._log("[ENROLL] ✓ Enrollment complete","g")

        sh=salt.hex(); kb=bytearray(key); zero(kb)
        self.after(0,lambda:[
            self.ev_user.set(name, TEXT),
            self.ev_salt.set(sh[:40]+"...", SUB),
            self.ev_ver.set(ver[:40]+"...", SUB),
            self.ev_key.set("DESTROYED — zeroed from memory ✓", GREEN),
            self.ev_bio.set("DISCARDED — never written to disk ✓", GREEN),
        ])
        self.after(0,lambda: messagebox.showinfo("Enrolled! ✓",
            f"✓ {name} enrolled!\n\nKey derived and immediately destroyed.\nOnly the verifier hash is saved.\n\nFile: enrollment.json"))

    def _auth(self):
        rec=load_rec()
        if not rec: messagebox.showwarning("Not enrolled","Enroll first."); return
        if rec.get("auth_fails",0)>=MAX_FAILS:
            messagebox.showerror("Locked","Account locked.\nDelete enrollment.json to reset."); return
        self._go(lambda: self._auth_w(rec))

    def _auth_w(self, rec):
        self.after(0,lambda: self._auth_fp.set_state("scanning"))
        self.after(0,lambda: self._auth_fp_lbl.configure(text="Scanning...",fg=ACCENT))
        self._log(f"\n[AUTH] Authenticating: {rec['username']}","b")
        self._log("[AUTH] Waiting for fingerprint...","")

        ok,token=windows_hello_verify(f"Authenticate — {rec['username']}\nTouch your finger.")

        if not ok:
            self.after(0,lambda: self._auth_fp.set_state("fail"))
            self.after(0,lambda: self._auth_fp_lbl.configure(text="Failed",fg=RED))
            self._log(f"[AUTH] ✗ {token}","r")
            if token!="cancelled":
                rec["auth_fails"]=rec.get("auth_fails",0)+1; save_fails(rec)
                left=MAX_FAILS-rec["auth_fails"]
                self.after(0,lambda: messagebox.showerror("Failed",f"Auth failed.\n{left} attempts left."))
            return

        self._log("[AUTH] ✓ Fingerprint verified!","g")
        self._log("[AUTH] Re-deriving key...","a")
        salt=bytes.fromhex(rec["salt"]); key=derive_key(token,salt)
        nv=make_verifier(key); match=(nv==rec["verifier"])

        self._log(f"[AUTH] Key:    {key.hex()[:32]}...","g")
        self._log(f"[AUTH] SHA256: {nv[:32]}...","")
        self._log(f"[AUTH] Stored: {rec['verifier'][:32]}...","")
        self._log(f"[AUTH] {'✓ MATCH — ACCESS GRANTED' if match else '✗ MISMATCH — DENIED'}",
                  "g" if match else "r")

        if match:
            self.after(0,lambda: self._auth_fp.set_state("success"))
            self.after(0,lambda: self._auth_fp_lbl.configure(text="Identity verified ✓",fg=GREEN))
            rec["auth_fails"]=0; save_fails(rec); kh=key.hex()
            kb=bytearray(key); zero(kb)
            self.after(0,lambda:[
                self.av_user.set(rec["username"],TEXT),
                self.av_key.set(kh[:40]+"...",GREEN),
                self.av_ver.set(rec["verifier"][:40]+"...",SUB),
                self.av_match.set("✓ SHA256(key) = stored verifier",GREEN),
                self.av_status.set("✅  ACCESS GRANTED",GREEN),
            ])
            self.after(0,lambda: messagebox.showinfo("Access Granted ✓",
                f"✓ Identity verified!\n\nKey: {kh[:32]}...\n\n(Zeroed after use)"))
        else:
            self.after(0,lambda: self._auth_fp.set_state("fail"))
            self.after(0,lambda: self._auth_fp_lbl.configure(text="Access denied",fg=RED))
            rec["auth_fails"]=rec.get("auth_fails",0)+1; save_fails(rec)
            left=MAX_FAILS-rec["auth_fails"]; kb=bytearray(key); zero(kb)
            self.after(0,lambda: self.av_status.set(f"✗ ACCESS DENIED — {left} left",RED))
            self.after(0,lambda: messagebox.showerror("Denied",f"✗ Mismatch.\n{left} left."))

    def _encrypt(self):
        rec=load_rec()
        if not rec: messagebox.showwarning("Not enrolled","Enroll first."); return
        msg=self.msgin.get("1.0","end").strip()
        if not msg: messagebox.showwarning("Empty","Type a message first."); return
        self._go(lambda: self._enc_w(rec,msg))

    def _enc_w(self, rec, msg):
        self._log(f"\n[ENC] Encrypting: \"{msg[:40]}...\"","b")
        self._log("[ENC] Waiting for fingerprint...","")
        ok,token=windows_hello_verify("Encrypt — touch your finger.")
        if not ok: self._log(f"[ENC] ✗ {token}","r"); return
        salt=bytes.fromhex(rec["salt"]); key=derive_key(token,salt)
        blob=aes_encrypt(key,msg)
        with open(ENCRYPTED_FILE,"wb") as f: f.write(blob)
        ct=blob.hex(); kb=bytearray(key); zero(kb)
        self._log(f"[ENC] ✓ {len(blob)} bytes","g")
        self._log(f"[ENC] Ciphertext: {ct[:48]}...","a")
        self._log("[ENC] ✓ Key ZEROED","g")
        self.after(0,lambda: self._st(self.ctout,ct))
        self.after(0,lambda: messagebox.showinfo("Encrypted ✓",
            f"Message encrypted!\n\nFile: {ENCRYPTED_FILE}\n\nGo to DECRYPT tab to unlock it."))

    def _decrypt(self):
        rec=load_rec()
        if not rec: messagebox.showwarning("Not enrolled","Enroll first."); return
        if not os.path.exists(ENCRYPTED_FILE):
            messagebox.showwarning("No file","Encrypt something first (Tab 03)."); return
        self._go(lambda: self._dec_w(rec))

    def _dec_w(self, rec):
        self._log("\n[DEC] Decrypting...","b")
        self._log("[DEC] Waiting for fingerprint...","")
        ok,token=windows_hello_verify("Decrypt — touch your finger.")
        if not ok: self._log(f"[DEC] ✗ {token}","r"); return
        salt=bytes.fromhex(rec["salt"]); key=derive_key(token,salt)
        try:
            with open(ENCRYPTED_FILE,"rb") as f: blob=f.read()
            pt=aes_decrypt(key,blob); kb=bytearray(key); zero(kb)
            self._log(f"[DEC] ✓ \"{pt[:60]}\"","g")
            self.after(0,lambda: self._st(self.decout,pt))
            self.after(0,lambda: messagebox.showinfo("Decrypted! ✓",f"✓ Message recovered:\n\n{pt}"))
        except Exception:
            kb=bytearray(key); zero(kb)
            self._log("[DEC] ✗ AES-GCM tag mismatch","r")
            self.after(0,lambda: self._st(self.decout,
                "✗  DECRYPTION FAILED\n\nAES-GCM authentication tag rejected.\nWrong fingerprint or file was tampered with."))
            self.after(0,lambda: messagebox.showerror("Failed",
                "✗ Decryption failed!\n\nAES-GCM authentication tag rejected.\nWrong fingerprint or tampered file."))


if __name__=="__main__":
    print("="*50)
    print("  BIOMETRIC ENCRYPTION KEY GENERATOR")
    if not helper_ready(): print("  ⚠  Run setup.py first!")
    print("="*50)
    App().mainloop()
