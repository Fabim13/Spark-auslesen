#!/usr/bin/env python3
"""Windows-Oberflaeche fuer Spark-Auslesen."""
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import spark_auslesen as sa


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Spark Auslesen")
        self.geometry("900x650")
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Spark-Link oder Code:").pack(side="left")
        self.entry = ttk.Entry(top)
        self.entry.pack(side="left", fill="x", expand=True, padx=6)
        self.entry.bind("<Return>", lambda e: self.run())
        self.btn = ttk.Button(top, text="Auswerten", command=self.run)
        self.btn.pack(side="left")
        ttk.Button(top, text="Datei öffnen…", command=self.open_file).pack(side="left", padx=(6, 0))
        self.text = tk.Text(self, wrap="word", font=("Consolas", 10), padx=8, pady=8)
        sb = ttk.Scrollbar(self, command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.text.pack(fill="both", expand=True)
        for tag, color in (("KRITISCH", "#c0392b"), ("WARNUNG", "#d68910"),
                           ("OK", "#1e8449"), ("H", "#1f4e79")):
            self.text.tag_configure(tag, foreground=color, font=("Consolas", 10, "bold"))
        self.show("Spark-Link (https://spark.lucko.me/…) oder Code einfügen und auf "
                  "„Auswerten“ klicken.\nTipp: Strg+V im Eingabefeld.")

    def show(self, s):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        for line in s.splitlines():
            tag = next((t for t in ("KRITISCH", "WARNUNG", "OK") if line.startswith(f"[{t}")), None)
            if line.startswith(("---", "===", " SPARK")):
                tag = "H"
            self.text.insert("end", line + "\n", tag or ())
        self.text.configure(state="disabled")

    def open_file(self):
        p = filedialog.askopenfilename(title="Spark-Rohdatei wählen")
        if p:
            self.entry.delete(0, "end")
            self.entry.insert(0, p)
            self.run()

    def run(self):
        arg = self.entry.get().strip().strip('"')
        if not arg:
            return
        self.btn.state(["disabled"])
        self.show("Lade und werte aus …")
        threading.Thread(target=self.work, args=(arg,), daemon=True).start()

    def work(self, arg):
        try:
            data, ctype = sa.load(arg)
            rep = sa.build_report(data, ctype)
            out = sa.render_health(rep) if rep["typ"] == "health" else \
                sa.render(sa.analyse(rep["data"]), rep["data"])
        except SystemExit as e:
            out = f"[KRITISCH] {e}"
        except Exception as e:  # defekte/unbekannte Daten
            out = f"[KRITISCH] Fehler beim Auswerten: {e!r}"
        self.after(0, lambda: (self.show(out), self.btn.state(["!disabled"])))


if __name__ == "__main__":
    App().mainloop()
