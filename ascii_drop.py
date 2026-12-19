import os
import urllib.parse
import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageDraw, ImageFont, ImageOps

# ---------- settings ----------
RAMP = " .:-=+*#%@"          # darkest -> brightest, 10 equal brightness steps
COLS_NORMAL = 120            # columns for green mode
COLS_COLOR = 150             # columns for full-color mode
TARGET_WIDTH = 1800          # output PNG width in pixels
PAD = 24

LOW_PERCENT = 1.0            # darkest 1% of the picture = black point  (higher = emptier darks)
HIGH_PERCENT = 98.0          # brightest 2% of the picture = white point (lower = more @)
LINE_RATIO = 1.6             # line height / character width. Lower = tighter lines

COLOR_GAIN = 1.25            # full-color brightening: new = old * GAIN + LIFT
COLOR_LIFT = 18

GREEN = (40, 200, 80)        # green-mode text color (was 51,255,102 - lower numbers = softer on the eyes)

WATERMARK = "R.G."           # hidden corner mark, bottom right. Set to "" to turn it off
WATERMARK_LEVEL = 46         # 0-255 brightness of the mark. Higher = easier to spot

BG_COLOR = "#000000"
FG_COLOR = "#28c850"         # GUI text green (matches GREEN)
ERR_COLOR = "#ff4d4d"

MODES = {
    "green": "Green (classic)",
    "color": "Full color",
}


