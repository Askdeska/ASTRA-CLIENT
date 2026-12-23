# -*- coding: utf-8 -*-
"""
ASTRA CLIENT 0.4
Direct Minecraft launcher for Windows 10/11.
Uses Microsoft device-code sign-in and verifies Minecraft ownership.
No cracked/offline authentication or license bypass is implemented.
"""
import json
import os
import queue
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

import requests
import msal
import minecraft_launcher_lib

APP_NAME = "ASTRA CLIENT"
try:
    from astra_build_config import CLIENT_ID as BUILT_CLIENT_ID
except Exception:
    BUILT_CLIENT_ID = ""
CLIENT_ID = (os.environ.get("ASTRA_MICROSOFT_CLIENT_ID", "").strip() or BUILT_CLIENT_ID)
AUTHORITY = "https://login.microsoftonline.com/consumers"
SCOPES = ["XboxLive.signin", "offline_access"]
BASE = Path(os.environ.get("APPDATA", str(Path.home()))) / "ASTRA CLIENT"
GAME_DIR = BASE / ".minecraft"
CONFIG = BASE / "config.json"
SUPPORTED = ["1.21.4", "1.16.5"]
PURPLE = "#9B45FF"
BG = "#101014"
PANEL = "#191820"
TEXT = "#F4F0FA"
MUTED = "#A69BB5"

def load_config():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {}

def save_config(data):
    BASE.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def post_json(url, payload, headers=None):
    response = requests.post(url, json=payload, headers=headers or {}, timeout=30)
    response.raise_for_status()
    return response.json()

def microsoft_to_minecraft(device_result):
    """Exchange Microsoft -> Xbox Live -> XSTS -> Minecraft token and verify ownership."""
    ms_token = device_result.get("access_token")
    if not ms_token:
        raise RuntimeError("Microsoft не вернул токен доступа.")

    xbl = post_json(
        "https://user.auth.xboxlive.com/user/authenticate",
        {
            "Properties": {
                "AuthMethod": "RPS",
                "SiteName": "user.auth.xboxlive.com",
                "RpsTicket": "d=" + ms_token
            },
            "RelyingParty": "http://auth.xboxlive.com",
            "TokenType": "JWT"
        }
    )
    xsts = post_json(
        "https://xsts.auth.xboxlive.com/xsts/authorize",
        {
            "Properties": {"SandboxId": "RETAIL", "UserTokens": [xbl["Token"]]},
            "RelyingParty": "rp://api.minecraftservices.com/",
            "TokenType": "JWT"
        }
    )
    user_hash = xsts["DisplayClaims"]["xui"][0]["uhs"]
    mc_login = post_json(
        "https://api.minecraftservices.com/authentication/login_with_xbox",
        {"identityToken": f"XBL3.0 x={user_hash};{xsts['Token']}"}
    )
    mc_token = mc_login["access_token"]
    profile_response = requests.get(
        "https://api.minecraftservices.com/minecraft/profile",
        headers={"Authorization": "Bearer " + mc_token},
        timeout=30
    )
    if profile_response.status_code == 404:
        raise RuntimeError("У этого Microsoft-аккаунта не найден профиль Minecraft Java Edition. Проверь покупку игры и правильность аккаунта.")
    profile_response.raise_for_status()
    profile = profile_response.json()
    if not profile.get("id") or not profile.get("name"):
        raise RuntimeError("Не удалось получить профиль Minecraft.")
    return {
        "username": profile["name"],
        "uuid": profile["id"],
        "access_token": mc_token,
        "refresh_token": device_result.get("refresh_token", "")
    }

class AstraApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("780x570")
        self.root.minsize(700, 520)
        self.root.configure(bg=BG)
        self.events = queue.Queue()
        self.config = load_config()
        self.account = self.config.get("account", {})
        self._build()
        self._poll()
        self._set_account_label()

    def _build(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground=PANEL, background=PANEL,
                        foreground=TEXT, arrowcolor=PURPLE)
        outer = tk.Frame(self.root, bg=BG, padx=34, pady=26)
        outer.pack(fill="both", expand=True)

        top = tk.Frame(outer, bg=BG)
        top.pack(fill="x")
        tk.Label(top, text="ASTRA", font=("Segoe UI", 30, "bold"),
                 fg=TEXT, bg=BG).pack(side="left")
        tk.Label(top, text="CLIENT  /  0.4", font=("Segoe UI", 10, "bold"),
                 fg=PURPLE, bg=BG).pack(side="left", padx=(12, 0), pady=(15, 0))
        tk.Label(outer, text="ТВОЙ МИР. ТВОИ ПРАВИЛА.", font=("Segoe UI", 9),
                 fg=MUTED, bg=BG).pack(anchor="w", pady=(0, 22))

        card = tk.Frame(outer, bg=PANEL, padx=22, pady=20,
                        highlightthickness=1, highlightbackground="#30283A")
        card.pack(fill="x")
        tk.Label(card, text="АККАУНТ", font=("Segoe UI", 9, "bold"),
                 fg=PURPLE, bg=PANEL).pack(anchor="w")
        self.account_label = tk.Label(card, text="Не выполнен вход",
                                      font=("Segoe UI", 12), fg=TEXT, bg=PANEL)
        self.account_label.pack(anchor="w", pady=(5, 12))
        self.login_btn = tk.Button(card, text="ВОЙТИ ЧЕРЕЗ MICROSOFT",
                                   command=self.login, bg=PURPLE, fg="white",
                                   activebackground="#8133D8", activeforeground="white",
                                   relief="flat", bd=0, padx=16, pady=10,
                                   font=("Segoe UI", 9, "bold"), cursor="hand2")
        self.login_btn.pack(anchor="w")

        row = tk.Frame(outer, bg=BG)
        row.pack(fill="x", pady=(22, 12))
        tk.Label(row, text="ВЕРСИЯ MINECRAFT", font=("Segoe UI", 9, "bold"),
                 fg=MUTED, bg=BG).pack(anchor="w")
        self.version = ttk.Combobox(row, values=SUPPORTED, state="readonly",
                                    font=("Segoe UI", 11), width=18)
        self.version.set(self.config.get("version", "1.21.4"))
        self.version.pack(anchor="w", pady=(7, 0), ipady=5)

        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.progress.pack(fill="x", pady=(12, 7))
        self.status = tk.Label(outer, text="Готов к запуску", font=("Segoe UI", 9),
                               fg=MUTED, bg=BG, anchor="w")
        self.status.pack(fill="x")

        self.play_btn = tk.Button(outer, text="▶   PLAY", command=self.play,
                                  bg=PURPLE, fg="white", activebackground="#8133D8",
                                  activeforeground="white", relief="flat", bd=0,
                                  font=("Segoe UI", 15, "bold"), cursor="hand2",
                                  pady=15)
        self.play_btn.pack(fill="x", pady=(20, 12))

        footer = tk.Label(outer,
            text="Fabric устанавливается автоматически. Первый запуск скачивает игровые файлы.\n"
                 "Требуется купленная Minecraft: Java Edition и вход через Microsoft.",
            font=("Segoe UI", 8), fg=MUTED, bg=BG, justify="left")
        footer.pack(anchor="w", pady=(4, 0))

    def _set_account_label(self):
        if self.account.get("username"):
            self.account_label.config(text="✓  " + self.account["username"])
        else:
            self.account_label.config(text="Не выполнен вход")

    def _busy(self, busy, message):
        if busy:
            self.progress.start(10)
            self.play_btn.config(state="disabled")
            self.login_btn.config(state="disabled")
        else:
            self.progress.stop()
            self.play_btn.config(state="normal")
            self.login_btn.config(state="normal")
        self.status.config(text=message)

    def login(self):
        if not CLIENT_ID:
            messagebox.showerror(
                "Нужна настройка Microsoft",
                "Для входа нужен Client ID приложения Microsoft.\n\n"
                "Открой README_RU.txt и выполни раздел «Настройка Microsoft входа»."
            )
            return
        self._busy(True, "Подготовка входа Microsoft…")
        threading.Thread(target=self._login_worker, daemon=True).start()

    def _login_worker(self):
        try:
            app = msal.PublicClientApplication(CLIENT_ID, authority=AUTHORITY)
            flow = app.initiate_device_flow(scopes=SCOPES)
            if "user_code" not in flow:
                raise RuntimeError("Не удалось начать вход Microsoft: " + str(flow))
            self.events.put(("device", flow.get("message", "Откройте страницу входа Microsoft.")))
            result = app.acquire_token_by_device_flow(flow)
            if "access_token" not in result:
                raise RuntimeError(result.get("error_description", "Вход Microsoft не выполнен."))
            self.events.put(("status", "Проверка Xbox и лицензии Minecraft…"))
            account = microsoft_to_minecraft(result)
            self.account = account
            self.config["account"] = account
            save_config(self.config)
            self.events.put(("login_ok", account["username"]))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def play(self):
        if not self.account.get("access_token"):
            messagebox.showinfo("ASTRA CLIENT", "Сначала войди через Microsoft.")
            return
        version = self.version.get()
        self.config["version"] = version
        save_config(self.config)
        self._busy(True, "Подготовка Minecraft и Fabric " + version + "…")
        threading.Thread(target=self._play_worker, args=(version,), daemon=True).start()

    def _play_worker(self, version):
        try:
            GAME_DIR.mkdir(parents=True, exist_ok=True)
            callback = {
                "setStatus": lambda value: self.events.put(("status", str(value))),
                "setProgress": lambda value: self.events.put(("status", f"Загрузка: {value}%")),
                "setMax": lambda value: None
            }
            # Install vanilla game files and Fabric profile using official metadata.
            minecraft_launcher_lib.install.install_minecraft_version(
                version, str(GAME_DIR), callback=callback
            )
            fabric_profile = minecraft_launcher_lib.fabric.install_fabric(
                version, str(GAME_DIR), callback=callback
            )
            profile_id = fabric_profile.get("id") if isinstance(fabric_profile, dict) else None
            if not profile_id:
                profile_id = f"fabric-loader-{version}"
            options = {
                "username": self.account["username"],
                "uuid": self.account["uuid"],
                "token": self.account["access_token"],
                "launcherName": "ASTRA CLIENT",
                "launcherVersion": "0.4",
                "gameDirectory": str(GAME_DIR)
            }
            command = minecraft_launcher_lib.command.get_minecraft_command(
                profile_id, str(GAME_DIR), options
            )
            self.events.put(("status", "Запуск Minecraft…"))
            subprocess.Popen(command, cwd=str(GAME_DIR))
            self.events.put(("play_ok", "Minecraft запущен. Приятной игры!"))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def _poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "device":
                    webbrowser.open("https://microsoft.com/devicelogin")
                    messagebox.showinfo("Вход Microsoft", value)
                    self.status.config(text="Ожидание подтверждения входа Microsoft…")
                elif kind == "status":
                    self.status.config(text=value)
                elif kind == "login_ok":
                    self._set_account_label()
                    self._busy(False, "Вход выполнен: " + value)
                    messagebox.showinfo("ASTRA CLIENT", "Аккаунт Minecraft подтверждён: " + value)
                elif kind == "play_ok":
                    self._busy(False, value)
                elif kind == "error":
                    self._busy(False, "Произошла ошибка")
                    messagebox.showerror("ASTRA CLIENT", value)
        except queue.Empty:
            pass
        self.root.after(150, self._poll)

def main():
    root = tk.Tk()
    AstraApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
