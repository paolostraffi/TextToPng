import tkinter as tk
from tkinter import messagebox, filedialog, colorchooser, font as tkfont, ttk
from PIL import Image, ImageChops
import os
import sys
import time
import subprocess
import numpy as np
import mss

class ScreenshotTextApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Text to PNG - Dual-Matte Fixed")
        self.root.geometry("850x650")
        self.root.minsize(750, 550)
        
        self.cfg = {"fg": "#000000", "bg": "#ffffff", "tag_id": 0}
        self.sel_range = None
        self.crea_ui()

    def crea_ui(self):
        # 1. BARRA SELEZIONE FONT
        fb = tk.Frame(self.root, bg="#f0f0f0")
        fb.pack(side=tk.TOP, fill=tk.X, padx=5, pady=(5, 0))

        font_disponibili = sorted(list(set(tkfont.families())))
        self.f_combo = ttk.Combobox(fb, values=font_disponibili, width=22)
        self.f_combo.set("Arial")
        self.f_combo.pack(side=tk.LEFT, padx=2)
        self.f_combo.bind("<<ComboboxSelected>>", lambda _: self._on_font_change())

        self.font_preview = tk.Label(fb, text="Aa. testo", font=("Arial", 18), bg="#f0f0f0", fg="#000000")
        self.font_preview.pack(side=tk.LEFT, padx=(2, 10))

        self.s_var = tk.StringVar(value="24")
        fr_dim = tk.Frame(fb, bg="#f0f0f0")
        fr_dim.pack(side=tk.LEFT, padx=2)
        tk.Button(fr_dim, text="-", width=2, command=lambda: self._val_meno(self.s_var, self._on_font_change, 1)).pack(side=tk.LEFT)
        self.dim_combo = ttk.Combobox(fr_dim, values=[str(i) for i in range(10, 81, 10)], textvariable=self.s_var, width=4)
        self.dim_combo.pack(side=tk.LEFT)
        self.dim_combo.bind("<<ComboboxSelected>>", lambda _: self._on_font_change())
        self.dim_combo.bind("<FocusOut>", lambda _: self._on_font_change())
        self.dim_combo.bind("<Return>", lambda _: self._on_font_change())
        tk.Button(fr_dim, text="+", width=2, command=lambda: self._val_piu(self.s_var, self._on_font_change, 200)).pack(side=tk.LEFT)

        # 2. BARRA SELEZIONE EFFETTI
        eb = tk.Frame(self.root, bg="#f0f0f0")
        eb.pack(side=tk.TOP, fill=tk.X, padx=5, pady=(0, 2))

        for e in ["bold", "italic", "underline", "strikethrough"]:
            tk.Button(eb, text=e.upper(), width=4, command=lambda x=e: self.appl_st(x)).pack(side=tk.LEFT, padx=2)

        tk.Button(eb, text="Colore Testo", command=self.col_fg).pack(side=tk.LEFT, padx=2)
        tk.Button(eb, text="Evidenzia", command=self.col_txt_bg).pack(side=tk.LEFT, padx=2)

        # 2. BARRA SETTAGGI IMPAGINAZIONE & PADDING
        sb = tk.Frame(self.root, bg="#f0f0f0")
        sb.pack(side=tk.TOP, fill=tk.X, padx=5, pady=2)

        self.lh_var = tk.StringVar(value="36")
        self._crea_controllo(sb, "Interlinea:", self.lh_var, ["24", "36", "48", "72"], self.agg_par, 1, 200)

        self.al_var = tk.StringVar(value="left")
        tk.OptionMenu(sb, self.al_var, "left", "center", "right", "justify", command=lambda _: self.agg_par()).pack(side=tk.LEFT, padx=2)

        self.pad_x_var = tk.StringVar(value="20")
        self._crea_controllo(sb, "Pad Lati:", self.pad_x_var, ["0", "10", "20", "40", "60"], self.agg_padding, 0, 200)

        self.pad_y_var = tk.StringVar(value="20")
        self._crea_controllo(sb, "Pad Alto/Basso:", self.pad_y_var, ["0", "10", "20", "40", "60"], self.agg_padding, 0, 200)

        # 2b. BARRA SPAZIATURA
        spb = tk.Frame(self.root, bg="#f0f0f0")
        spb.pack(side=tk.TOP, fill=tk.X, padx=5, pady=(0, 2))

        self.sp_var = tk.StringVar(value="0")
        self._crea_controllo(spb, "Spaziatura:", self.sp_var, ["0", "0.2", "0.4", "0.6", "0.8", "1.0"], self._applica_spaziatura, 0, 20, 0.2)
        tk.Button(spb, text="Applica", command=self._applica_spaziatura).pack(side=tk.LEFT, padx=(2, 0))
        tk.Button(spb, text="Rimuovi", command=self._rimuovi_spaziatura).pack(side=tk.LEFT, padx=2)

        # 3. BARRA INFERIORE SALVATAGGIO
        bb = tk.Frame(self.root, bd=1, relief=tk.GROOVE)
        bb.pack(side=tk.BOTTOM, fill=tk.X, padx=5, pady=5)

        self.bg_type = tk.StringVar(value="trasparente")
        tk.Radiobutton(bb, text="Trasparente", variable=self.bg_type, value="trasparente").pack(side=tk.LEFT, padx=5)
        tk.Radiobutton(bb, text="Colore Sfondo:", variable=self.bg_type, value="col").pack(side=tk.LEFT, padx=5)
        tk.Button(bb, text="Scegli Sfondo", command=self.col_png_bg).pack(side=tk.LEFT, padx=2)

        tk.Button(bb, text="Esporta PNG", bg="#0078D4", fg="white", font=("Arial", 10, "bold"), command=self.esporta_screenshot).pack(side=tk.RIGHT, padx=10, pady=5)

        # 4. CONTENITORE DELL'AREA DI TESTO
        self.tf = tk.Frame(self.root, bg="#ffffff", bd=1, relief=tk.SOLID)
        self.tf.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=15, pady=5)
        
        self.txt = tk.Text(self.tf, wrap=tk.WORD, font=("Arial", 24), bg="#ffffff", fg="#000000", spacing1=5, spacing3=5, undo=True, bd=0, highlightthickness=0)
        self.txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.txt.bind("<ButtonRelease-1>", self._salvaSelezione)
        self.txt.bind("<KeyRelease>", self._salvaSelezione)
        
        sb_y = tk.Scrollbar(self.tf, command=self.txt.yview)
        sb_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.txt.config(yscrollcommand=sb_y.set)
        
        self.txt.insert(tk.END, "Testo definitivo.\nL'algoritmo basato su ImageChops elimina i subpixel colorati in modo stabile.")
        
        self.agg_padding()
        self.agg_par()

    def col_fg(self):
        c = colorchooser.askcolor(title="Colore del Testo")
        if c and c[1]: 
            self.cfg["fg"] = c[1]
            self.appl_st("color")

    def col_txt_bg(self):
        c = colorchooser.askcolor(title="Colore Evidenziazione")
        if c and c[1]: 
            self.cfg["bg"] = c[1]
            self.appl_st("highlight")

    def col_png_bg(self):
        c = colorchooser.askcolor(title="Sfondo del PNG")
        if c and c[1]: 
            self.cfg["png_bg"] = c[1]
            self.bg_type.set("col")
            self.txt.config(bg=c[1])
            self.tf.config(bg=c[1])

    def _crea_controllo(self, parent, label_text, var, values, on_change, vmin, vmax, step=1):
        tk.Label(parent, text=label_text, bg="#f0f0f0").pack(side=tk.LEFT, padx=2)
        fr = tk.Frame(parent, bg="#f0f0f0")
        fr.pack(side=tk.LEFT, padx=2)
        tk.Button(fr, text="-", width=2, command=lambda: self._val_meno(var, on_change, vmin, step)).pack(side=tk.LEFT)
        combo = ttk.Combobox(fr, values=values, textvariable=var, width=4)
        combo.pack(side=tk.LEFT)
        combo.bind("<<ComboboxSelected>>", lambda _: on_change())
        combo.bind("<FocusOut>", lambda _: on_change())
        combo.bind("<Return>", lambda _: on_change())
        tk.Button(fr, text="+", width=2, command=lambda: self._val_piu(var, on_change, vmax, step)).pack(side=tk.LEFT)

    def _fmt_val(self, v):
        return str(int(v)) if v == int(v) else str(round(v, 2))

    def _val_meno(self, var, on_change, vmin, step=1):
        try:
            v = max(vmin, round(float(var.get()) - step, 2))
        except ValueError:
            v = vmin
        var.set(self._fmt_val(v))
        on_change()

    def _val_piu(self, var, on_change, vmax, step=1):
        try:
            v = min(vmax, round(float(var.get()) + step, 2))
        except ValueError:
            v = vmax
        var.set(self._fmt_val(v))
        on_change()

    HAIR_SPACE = "\u200a"

    def _ha_selezione(self):
        try:
            self.txt.index(tk.SEL_FIRST)
            self.txt.index(tk.SEL_LAST)
            return True
        except tk.TclError:
            self.sel_range = None
            return False

    def _testo_con_tag(self, init, end):
        chars = []
        pos = init
        while self.txt.compare(pos, "<", end):
            char = self.txt.get(pos)
            tags = self.txt.tag_names(pos)
            chars.append((char, tags))
            pos = self.txt.index(f"{pos}+1c")
        return chars

    def _inserisci_con_tag(self, pos, chars):
        for char, tags in chars:
            self.txt.insert(pos, char, tags)
            pos = self.txt.index(f"{pos}+1c")
        return pos

    def _applica_spaziatura(self):
        if not self._ha_selezione():
            return
        init = self.txt.index(tk.SEL_FIRST)
        end = self.txt.index(tk.SEL_LAST)
        try:
            n = float(self.sp_var.get())
        except ValueError:
            return
        n_char = max(0, round(n * 5))
        if n_char <= 0:
            return
        chars = self._testo_con_tag(init, end)
        chars = [(c, t) for c, t in chars if c != self.HAIR_SPACE]
        separatore = [(self.HAIR_SPACE, ())] * n_char
        risultato = []
        for i, (char, tags) in enumerate(chars):
            if i > 0 and n_char > 0:
                risultato.extend(separatore)
            risultato.append((char, tags))
        self.txt.delete(init, end)
        fine = self._inserisci_con_tag(init, risultato)
        self.txt.tag_add(tk.SEL, init, fine)

    def _rimuovi_spaziatura(self):
        if not self._ha_selezione():
            return
        init = self.txt.index(tk.SEL_FIRST)
        end = self.txt.index(tk.SEL_LAST)
        chars = self._testo_con_tag(init, end)
        nuovi = [(c, t) for c, t in chars if c != self.HAIR_SPACE]
        if len(nuovi) == len(chars):
            return
        self.txt.delete(init, end)
        fine = self._inserisci_con_tag(init, nuovi)
        self.txt.tag_add(tk.SEL, init, fine)

    def _salvaSelezione(self, event=None):
        try:
            self.sel_range = (self.txt.index(tk.SEL_FIRST), self.txt.index(tk.SEL_LAST))
        except tk.TclError:
            self.sel_range = None

    def _on_font_change(self):
        f = self.f_combo.get()
        try:
            s = int(self.s_var.get())
        except ValueError:
            return
        self.font_preview.config(font=(f, 18))
        self.appl_st("font")

    def agg_padding(self):
        px = int(self.pad_x_var.get())
        py = int(self.pad_y_var.get())
        self.txt.pack_configure(padx=px, pady=py)

    def agg_par(self):
        align = self.al_var.get()
        lh_px = int(self.lh_var.get())
        self.txt.tag_configure("layout_g", justify=align, spacing2=max(0, lh_px - 30))
        self.txt.tag_add("layout_g", "1.0", tk.END)

    def appl_st(self, eff=None):
        if not self.sel_range:
            return
        init, end = self.sel_range
        self.cfg["tag_id"] += 1
        tn = f"st_{self.cfg['tag_id']}"
        f, s = self.f_combo.get(), int(self.s_var.get())
        
        if eff == "color": 
            self.txt.tag_configure(tn, foreground=self.cfg["fg"])
        elif eff == "highlight":
            self.txt.tag_configure(tn, background=self.cfg["bg"])
        elif eff in ["bold", "italic"]: 
            self.txt.tag_configure(tn, font=(f, s, eff))
        elif eff == "underline": 
            self.txt.tag_configure(tn, underline=True)
        elif eff == "strikethrough": 
            self.txt.tag_configure(tn, overstrike=True)
        elif eff == "font": 
            self.txt.tag_configure(tn, font=(f, s, "normal"))
            
        self.txt.tag_add(tn, init, end)
        self.agg_par()

    def _cattura_area(self, box):
        with mss.MSS() as sct:
            monitor = {"left": box[0], "top": box[1], "width": box[2] - box[0], "height": box[3] - box[1]}
            shot = sct.grab(monitor)
            arr = np.frombuffer(shot.raw, dtype=np.uint8).reshape(shot.height, shot.width, 4)
            rgb = arr[:, :, [2, 1, 0]]
            return Image.fromarray(rgb, "RGB")

    def _apri_file(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception:
            messagebox.showwarning("Avviso", f"File salvato in:\n{path}\n\nImpossibile aprirlo automaticamente.")

    def esporta_screenshot(self):
        try:
            self.txt.tag_remove(tk.SEL, "1.0", tk.END)
        except tk.TclError:
            pass

        self.root.update_idletasks()
        v_bg_txt = self.txt.cget("bg")
        v_bg_frm = self.tf.cget("bg")
        vuole_trans = (self.bg_type.get() == "trasparente")

        margin = 4
        x = self.tf.winfo_rootx() + margin
        y = self.tf.winfo_rooty() + margin
        w_frm = self.tf.winfo_width() - margin * 2
        h_frm = self.tf.winfo_height() - margin * 2
        box = (x, y, x + w_frm, y + h_frm)

        try:
            if vuole_trans:
                self.txt.config(bg="#000000")
                self.tf.config(bg="#000000")
                self.root.update_idletasks()
                self.root.update()
                time.sleep(0.25)
                img_nero = self._cattura_area(box)

                self.txt.config(bg="#ffffff")
                self.tf.config(bg="#ffffff")
                self.root.update_idletasks()
                self.root.update()
                time.sleep(0.25)
                img_bianco = self._cattura_area(box)

                arr_n = np.array(img_nero, dtype=np.float32)
                arr_b = np.array(img_bianco, dtype=np.float32)
                diff_max = np.abs(arr_b - arr_n).max()

                if diff_max < 10:
                    time.sleep(0.5)
                    self.txt.update_idletasks()
                    self.txt.update()
                    img_nero = self._cattura_area(box)
                    self.txt.config(bg="#ffffff")
                    self.tf.config(bg="#ffffff")
                    self.root.update_idletasks()
                    self.root.update()
                    time.sleep(0.5)
                    img_bianco = self._cattura_area(box)

                self.txt.config(bg=v_bg_txt)
                self.tf.config(bg=v_bg_frm)
                self.root.update()

                differenza = ImageChops.subtract(img_bianco, img_nero)
                differenza_grigi = differenza.convert("L")
                alfa_finale = ImageChops.invert(differenza_grigi)

                w_reale, h_reale = img_nero.size
                img_finale = Image.new("RGBA", (w_reale, h_reale))
                img_finale.paste(img_bianco, (0, 0))
                img_finale.putalpha(alfa_finale)

                bbox_eff = img_finale.getbbox()
                if bbox_eff:
                    pad = int(self.pad_y_var.get())
                    x0 = max(0, bbox_eff[0] - pad)
                    y0 = max(0, bbox_eff[1] - pad)
                    x1 = min(w_reale, bbox_eff[2] + pad)
                    y1 = min(h_reale, bbox_eff[3] + pad)
                    img_finale = img_finale.crop((x0, y0, x1, y1))
                img_output = img_finale
            else:
                img_output = self._cattura_area(box)
        except Exception as e:
            self.txt.config(bg=v_bg_txt)
            self.tf.config(bg=v_bg_frm)
            self.root.update()
            messagebox.showerror("Errore cattura", f"Impossibile catturare l'area:\n{e}")
            return

        fp = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG", "*.png")])
        if fp:
            try:
                img_output.save(fp, "PNG")
                self._apri_file(fp)
            except PermissionError:
                messagebox.showerror("Errore", f"Permessi insufficienti per scrivere:\n{fp}")
            except Exception as e:
                messagebox.showerror("Errore salvataggio", str(e))

if __name__ == "__main__":
    root = tk.Tk()
    app = ScreenshotTextApp(root)
    root.mainloop()