# ---------- font helpers ----------
def find_font_path():
    """Prefer JetBrains Mono Bold, else DejaVu Sans Mono Bold."""
    try:
        import subprocess
        out = subprocess.run(
            ["fc-match", "-f", "%{family}|%{file}", "JetBrains Mono:bold"],
            capture_output=True, text=True, timeout=3,
        ).stdout.strip()
        if "|" in out:
            family, path = out.split("|", 1)
            if "jetbrains" in family.lower() and os.path.isfile(path):
                return path
    except Exception:
        pass
    candidates = [
        "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ]
    try:
        import subprocess
        out = subprocess.run(["fc-match", "-f", "%{file}", "monospace:bold"],
                             capture_output=True, text=True, timeout=3).stdout.strip()
        if out:
            candidates.append(out)
    except Exception:
        pass
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def load_mono_font(size):
    path = find_font_path()
    if path:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()


def measure_font(font):
    char_w = max(1, int(round(font.getlength("M"))))
    ascent, descent = font.getmetrics()
    return char_w, max(1, ascent + descent)


def pick_font_size(cols):
    best = 8
    for size in range(8, 60):
        char_w, _ = measure_font(load_mono_font(size))
        if char_w * cols + PAD * 2 <= TARGET_WIDTH:
            best = size
        else:
            break
    return best


# ---------- image helpers ----------
def normalize_path(raw):
    path = raw.strip()
    if path.startswith("file://"):
        path = urllib.parse.unquote(path[7:])
    return path.strip("'\"")


def load_rgb(filepath):
    src = Image.open(filepath)
    src = ImageOps.exif_transpose(src)
    if src.mode in ("RGBA", "LA", "P"):
        src = src.convert("RGBA")
        bg = Image.new("RGBA", src.size, (0, 0, 0, 255))
        bg.alpha_composite(src)
        src = bg
    return src.convert("RGB")


def levels_from_image(rgb):
    """Black point / white point from the whole picture's brightness (auto levels)."""
    hist = rgb.convert("L").histogram()
    total = sum(hist)

    def percentile(p):
        target = total * p / 100.0
        acc = 0
        for v, n in enumerate(hist):
            acc += n
            if acc >= target:
                return v
        return 255

    lo = percentile(LOW_PERCENT)
    hi = percentile(HIGH_PERCENT)
    if hi - lo < 20:
        hi = min(255, lo + 20)
    return lo, hi


def convert_cells(rgb, cols, rows):
    """Returns (list of ramp index per cell, small RGB image)."""
    lo, hi = levels_from_image(rgb)
    small = rgb.resize((cols, rows), Image.Resampling.BOX)
    lum = list(small.convert("L").getdata())      # 0.299 R + 0.587 G + 0.114 B
    last = len(RAMP) - 1
    idx = []
    for v in lum:
        t = (v - lo) / float(hi - lo)
        t = max(0.0, min(1.0, t))
        idx.append(min(last, int(t * len(RAMP))))
    return idx, small


def brighten(c):
    return min(255, int(c * COLOR_GAIN + COLOR_LIFT))


# ---------- main conversion ----------
def make_ascii_image(filepath, mode="green", cols=None):
    filepath = normalize_path(filepath)
    if not os.path.isfile(filepath):
        return None
    try:
        rgb = load_rgb(filepath)
    except OSError:
        return None

    if cols is None:
        cols = COLS_COLOR if mode == "color" else COLS_NORMAL
    orig_w, orig_h = rgb.size
    if orig_w <= 0 or orig_h <= 0:
        return None

    size = pick_font_size(cols)
    font = load_mono_font(size)
    char_w, char_h = measure_font(font)
    pitch = max(1, int(round(char_w * LINE_RATIO)))

    rows = max(1, int(round((orig_h / orig_w) * cols * (char_w / pitch))))
    out_w = char_w * cols + PAD * 2
    out_h = pitch * rows + max(0, char_h - pitch) + PAD * 2

    idx, small = convert_cells(rgb, cols, rows)
    cpx = small.load()
    out = Image.new("RGB", (out_w, out_h), (0, 0, 0))
    draw = ImageDraw.Draw(out)

    for r in range(rows):
        y = PAD + r * pitch
        for c in range(cols):
            ch = RAMP[idx[r * cols + c]]
            if ch == " ":
                continue
            x = PAD + c * char_w
            if mode == "color":
                R, G, B = cpx[c, r]
                fill = (brighten(R), brighten(G), brighten(B))
            else:
                fill = GREEN
            draw.text((x, y), ch, fill=fill, font=font)

    if WATERMARK:
        wm_font = load_mono_font(max(10, size // 2))
        wm_w = int(wm_font.getlength(WATERMARK))
        wm_h = sum(wm_font.getmetrics())
        lv = WATERMARK_LEVEL
        draw.text((out_w - PAD // 2 - wm_w, out_h - PAD // 2 - wm_h), WATERMARK,
                  fill=(lv, lv, lv), font=wm_font)

    base = os.path.splitext(os.path.basename(filepath))[0]
    desktop = os.path.expanduser("~/Desktop")
    os.makedirs(desktop, exist_ok=True)
    out_path = os.path.join(desktop, f"{base}_ascii_{mode}.png")
    out.save(out_path)
    return out_path


# ---------- GUI ----------
def run_gui():
    root = tk.Tk()
    root.title("ASCII Auto")
    root.geometry("320x260")
    root.configure(bg=BG_COLOR)

    state = {"last": None}
    mode_var = tk.StringVar(value="color")
    cols_var = tk.IntVar(value=COLS_COLOR)

    label = tk.Label(
        root,
        text="Click to pick photo\nor Ctrl+V copied file",
        bg=BG_COLOR, fg=FG_COLOR,
        font=("Sans", 11, "bold"), cursor="hand2",
    )

    def process(path):
        path = normalize_path(path)
        state["last"] = path
        label.config(text="Working...", fg=FG_COLOR)
        root.update_idletasks()
        try:
            res = make_ascii_image(path, mode_var.get(), int(cols_var.get()))
        except Exception as e:
            res = None
            print("Error:", e)
        if res:
            label.config(
                text=f"Saved to Desktop!\n{os.path.basename(res)}\n\nClick or Ctrl+V for another",
                fg=FG_COLOR,
            )
        else:
            label.config(text="Invalid image.\nClick or Ctrl+V to try again", fg=ERR_COLOR)

    def on_click(event):
        path = filedialog.askopenfilename(
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.gif")]
        )
        if path:
            process(path)

    def on_paste(event):
        try:
            process(root.clipboard_get().splitlines()[0])
        except Exception:
            pass

    def redo(*_):
        if state["last"]:
            process(state["last"])

    def on_mode():
        cols_var.set(COLS_COLOR if mode_var.get() == "color" else COLS_NORMAL)
        redo()

    opts = tk.Frame(root, bg=BG_COLOR)
    opts.pack(fill="x", padx=10, pady=(8, 0))
    for key, text in MODES.items():
        tk.Radiobutton(
            opts, text=text, value=key, variable=mode_var, command=on_mode,
            bg=BG_COLOR, fg=FG_COLOR, selectcolor=BG_COLOR,
            activebackground=BG_COLOR, activeforeground=FG_COLOR,
            highlightthickness=0, anchor="w",
        ).pack(fill="x")

    row = tk.Frame(root, bg=BG_COLOR)
    row.pack(fill="x", padx=10, pady=4)
    tk.Label(row, text="Columns:", bg=BG_COLOR, fg=FG_COLOR).pack(side="left")
    spin = tk.Spinbox(row, from_=40, to=300, increment=10, width=5,
                      textvariable=cols_var, command=redo)
    spin.pack(side="left", padx=6)
    spin.bind("<Return>", redo)

    label.pack(expand=True, fill="both", padx=10, pady=10)
    label.bind("<Button-1>", on_click)
    root.bind("<Control-v>", on_paste)
    root.mainloop()


if __name__ == "__main__":
    run_gui()
