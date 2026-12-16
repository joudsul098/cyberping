"""
CyberPing - makes Windows get out of the way so games feel faster.

Two pages of settings, every one explained in plain language, with a line
saying whether it suits a weak PC, a strong PC or a laptop. Nothing is
changed before its old value is saved, and one button puts it all back.
"""

import queue
import sys
import threading
import time
import tkinter as tk

try:
    import customtkinter as ctk
except ImportError:
    print("customtkinter is missing. Run:  pip install -r requirements.txt")
    sys.exit(1)

import os

import boost
import hardware
import i18n
import nic
import reset_to_windows
import restore
import shortcuts
import tweaks
import updates

APP_VERSION = tweaks.APP_VERSION

# ---------------------------------------------------------------- palette
BG = "#090c12"
SIDEBAR = "#0c1018"
PANEL = "#10151f"
CARD = "#141a26"
CARD_HOVER = "#1a2130"
BORDER = "#1f2733"
ACCENT = "#17c3e6"
ACCENT_DARK = "#0f9fbd"
GOOD = "#2ee6a8"
WARN = "#ffb62e"
BAD = "#ff4d6a"
TEXT = "#eaeff9"
MUTED = "#97a3bd"
FAINT = "#6b7793"

UI = "Segoe UI"
MONO = "Consolas"

F_LOGO = (UI, 28, "bold")
F_TITLE = (UI, 25, "bold")
F_NAV = (UI, 17)
F_H = (UI, 18, "bold")
F_BODY = (UI, 16)
F_SMALL = (UI, 14)
F_TINY = (UI, 13)
F_BTN = (UI, 17, "bold")
F_BTN_S = (UI, 15)
F_LOG = (MONO, 13)

FIT_WORD_KEY = {tweaks.OK: "fit_ok", tweaks.WARN: "fit_warn", tweaks.NO: "fit_no"}
FIT_COLOURS = {tweaks.OK: GOOD, tweaks.WARN: WARN, tweaks.NO: BAD}
FIT_NAME_KEY = {"weak": "fit_weak", "strong": "fit_strong", "laptop": "fit_laptop"}

ctk.set_appearance_mode("dark")


def wrap_px(pixels, font_px):
    """Tk cannot wrap Arabic properly, so i18n wraps it by character count.
    This turns the pixel width a label would have had into a rough count."""
    return max(16, int(pixels / (font_px * 0.60)))


def tk_wrap(pixels):
    """Tk's own wraplength: off when i18n has already laid the text out."""
    return 0 if i18n.shaping_active() else pixels


WHEEL_STEP_PX = 110          # how far one notch of the wheel moves the list


def bind_mousewheel(widget, canvas):
    """Make the wheel scroll the list wherever the pointer happens to be.

    Two things are wrong with the default. CTkScrollableFrame only binds the
    wheel to itself, so once the pointer is over a card - which is most of
    the window - nothing happens. And a canvas "unit" is a handful of
    pixels, so even when it does work the list crawls. Scrolling is done by
    a fixed pixel distance instead, which is what every other app does.
    """
    def scroll(direction):
        try:
            region = canvas.cget("scrollregion").split()
            total = float(region[3]) if len(region) == 4 else 0.0
        except (ValueError, IndexError):
            total = 0.0
        if total <= 0:
            return
        first, last = canvas.yview()
        visible = last - first
        step = WHEEL_STEP_PX / total
        target = first + direction * step
        limit = max(0.0, 1.0 - visible)
        if target >= limit - 0.001:
            canvas.yview_moveto(1.0)      # Tk clamps: lands exactly at the end
        elif target <= 0.0:
            canvas.yview_moveto(0.0)
        else:
            canvas.yview_moveto(target)

    def on_wheel(event):
        if event.delta:
            scroll(-1 if event.delta > 0 else 1)
        return "break"

    def up(_event):
        scroll(-1)
        return "break"

    def down(_event):
        scroll(1)
        return "break"

    stack = [widget]
    while stack:
        current = stack.pop()
        try:
            current.bind("<MouseWheel>", on_wheel, add="+")
            current.bind("<Button-4>", up, add="+")       # X11 wheel up
            current.bind("<Button-5>", down, add="+")     # X11 wheel down
        except Exception:
            pass
        stack.extend(current.winfo_children())


