import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import yt_dlp
import os
import webbrowser
import sv_ttk

# Специальное исключение для остановки загрузки
class StopDownload(Exception):
    pass

class YtDlpGui:
    def __init__(self, root):
        self.root = root
        self.root.title("Spaik")
        
        # Установка иконки в заголовок окна
        if os.path.exists("icon.ico"):
            try:
                self.root.iconbitmap("icon.ico")
            except:
                pass
                
        self.root.geometry("1100x700")

        self.queue_data = {}
        self.active_downloads = set()
        sv_ttk.set_theme("dark")

        main_frame = ttk.Frame(self.root, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- Блок управления ---
        controls = ttk.LabelFrame(main_frame, text=" Конфигурация загрузки ", padding="15")
        controls.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(controls, text="Ссылка:").grid(row=0, column=0, sticky="w")
        self.url_var = tk.StringVar()
        ttk.Entry(controls, textvariable=self.url_var, width=60).grid(row=0, column=1, columnspan=3, padx=5, pady=5, sticky="we")
        ttk.Button(controls, text="📋 Вставить", command=self.paste_url).grid(row=0, column=4, padx=5)

        ttk.Label(controls, text="Папка:").grid(row=1, column=0, sticky="w")
        self.save_path = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Downloads"))
        ttk.Entry(controls, textvariable=self.save_path).grid(row=1, column=1, columnspan=2, sticky="we", padx=5, pady=5)
        ttk.Button(controls, text="Обзор", command=self.browse).grid(row=1, column=3, padx=5)

        options_frame = ttk.Frame(controls)
        options_frame.grid(row=2, column=1, columnspan=4, sticky="w", pady=10)

        self.quality_var = tk.StringVar(value="Best")
        ttk.Combobox(options_frame, textvariable=self.quality_var, values=["Best", "4K", "1080p", "720p", "480p"], width=10).pack(side=tk.LEFT, padx=5)

        self.mode_var = tk.StringVar(value="Один ролик")
        ttk.Combobox(options_frame, textvariable=self.mode_var, values=["Один ролик", "Плейлист"], width=15).pack(side=tk.LEFT, padx=5)

        ttk.Button(options_frame, text="🎬 + Видео", style="Accent.TButton", command=lambda: self.add_task("video")).pack(side=tk.LEFT, padx=15)
        ttk.Button(options_frame, text="🎵 + Аудио", command=lambda: self.add_task("audio")).pack(side=tk.LEFT, padx=5)

        # --- Таблица ---
        columns = ("title", "mode", "quality", "progress", "status", "speed")
        self.tree = ttk.Treeview(main_frame, columns=columns, show="headings")
        for col in columns:
            self.tree.heading(col, text=col.upper())
            self.tree.column(col, width=100, anchor="center")
        self.tree.column("title", width=350, anchor="w")
        self.tree.pack(fill=tk.BOTH, expand=True)

        # --- Футер ---
        footer = ttk.Frame(main_frame)
        footer.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(footer, text="🗑️ Удалить", command=self.remove).pack(side=tk.LEFT, padx=5)
        ttk.Button(footer, text="🛑 Остановить", command=self.stop_selected).pack(side=tk.LEFT, padx=5)
        ttk.Button(footer, text="🌐 Скачать компоненты", command=self.open_yandex).pack(side=tk.LEFT, padx=5)
        ttk.Button(footer, text="🚀 НАЧАТЬ ЗАГРУЗКУ", style="Accent.TButton", command=self.start_all).pack(side=tk.RIGHT, padx=5)

    def open_yandex(self):
        """Открывает прямую ссылку на папку с компонентами"""
        webbrowser.open("https://disk.yandex.ru/d/bqqhTybozUkBeA", new=2)

    def paste_url(self):
        try: self.url_var.set(self.root.clipboard_get())
        except: pass

    def browse(self):
        p = filedialog.askdirectory()
        if p: self.save_path.set(p)

    def add_task(self, type_mode):
        url = self.url_var.get().strip()
        if not url: return
        mode = self.mode_var.get()
        quality = self.quality_var.get()
        item_id = self.tree.insert("", tk.END, values=("Анализ...", mode, quality, "0%", "Ожидание", "-"))
        self.queue_data[item_id] = {
            "url": url, "type": type_mode, "dir": self.save_path.get(), 
            "quality": quality, "is_playlist": (mode == "Плейлист")
        }
        self.url_var.set("")

    def start_all(self):
        for item_id, data in self.queue_data.items():
            if self.tree.set(item_id, "status") == "Ожидание":
                self.active_downloads.add(item_id)
                threading.Thread(target=self.download_worker, args=(item_id, data), daemon=True).start()

    def stop_selected(self):
        for s in self.tree.selection():
            if s in self.active_downloads:
                self.active_downloads.remove(s)
                self.tree.set(s, "status", "Остановка...")

    def download_worker(self, item_id, data):
        h = data['quality'].replace("p", "").replace("4K", "2160")
        f = f"bestvideo[height<={h}]+bestaudio/best" if data['quality'] != "Best" else "bestvideo+bestaudio/best"
        if data['type'] == "audio": f = "bestaudio/best"

        opts = {
            'format': f,
            'outtmpl': os.path.join(data['dir'], '%(title)s.%(ext)s'),
            'noplaylist': not data['is_playlist'],
            'progress_hooks': [lambda d: self.hook(d, item_id)],
            'quiet': True,
            'ignoreerrors': True,
        }

        if data['is_playlist']:
            opts['outtmpl'] = os.path.join(data['dir'], '%(playlist_title)s/%(playlist_index)s - %(title)s.%(ext)s')

        if data['type'] == "audio":
            opts.update({
                'postprocessors': [
                    {'key': 'FFmpegExtractAudio','preferredcodec': 'mp3','preferredquality': '192'},
                    {'key': 'FFmpegMetadata','add_metadata': True},
                    {'key': 'EmbedThumbnail','already_have_thumbnail': False}
                ], 
                'writethumbnail': True
            })

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([data['url']])
                if item_id in self.active_downloads:
                    self.root.after(0, lambda: self.tree.set(item_id, "status", "Готово"))
                    self.root.after(0, lambda: self.tree.set(item_id, "progress", "100%"))
                    self.root.after(0, lambda: self.tree.set(item_id, "title", "Завершено"))
        except StopDownload:
            self.root.after(0, lambda: self.tree.set(item_id, "status", "Прервано"))
        except:
            self.root.after(0, lambda: self.tree.set(item_id, "status", "Ошибка"))
        finally:
            if item_id in self.active_downloads: self.active_downloads.remove(item_id)

    def hook(self, d, item_id):
        if item_id not in self.active_downloads:
            raise StopDownload("Stop")
            
        if d['status'] == 'downloading':
            p, s = d.get('_percent_str', '0%'), d.get('_speed_str', '0')
            self.root.after(0, lambda: self.update_tree(item_id, p, s))

    def update_tree(self, item_id, p, s):
        if self.tree.exists(item_id):
            self.tree.set(item_id, "progress", p)
            self.tree.set(item_id, "speed", s)
            self.tree.set(item_id, "status", "Загрузка...")

    def remove(self):
        for s in self.tree.selection():
            if s in self.active_downloads: self.active_downloads.remove(s)
            if s in self.queue_data: del self.queue_data[s]
            self.tree.delete(s)

if __name__ == "__main__":
    root = tk.Tk()
    app = YtDlpGui(root)
    root.mainloop()
