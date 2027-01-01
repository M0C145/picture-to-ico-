import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image

# ICO 支持的标准尺寸
ALL_SIZES = [16, 24, 32, 48, 64, 128, 256]


class IcoConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("图片转 ICO 工具")
        self.root.geometry("640x520")
        self.root.resizable(False, False)

        self.files = []          # 待转换的图片路径列表
        self.output_dir = tk.StringVar(value="")
        self.size_vars = {}      # 尺寸复选框变量

        self._build_ui()

    # ---------------- UI 构建 ----------------
    def _build_ui(self):
        # 顶部：文件选择
        frame_file = ttk.LabelFrame(self.root, text="1. 选择图片")
        frame_file.pack(fill="x", padx=12, pady=8)

        btn_bar = ttk.Frame(frame_file)
        btn_bar.pack(fill="x", padx=8, pady=6)

        ttk.Button(btn_bar, text="添加图片...", command=self.add_files).pack(side="left")
        ttk.Button(btn_bar, text="清空列表", command=self.clear_files).pack(side="left", padx=6)

        self.count_label = ttk.Label(btn_bar, text="已选择 0 个文件")
        self.count_label.pack(side="right")

        # 文件列表
        list_frame = ttk.Frame(frame_file)
        list_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self.listbox = tk.Listbox(list_frame, height=8, selectmode="extended")
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y")
        self.listbox.config(yscrollcommand=scrollbar.set)

        # 中部：输出设置
        frame_out = ttk.LabelFrame(self.root, text="2. 输出设置")
        frame_out.pack(fill="x", padx=12, pady=8)

        # 输出目录
        dir_row = ttk.Frame(frame_out)
        dir_row.pack(fill="x", padx=8, pady=6)
        ttk.Label(dir_row, text="输出目录：").pack(side="left")
        ttk.Entry(dir_row, textvariable=self.output_dir).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(dir_row, text="浏览...", command=self.choose_output_dir).pack(side="left")
        ttk.Label(dir_row, text="（留空则输出到原图同目录）", foreground="gray").pack(side="left", padx=6)

        # 尺寸选择
        size_row = ttk.Frame(frame_out)
        size_row.pack(fill="x", padx=8, pady=6)
        ttk.Label(size_row, text="图标尺寸：").pack(side="left")
        for s in ALL_SIZES:
            var = tk.BooleanVar(value=(s in (16, 32, 48, 256)))
            self.size_vars[s] = var
            ttk.Checkbutton(size_row, text=f"{s}", variable=var).pack(side="left", padx=2)

        # 底部：转换按钮 + 进度
        frame_run = ttk.Frame(self.root)
        frame_run.pack(fill="x", padx=12, pady=8)

        self.convert_btn = ttk.Button(frame_run, text="开始转换", command=self.start_convert)
        self.convert_btn.pack(side="left")

        self.progress = ttk.Progressbar(frame_run, mode="determinate")
        self.progress.pack(side="left", fill="x", expand=True, padx=10)

        # 日志区
        frame_log = ttk.LabelFrame(self.root, text="日志")
        frame_log.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        self.log_text = tk.Text(frame_log, height=6, state="disabled", wrap="word")
        self.log_text.pack(fill="both", expand=True, padx=8, pady=6)

    # ---------------- 文件操作 ----------------
    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="选择图片",
            filetypes=[
                ("图片文件", "*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff"),
                ("所有文件", "*.*"),
            ],
        )
        for p in paths:
            if p not in self.files:
                self.files.append(p)
                self.listbox.insert("end", p)
        self._update_count()

    def clear_files(self):
        self.files.clear()
        self.listbox.delete(0, "end")
        self._update_count()

    def _update_count(self):
        self.count_label.config(text=f"已选择 {len(self.files)} 个文件")

    def choose_output_dir(self):
        d = filedialog.askdirectory(title="选择输出目录")
        if d:
            self.output_dir.set(d)

    # ---------------- 日志 ----------------
    def log(self, msg):
        self.log_text.config(state="normal")
        self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    # ---------------- 转换逻辑 ----------------
    def start_convert(self):
        if not self.files:
            messagebox.showwarning("提示", "请先添加要转换的图片。")
            return

        sizes = [s for s, v in self.size_vars.items() if v.get()]
        if not sizes:
            messagebox.showwarning("提示", "请至少选择一个图标尺寸。")
            return

        out_dir = self.output_dir.get().strip()
        if out_dir and not os.path.isdir(out_dir):
            messagebox.showerror("错误", "输出目录不存在。")
            return

        # 禁用按钮，防止重复点击
        self.convert_btn.config(state="disabled")
        self.progress["maximum"] = len(self.files)
        self.progress["value"] = 0

        # 在后台线程执行，避免界面卡死
        t = threading.Thread(
            target=self._convert_worker,
            args=(list(self.files), out_dir, sizes),
            daemon=True,
        )
        t.start()

    def _convert_worker(self, files, out_dir, sizes):
        size_pairs = [(s, s) for s in sizes]
        success, failed = 0, 0

        for i, path in enumerate(files, start=1):
            try:
                img = Image.open(path)
                if img.mode != "RGBA":
                    img = img.convert("RGBA")

                base = os.path.splitext(os.path.basename(path))[0]
                target_dir = out_dir if out_dir else os.path.dirname(path)
                out_path = os.path.join(target_dir, base + ".ico")

                img.save(out_path, format="ICO", sizes=size_pairs)
                success += 1
                self.root.after(0, self.log, f"[成功] {path} -> {out_path}")
            except Exception as e:
                failed += 1
                self.root.after(0, self.log, f"[失败] {path} : {e}")

            self.root.after(0, self._set_progress, i)

        self.root.after(0, self._finish, success, failed)

    def _set_progress(self, value):
        self.progress["value"] = value

    def _finish(self, success, failed):
        self.convert_btn.config(state="normal")
        self.log(f"—— 完成：成功 {success} 个，失败 {failed} 个 ——")
        if failed == 0:
            messagebox.showinfo("完成", f"全部转换成功，共 {success} 个文件。")
        else:
            messagebox.showwarning("完成", f"成功 {success} 个，失败 {failed} 个，详见日志。")


if __name__ == "__main__":
    root = tk.Tk()
    app = IcoConverterApp(root)
    root.mainloop()