def resource_path(name):
    """Works both from source and from inside the built .exe."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def load_logo(size=30):
    try:
        from PIL import Image
        path = resource_path("cyberping.ico")
        if not os.path.exists(path):
            return None
        return ctk.CTkImage(Image.open(path), size=(size, size))
    except Exception:
        return None


# Which settings sit under which heading. Grouping turns one long scroll
# into something a person can actually navigate.
SECTIONS = {
    "network": [
        ("sec_windows", lambda: [i["id"] for i in tweaks.TWEAKS]),
        ("sec_nic", lambda: [i["id"] for i in nic.ALL_ITEMS]),
    ],
    "system": [
        ("sec_perf", lambda: ["gamedvr", "telemetry", "bgapps", "sysmain",
                              "hags", "powerthrottle", "powerplan",
                              "ultimate"]),
        ("sec_input", lambda: ["mouseaccel", "keyboard"]),
        ("sec_look", lambda: ["visualfx", "tips"]),
    ],
}


def applicable_columns(device, hw):
    """Which of the three labels actually apply to this machine.

    Weak/strong and laptop are two different questions - a laptop can be
    weak or strong - so more than one column can apply at once. A weak
    laptop is judged by both, and the stricter one wins.

    This also fixes a real bug: the switch stores "desktop", the labels are
    keyed "weak"/"strong"/"laptop", so a plain lookup never matched on a
    desktop and every warning was ignored there.
    """
    hw = hw or {}
    columns = []
    tier = hw.get("tier") if hw.get("ok") else None
    if tier in ("weak", "strong"):
        columns.append(tier)
    else:
        # Hardware unreadable: assume the weaker case rather than the safer
        # looking one.
        columns.append("weak")
    if device == "laptop" or hw.get("laptop"):
        columns.append("laptop")
    return columns


def recommended_for(item, device, hw=None):
    """Is this item ticked by default on this machine?

    Three items are decided by the hardware itself - SysMain on a hard
    drive, GPU scheduling on an old card, interrupt moderation on a weak
    processor. For the rest, every label that applies has to read "fine".
    """
    if item.get("default_off"):
        return False
    if hw:
        verdict = hardware.suits(item["id"], hw)
        if verdict is not None:
            return verdict
    fit = item.get("fit", {})
    return all(fit.get(column, tweaks.OK) == tweaks.OK
               for column in applicable_columns(device, hw))


# ==========================================================================

class SettingCard(ctk.CTkFrame):
    """One optimization as a card: the setting's real name, what it does in
    plain words, and who it suits."""

    WRAP = 360          # pixels of text per card in the two-column grid

    def __init__(self, master, item, variable, rtl):
        super().__init__(master, fg_color=CARD, corner_radius=18,
                         border_width=1, border_color=BORDER)
        self.columnconfigure(0, weight=1)
        side = "e" if rtl else "w"
        justify = "right" if rtl else "left"
        pad = (18, 48) if rtl else (48, 18)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(17, 0))
        ctk.CTkCheckBox(
            head, text=i18n.pick(item["name"]), variable=variable,
            text_color=TEXT, font=F_H, fg_color=ACCENT,
            hover_color=ACCENT_DARK, checkmark_color=BG,
            border_color="#2c3850", border_width=2,
            checkbox_width=22, checkbox_height=22
        ).pack(anchor=side)

        ctk.CTkLabel(self, text=i18n.pick(item["why"], wrap_px(self.WRAP, 15)),
                     text_color=MUTED, font=F_BODY, justify=justify,
                     wraplength=tk_wrap(self.WRAP)).grid(
            row=1, column=0, sticky=side, padx=pad, pady=(9, 0))

        # One line per machine type. A row of three pills does not fit the
        # card, and stacking them keeps the verdicts aligned under each
        # other, which is what makes them readable at a glance.
        badges = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=12)
        badges.grid(row=2, column=0, sticky="ew", padx=pad, pady=(14, 0))
        fit = item.get("fit", {})
        pack_side = "right" if rtl else "left"
        for key in ("weak", "strong", "laptop"):
            state = fit.get(key, tweaks.OK)
            line = ctk.CTkFrame(badges, fg_color="transparent", height=24)
            line.pack(fill="x", padx=12, pady=4)
            ctk.CTkLabel(line, text="●", text_color=FIT_COLOURS[state],
                         font=(UI, 10), width=14).pack(side=pack_side)
            ctk.CTkLabel(line, text=i18n.t(FIT_NAME_KEY[key]),
                         text_color=MUTED, font=(UI, 13), width=86,
                         anchor="e" if rtl else "w").pack(side=pack_side,
                                                          padx=(6, 0))
            ctk.CTkLabel(line, text=i18n.t(FIT_WORD_KEY[state]),
                         text_color=FIT_COLOURS[state],
                         font=(UI, 14, "bold"),
                         anchor="e" if rtl else "w").pack(side=pack_side,
                                                          padx=(10, 0))

        note = item.get("note")
        if note:
            ctk.CTkLabel(self,
                         text=i18n.pick(note, wrap_px(self.WRAP, 13)),
                         text_color=FAINT, font=F_SMALL, justify=justify,
                         wraplength=tk_wrap(self.WRAP)).grid(
                row=3, column=0, sticky=side, padx=pad, pady=(10, 18))
        else:
            ctk.CTkFrame(self, fg_color="transparent", height=18).grid(
                row=3, column=0)


class ConfirmDialog(ctk.CTkToplevel):
    """A yes/no window with room for a real explanation, not one line."""

    def __init__(self, master, title_key, body_key, ok_key, cancel_key):
        super().__init__(master, fg_color=BG)
        self.title(i18n.t(title_key))
        self.geometry("660x520")
        self.resizable(False, False)
        self.answer = False
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._no)
        side = "e" if i18n.is_arabic() else "w"

        ctk.CTkLabel(self, text=i18n.t(title_key), text_color=TEXT,
                     font=F_TITLE).pack(anchor=side, padx=30, pady=(28, 10))
        box = ctk.CTkTextbox(self, fg_color=PANEL, text_color=MUTED,
                             font=F_BODY, corner_radius=16, wrap="word")
        box.pack(fill="both", expand=True, padx=30, pady=(0, 18))
        box.insert("1.0", i18n.t(body_key, wrap_px(580, 16)))
        box.configure(state="disabled")

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=30, pady=(0, 26))
        ctk.CTkButton(row, text=i18n.t(ok_key), command=self._yes, height=46,
                      width=230, fg_color=ACCENT, hover_color=ACCENT_DARK,
                      text_color=BG, font=F_BTN, corner_radius=14).pack(side="left")
        ctk.CTkButton(row, text=i18n.t(cancel_key), command=self._no, height=46,
                      width=130, fg_color=CARD, hover_color=CARD_HOVER,
                      text_color=TEXT, font=F_BTN_S,
                      corner_radius=14).pack(side="left", padx=12)
        self.after(120, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus_force()
        except Exception:
            pass

    def _yes(self):
        self.answer = True
        self.grab_release()
        self.destroy()

    def _no(self):
        self.answer = False
        self.grab_release()
        self.destroy()


# ==========================================================================

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self._fit_to_screen()
        self.configure(fg_color=BG)

        self.prefs = tweaks.load_prefs()
        i18n.set_lang(self.prefs.get("__lang", "ar"))
        self.title(f"CyberPing {APP_VERSION}")
        self._set_window_icon()

        self.device = self.prefs.get("__device", "desktop")
        self.hw = {"ok": False}
        self.first_run = "__device" not in self.prefs
        self.busy = False
        self.page = "network"

        # One source of truth for the tick boxes, so the whole interface can
        # be rebuilt in the other language without losing what was selected.
        self.selected = {}
        for item in self._all_items():
            self.selected[item["id"]] = bool(
                self.prefs.get(item["id"], recommended_for(item, self.device, self.hw)))

        self.vars = {}
        self._ui_queue = queue.Queue()
        self._log_lines = []

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        self._build()
        self._drain_ui()
        if not tweaks.is_admin():
            self.log(i18n.t("log_no_admin"))
        threading.Thread(target=self._detect_hardware, daemon=True).start()
        self._make_shortcuts()
        updates.check_async(APP_VERSION,
                            lambda found: self.ui(lambda: self._update_found(found)))

    # ---------------------------------------------------------- updates
    def _update_found(self, found):
        """A newer build exists. Offer the download page; never fetch it."""
        if not found:
            return
        version, link, _notes = found
        self._update_link = link
        self.update_lbl.configure(text=i18n.t("update_ready", v=version))
        self.update_bar.grid(row=1, column=0, sticky="ew", padx=28,
                             pady=(0, 10))

    def _open_update(self):
        link = getattr(self, "_update_link", "")
        if updates.open_page(link):
            self.update_bar.grid_remove()

    # --------------------------------------------------------- hardware
    def _detect_hardware(self):
        """Reading hardware talks to WMI, which can take a second or two, so
        it happens on a background thread and the interface catches up."""
        info = hardware.detect()
        self.ui(lambda: self._hardware_ready(info))

    def _hardware_ready(self, info):
        self.hw = info
        if not info.get("ok"):
            self.hw_lbl.configure(text=i18n.t("log_hw_fail"))
            self.log(i18n.t("log_hw_fail"))
            return
        line = hardware.summary(info, arabic=i18n.is_arabic())
        self.hw_lbl.configure(text=line)
        self.log(i18n.t("log_hw", summary=line))

        self.device = "laptop" if info["laptop"] else "desktop"
        self.device_switch.set(i18n.t("laptop" if info["laptop"]
                                      else "desktop"))
        # Only choose for the user the first time. After that their own
        # ticks are theirs to keep.
        if self.first_run:
            self._select_recommended(self._all_items())
            self.log(i18n.t("log_hw_picked"))
        self._save_prefs()
        self._update_count()

    def _fit_to_screen(self):
        """Size the window to the screen it is actually on.

        A 1366x768 laptop is still common, and a fixed 1220x900 window puts
        the buttons and the log below the bottom edge of such a screen.
        """
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        # On a display set to 125% or 150%, customtkinter multiplies the
        # size asked for here, so the screen has to be measured in the same
        # units or the window ends up larger than the screen.
        try:
            scale = ctk.ScalingTracker.get_window_scaling(self) or 1.0
        except Exception:
            scale = 1.0
        sw, sh = sw / scale, sh / scale
        width = int(max(760, min(1220, sw - 80)))
        height = int(max(500, min(900, sh - 120)))
        x = int(max(0, (sw - width) // 2))
        y = int(max(0, (sh - height) // 3))
        self._win_w = width
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.minsize(int(min(760, sw - 40)), int(min(500, sh - 60)))

    def _set_window_icon(self):
        """Without this the title bar and the taskbar show Tk's default
        feather, not the app's own icon."""
        try:
            path = resource_path("cyberping.ico")
            if os.path.exists(path):
                self.iconbitmap(path)
                self.after(250, lambda: self.iconbitmap(path))
        except Exception:
            pass

    # ------------------------------------------------------------- build
    @staticmethod
    def _all_items():
        return tweaks.TWEAKS + nic.ALL_ITEMS + boost.ITEMS

    def _page_items(self, key):
        return tweaks.TWEAKS + nic.ALL_ITEMS if key == "network" else boost.ITEMS

    def _build(self):
        self.nav_buttons = {}
        self.vars = {}
        self._build_sidebar()
        self._build_main()
        self.show_page(self.page)
        self._show_applied_state()

    def _rebuild(self):
        """Tear the interface down and build it again in the other language."""
        for child in self.winfo_children():
            if isinstance(child, ctk.CTkToplevel):
                continue
            child.destroy()
        self._build()
        if self.hw.get("ok"):
            self.hw_lbl.configure(
                text=hardware.summary(self.hw, arabic=i18n.is_arabic()))
        for line in self._log_lines[-40:]:
            self.log_box.insert("end", line + "\n")
        self.log_box.see("end")

    def _build_sidebar(self):
        bar = ctk.CTkFrame(self, fg_color=SIDEBAR, corner_radius=0, width=252)
        bar.grid(row=0, column=0, sticky="nsw")
        bar.grid_propagate(False)
        bar.columnconfigure(0, weight=1)
        bar.rowconfigure(3, weight=1)

        logo = ctk.CTkFrame(bar, fg_color="transparent")
        logo.grid(row=0, column=0, sticky="w", padx=24, pady=(26, 2))
        image = load_logo(30)
        if image is not None:
            ctk.CTkLabel(logo, image=image, text="").pack(side="left",
                                                          padx=(0, 10))
        ctk.CTkLabel(logo, text="CYBER", text_color=TEXT,
                     font=F_LOGO).pack(side="left")
        ctk.CTkLabel(logo, text="PING", text_color=ACCENT,
                     font=F_LOGO).pack(side="left")
        ctk.CTkLabel(bar, text=f"v{APP_VERSION}", text_color=FAINT,
                     font=F_TINY).grid(row=1, column=0, sticky="w",
                                       padx=(66 if image is not None else 26),
                                       pady=(0, 26))

        nav = ctk.CTkFrame(bar, fg_color="transparent")
        nav.grid(row=2, column=0, sticky="new", padx=14)
        for key, label_key in (("network", "nav_network"),
                               ("system", "nav_system")):
            row = ctk.CTkFrame(nav, fg_color="transparent", height=48)
            row.pack(fill="x", pady=3)
            # a thin accent bar marks the page you are on
            mark = ctk.CTkFrame(row, fg_color="transparent", width=3,
                                height=26, corner_radius=2)
            mark.pack(side="left", padx=(0, 7), pady=11)
            btn = ctk.CTkButton(
                row, text="  " + i18n.t(label_key), anchor="w", height=48,
                corner_radius=9, fg_color="transparent", hover_color=CARD,
                text_color=MUTED, font=F_NAV,
                command=lambda k=key: self.show_page(k))
            btn.pack(side="left", fill="x", expand=True)
            self.nav_buttons[key] = (btn, mark)

        foot = ctk.CTkFrame(bar, fg_color="transparent")
        foot.grid(row=4, column=0, sticky="sw", padx=26, pady=(0, 24))
        admin = tweaks.is_admin()
        dot = ctk.CTkFrame(foot, fg_color="transparent")
        dot.pack(anchor="w")
        ctk.CTkLabel(dot, text="●", text_color=GOOD if admin else WARN,
                     font=(UI, 10)).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(dot, text=i18n.t("admin_yes" if admin else "admin_no"),
                     text_color=MUTED, font=F_TINY).pack(side="left")
        ctk.CTkLabel(foot, text=i18n.t("reversible"), text_color=FAINT,
                     font=F_TINY).pack(anchor="w", pady=(6, 0))

    def _build_main(self):
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)
        rtl = i18n.is_arabic()
        side = "e" if rtl else "w"

        # ---- header -----------------------------------------------
        head = ctk.CTkFrame(main, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=28, pady=(22, 14))
        head.columnconfigure(0, weight=1)

        titles = ctk.CTkFrame(head, fg_color="transparent")
        titles.grid(row=0, column=0, sticky="w")
        self.page_title = ctk.CTkLabel(titles, text="", text_color=TEXT,
                                       font=F_TITLE)
        self.page_title.pack(anchor="w")
        self.hw_lbl = ctk.CTkLabel(titles, text=i18n.t("hw_checking"),
                                   text_color=MUTED, font=F_TINY)
        self.hw_lbl.pack(anchor="w", pady=(3, 0))
        ctk.CTkLabel(titles, text=i18n.t("persist", wrap_px(700, 13)),
                     text_color=FAINT, font=F_TINY,
                     justify="right" if rtl else "left",
                     wraplength=tk_wrap(700)).pack(anchor="w", pady=(2, 0))

        # the two switches sit inside one rounded strip so the top stays tidy
        narrow = getattr(self, "_win_w", 1220) < 1060
        controls = ctk.CTkFrame(head, fg_color=PANEL, corner_radius=19,
                                border_width=1, border_color=BORDER)
        if narrow:
            # Side by side they would squeeze the title and the hardware
            # line off the edge, so they go on their own row.
            controls.grid(row=2, column=0, columnspan=2, sticky=side,
                          pady=(12, 0))
        else:
            controls.grid(row=0, column=1, sticky="ne")
        inner = ctk.CTkFrame(controls, fg_color="transparent")
        inner.pack(padx=7, pady=7)

        seg = dict(font=F_SMALL, height=30, fg_color=CARD,
                   selected_color=ACCENT, selected_hover_color=ACCENT_DARK,
                   unselected_color=CARD, unselected_hover_color=CARD_HOVER,
                   text_color=TEXT, corner_radius=14)
        self.lang_switch = ctk.CTkSegmentedButton(
            inner, values=["عربي", "English"], command=self._lang_changed,
            **seg)
        self.lang_switch.set("عربي" if rtl else "English")
        self.lang_switch.pack(side="left")

        ctk.CTkFrame(inner, fg_color=BORDER, width=1, height=24).pack(
            side="left", padx=10)

        self.device_switch = ctk.CTkSegmentedButton(
            inner, values=[i18n.t("desktop"), i18n.t("laptop")],
            command=self._device_changed, **seg)
        self.device_switch.set(i18n.t("laptop" if self.device == "laptop"
                                      else "desktop"))
        self.device_switch.pack(side="left")

        ctk.CTkFrame(inner, fg_color=BORDER, width=1, height=24).pack(
            side="left", padx=10)

        self.state_lbl = ctk.CTkLabel(inner, text=i18n.t("state_none"),
                                      text_color=MUTED, font=F_SMALL,
                                      fg_color=CARD, corner_radius=14,
                                      height=30, width=150)
        self.state_lbl.pack(side="left")

        # ---- pages -------------------------------------------------
        # Shown only when a newer build exists; takes no space otherwise.
        self.update_bar = ctk.CTkFrame(main, fg_color="#10251f",
                                       corner_radius=14, border_width=1,
                                       border_color=GOOD)
        self.update_lbl = ctk.CTkLabel(self.update_bar, text="",
                                       text_color=GOOD, font=F_SMALL)
        self.update_lbl.pack(side="left", padx=(16, 12), pady=10)
        self.update_btn = ctk.CTkButton(
            self.update_bar, text=i18n.t("update_get"), width=110, height=30,
            fg_color=GOOD, hover_color="#24c48f", text_color="#07130f",
            font=F_SMALL, corner_radius=12, command=self._open_update)
        self.update_btn.pack(side="left", pady=10)
        ctk.CTkButton(self.update_bar, text=i18n.t("update_later"), width=80,
                      height=30, fg_color="transparent",
                      hover_color=CARD_HOVER, text_color=MUTED, font=F_SMALL,
                      corner_radius=12,
                      command=self.update_bar.grid_remove).pack(
            side="left", padx=10, pady=10)

        holder = ctk.CTkFrame(main, fg_color="transparent")
        holder.grid(row=2, column=0, sticky="nsew", padx=28)
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)
        self.pages = {
            "network": self._page_settings(holder, "network"),
            "system": self._page_settings(holder, "system"),
        }

        # ---- action bar --------------------------------------------
        actions = ctk.CTkFrame(main, fg_color=PANEL, corner_radius=20,
                               border_width=1, border_color="#28344a")
        actions.grid(row=3, column=0, sticky="ew", padx=28, pady=(16, 8))
        row = ctk.CTkFrame(actions, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=16)

        self.boost_btn = ctk.CTkButton(
            row, text=i18n.t("btn_boost"), command=self.on_boost, width=230,
            height=56, fg_color=ACCENT, hover_color=ACCENT_DARK,
            text_color=BG, font=(UI, 19, "bold"), corner_radius=16)
        self.boost_btn.pack(side="left")

        self.count_lbl = ctk.CTkLabel(row, text="", text_color=MUTED,
                                      font=F_BODY)
        self.count_lbl.pack(side="left", padx=18)

        self.restore_btn = ctk.CTkButton(
            row, text=i18n.t("btn_restore"), command=self.on_restore,
            width=250, height=48, fg_color="transparent",
            hover_color=CARD_HOVER, text_color=MUTED, font=F_BTN_S,
            border_width=1, border_color=BORDER, corner_radius=16)
        self.restore_btn.pack(side="right")

        self.log_box = ctk.CTkTextbox(main, height=96, fg_color=PANEL,
                                      text_color=FAINT, font=F_LOG,
                                      corner_radius=16, border_width=1,
                                      border_color=BORDER)
        self.log_box.grid(row=4, column=0, sticky="ew", padx=28, pady=(0, 20))
        self._update_count()

    def _page_settings(self, parent, key):
        """Settings as a grid of cards: two columns when there is room for
        them, one when the window is narrow enough that two would squeeze
        the text."""
        rtl = i18n.is_arabic()
        side = "e" if rtl else "w"
        by_id = {i["id"]: i for i in self._all_items()}

        page = ctk.CTkFrame(parent, fg_color="transparent")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)

        tools = ctk.CTkFrame(page, fg_color="transparent")
        tools.grid(row=0, column=0, sticky=side, pady=(0, 12))
        page_items = self._page_items(key)
        for label_key, cmd, primary in (
            ("btn_recommended",
             lambda: self._select_recommended(page_items, True), True),
            ("btn_all", lambda: self._set_all(page_items, True), False),
            ("btn_none", lambda: self._set_all(page_items, False), False),
        ):
            ctk.CTkButton(
                tools, text=i18n.t(label_key), command=cmd, height=36,
                width=180, fg_color=CARD if primary else "transparent",
                hover_color=CARD_HOVER,
                text_color=TEXT if primary else MUTED, font=F_SMALL,
                border_width=1,
                border_color=ACCENT_DARK if primary else BORDER,
                corner_radius=14).pack(side="left", padx=(0, 10))

        frame = ctk.CTkScrollableFrame(page, fg_color="transparent")
        frame.grid(row=1, column=0, sticky="nsew")

        # Build everything first, lay it out afterwards, so the same widgets
        # can be re-arranged when the window is resized.
        plan = []
        for section_key, ids in SECTIONS[key]:
            items = [by_id[i] for i in ids() if i in by_id]
            if not items:
                continue
            header = ctk.CTkFrame(frame, fg_color="transparent")
            header.columnconfigure(1, weight=1)
            ctk.CTkLabel(header, text=i18n.t(section_key), text_color=MUTED,
                         font=(UI, 14, "bold")).grid(row=0, column=0,
                                                     sticky="w")
            ctk.CTkFrame(header, fg_color=BORDER, height=1).grid(
                row=0, column=1, sticky="ew", padx=14, pady=(3, 0))
            plan.append(("header", header))
            for item in items:
                var = tk.BooleanVar(value=self.selected.get(item["id"], True))
                var.trace_add("write",
                              lambda *a, _id=item["id"]: self._ticked(_id))
                self.vars[item["id"]] = var
                plan.append(("card", SettingCard(frame, item, var, rtl)))

        def layout(_event=None):
            width = frame.winfo_width()
            cols = 2 if width >= 880 else 1
            if getattr(frame, "_cols", None) == cols:
                return
            frame._cols = cols
            for c in (0, 1):
                frame.columnconfigure(
                    c, weight=1 if c < cols else 0,
                    uniform="cards" if c < cols else "")
            row, n = 0, 0
            for kind, widget in plan:
                if kind == "header":
                    if n:
                        row += (n + cols - 1) // cols
                        n = 0
                    widget.grid(row=row, column=0, columnspan=cols,
                                sticky="ew", pady=(10 if row else 0, 10))
                    row += 1
                else:
                    col = n % cols
                    if cols == 1:
                        padx = (0, 10)
                    else:
                        padx = (0, 7) if col == 0 else (7, 10)
                    widget.grid(row=row + n // cols, column=col,
                                sticky="nsew", padx=padx, pady=(0, 14))
                    n += 1
            if n:
                row += (n + cols - 1) // cols

        # add="+" matters: CTkScrollableFrame has its own <Configure>
        # binding that recalculates the scroll region. Replacing it leaves
        # the list unable to scroll at all.
        frame.bind("<Configure>", layout, add="+")
        self.after(60, layout)
        # after the cards exist, so every one of them scrolls the list too
        self.after(120, lambda: bind_mousewheel(frame, frame._parent_canvas))
        return page

    def show_page(self, key):
        self.page = key
        for page in self.pages.values():
            page.grid_forget()
        self.pages[key].grid(row=0, column=0, sticky="nsew")
        self.page_title.configure(text=i18n.t("nav_" + key))
        for name, (btn, mark) in self.nav_buttons.items():
            if name == key:
                btn.configure(fg_color=CARD, text_color=TEXT)
                mark.configure(fg_color=ACCENT)
            else:
                btn.configure(fg_color="transparent", text_color=MUTED)
                mark.configure(fg_color="transparent")

    # --------------------------------------------------------- selection
    def _ticked(self, item_id):
        var = self.vars.get(item_id)
        if var is not None:
            self.selected[item_id] = bool(var.get())
        self._save_prefs()
        self._update_count()

    def _update_count(self):
        if hasattr(self, "count_lbl"):
            n = sum(1 for v in self.selected.values() if v)
            self.count_lbl.configure(text=i18n.t("selected", n=n))

    def _set_all(self, items, value):
        for item in items:
            if item["id"] in self.vars:
                self.vars[item["id"]].set(value)

    def _select_recommended(self, items, announce=False):
        for item in items:
            if item["id"] in self.vars:
                self.vars[item["id"]].set(recommended_for(item, self.device, self.hw))
            else:
                self.selected[item["id"]] = recommended_for(item, self.device, self.hw)
        if announce:
            self.log(i18n.t("log_ticked", device=i18n.t(self.device)))

    def _device_changed(self, value):
        self.device = "laptop" if value == i18n.t("laptop") else "desktop"
        self._save_prefs()
        self._select_recommended(self._all_items())
        self.log(i18n.t("log_ticked", device=i18n.t(self.device)))
        self._update_count()

    def _lang_changed(self, value):
        new = "ar" if value == "عربي" else "en"
        if new == i18n.lang():
            return
        i18n.set_lang(new)
        self._save_prefs()
        self._rebuild()

    def _save_prefs(self, *_args):
        data = dict(self.selected)
        data["__device"] = self.device
        data["__lang"] = i18n.lang()
        data["__shortcuts"] = self.prefs.get("__shortcuts", False)
        self.prefs = data
        tweaks.save_prefs(data)

    def _make_shortcuts(self):
        """Put the app in the Desktop and Start menu. Runs at every start
        but does nothing once the shortcut is there, so a deleted one comes
        back and a present one is left alone. Only meaningful for the built
        .exe - running from source there is nothing to point at."""
        threading.Thread(target=shortcuts.remove_broken, daemon=True).start()
        if not getattr(sys, "frozen", False):
            return
        if shortcuts.exists():
            return

        def worker():
            made = shortcuts.create(log=lambda _m: None)
            if made:
                self.log(i18n.t("log_shortcut"))
                self.prefs["__shortcuts"] = True
                tweaks.save_prefs(self.prefs)

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------- plumbing
    def ui(self, fn):
        self._ui_queue.put(fn)

    def _drain_ui(self):
        while True:
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception:
                pass
        self.after(50, self._drain_ui)

    def log(self, message):
        self.ui(lambda: self._log_line(message))

    def _log_line(self, message):
        line = f"{time.strftime('%H:%M:%S')}  {message}"
        self._log_lines.append(line)
        try:
            self.log_box.insert("end", line + "\n")
            self.log_box.see("end")
        except Exception:
            pass

    def _set_busy(self, busy, label_key="working"):
        self.busy = busy
        self.boost_btn.configure(
            state="disabled" if busy else "normal",
            text=i18n.t(label_key) if busy else self._boost_label())
        self.restore_btn.configure(state="disabled" if busy else "normal")

    def _boost_label(self):
        return i18n.t("btn_reapply" if tweaks.backup_exists() else "btn_boost")

    def _show_applied_state(self):
        summary = tweaks.applied_summary()
        if not summary:
            self.state_lbl.configure(text=i18n.t("state_none"), text_color=MUTED)
            self.boost_btn.configure(text=i18n.t("btn_boost"))
            return
        parts = []
        if summary["registry"]:
            parts.append(i18n.t("part_registry", n=summary["registry"]))
        if summary["nic"]:
            parts.append(i18n.t("part_nic", n=summary["nic"]))
        if summary["powerplan"]:
            parts.append(i18n.t("part_power"))
        self.state_lbl.configure(text=i18n.t("state_active"), text_color=GOOD)
        self.boost_btn.configure(text=i18n.t("btn_reapply"))
        if parts:
            joiner = "، " if i18n.is_arabic() else ", "
            self.log(i18n.t("log_applied_now", parts=joiner.join(parts)))
            self.log(i18n.t("log_undo_hint"))

    def _require_admin(self):
        if tweaks.is_admin():
            return True
        self.log(i18n.t("log_asking_admin"))
        if tweaks.relaunch_as_admin():
            self.destroy()
        else:
            self.log(i18n.t("log_admin_refused"))
        return False

    # ----------------------------------------------------------- actions
    def on_boost(self):
        if self.busy or not self._require_admin():
            return
        selected = [k for k, v in self.selected.items() if v]
        if not selected:
            self.log(i18n.t("log_nothing"))
            return
        self._set_busy(True)
        self.log(i18n.t("log_applying"))

        tweak_ids = {t["id"] for t in tweaks.TWEAKS}
        nic_ids = {t["id"] for t in nic.ALL_ITEMS}
        boost_ids = {t["id"] for t in boost.ITEMS}
        total = len(selected)

        def worker():
            done = 0
            try:
                chosen = [i for i in selected if i in tweak_ids]
                if chosen:
                    done += tweaks.apply_all(chosen, log=self.log) or 0
                chosen = [i for i in selected if i in nic_ids]
                if chosen:
                    done += nic.apply_items(chosen, log=self.log) or 0
                chosen = [i for i in selected if i in boost_ids]
                if chosen:
                    done += boost.apply_items(chosen, log=self.log) or 0
                self.log(i18n.t("log_done", done=done, total=total))
                if done < total:
                    self.log(i18n.t("log_partial"))
                self.log(i18n.t("log_reboot"))
            except Exception as exc:
                self.log(i18n.t("log_error", err=exc))
            finally:
                self.ui(self._show_applied_state)
                self.ui(lambda: self._set_busy(False))

        threading.Thread(target=worker, daemon=True).start()

    def on_restore(self):
        """Undo what this app did, then finish the job: anything still not at
        a stock Windows value is put back too, so leftovers from another
        booster do not survive."""
        if self.busy or not self._require_admin():
            return
        dialog = ConfirmDialog(self, "restore_title", "restore_body",
                               "restore_ok", "restore_cancel")
        self.wait_window(dialog)
        if not dialog.answer:
            return
        self._set_busy(True, "restoring")

        def worker():
            try:
                restore.restore_everything(log=self.log)
                reset_to_windows.reset_everything(log=self.log)
            except Exception as exc:
                self.log(i18n.t("log_error", err=exc))
            finally:
                self.ui(lambda: self.state_lbl.configure(
                    text=i18n.t("state_none"), text_color=MUTED))
                self.ui(lambda: self._set_busy(False))

        threading.Thread(target=worker, daemon=True).start()



if __name__ == "__main__":
    App().mainloop()
