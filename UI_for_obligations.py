from pathlib import Path
import customtkinter as ctk
from customtkinter import filedialog
from Total_list import Total

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

try:
    from Obligations import Finance_Analyzer, to_json, work_with_json
except ImportError:
    Finance_Analyzer = to_json = work_with_json = None

try:
    from Graphic import MonthlyPurchasesFrame
except ImportError:
    try:
        from Graphics import MonthlyPurchasesFrame
    except ImportError:
        MonthlyPurchasesFrame = None

EDIT_FIELDS = [
    ("OVDP", "Код ОВДП (ISIN):"),
    ("PROCENT", "Процентная ставка (%):"),
    ("COUNT", "Количество (шт):"),
    ("SUM OF BUY", "Сумма покупки (₴):"),
    ("FINAL DATE", "Дата погашения (ДД.ММ.ГГГГ):"),
    ("COUPON", "Размер 1 купона (₴):"),
]

METRICS = [
    ("TOTAL PAPERS COUNT", "Всего бумаг", " шт", None),
    ("TOTAL BUY SUM", "Инвестировано", " ₴", None),
    ("TOTAL RETURN SUM", "Возврат номинала", " ₴", None),
    ("TOTAL COUPON INCOME", "Купонный доход (всего)", " ₴", "#2ECC71"),
    ("ANNUAL COUPON INCOME", "Купонный доход в год", " ₴", "#2ECC71"),
    ("SAFE WITHDRAWAL YEAR", "Безопасное снятие в год (3%)", " ₴", "#3498DB"),
    ("SAFE WITHDRAWAL MONTH", "Безопасное снятие в месяц", " ₴", "#3498DB"),
]


def _fmt_money(val) -> str:
    try:
        return f"{float(val):,.2f} ₴"
    except (ValueError, TypeError):
        return f"{val} ₴"


def _recalc_bond(data: dict) -> dict:
    if Finance_Analyzer is None:
        return data
    saved_added = data.get("ADDED AT")
    try:
        analyzer = Finance_Analyzer(data)
        for method in ("all_cupons", "body_return", "calculate_time_to_maturity", "matuarity_per_year"):
            getattr(analyzer, method)()
        if saved_added and hasattr(analyzer, "added_date"):
            analyzer.added_date(saved_added)
        return analyzer.data
    except Exception as e:
        print(f"[Ошибка перерасчета]: {e}")
        return data


def process_image_file(image_path: Path) -> dict:
    if not (to_json and work_with_json):
        return {}
    results = to_json(image_path)
    if not results:
        return {}
    p = work_with_json(results)
    for step in ("ovdp", "procent", "count", "buy_sum", "dates", "final_dates", "cupon_dates", "cupon_body"):
        getattr(p, step)()
    data = _recalc_bond(p.data)
    if Finance_Analyzer and hasattr(Finance_Analyzer, "added_date"):
        try:
            Finance_Analyzer(data).added_date()
        except Exception:
            pass
    return data


class EditBondWindow(ctk.CTkToplevel):
    def __init__(self, parent, bond_data: dict, on_save):
        super().__init__(parent)
        self.title("Редактирование облигации")
        self.geometry("460x560")
        self.resizable(False, False)
        self.bond_data, self.on_save = bond_data, on_save
        self.transient(parent)
        self.grab_set()

        ctk.CTkLabel(self, text="✏️ Параметры облигации", font=ctk.CTkFont(size=17, weight="bold")).pack(pady=12)
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        self.entries = {}
        for key, title in EDIT_FIELDS:
            ctk.CTkLabel(scroll, text=title, font=ctk.CTkFont(size=12)).pack(anchor="w", pady=(6, 0))
            entry = ctk.CTkEntry(scroll)
            entry.insert(0, str(bond_data.get(key, "")))
            entry.pack(fill="x", pady=(2, 0))
            self.entries[key] = entry

        ctk.CTkButton(
            self, text="💾 Сохранить", fg_color="#27AE60", hover_color="#219150", command=self.save
        ).pack(pady=12)

    def save(self):
        d = self.bond_data
        for key, _ in EDIT_FIELDS:
            d[key] = self.entries[key].get().strip()
        if d["COUNT"].lower() in ("l", "i"):
            d["COUNT"] = "1"
        try:
            d["SUM OF BUY"] = float(d["SUM OF BUY"])
        except ValueError:
            d["SUM OF BUY"] = 0.0
        self.on_save(_recalc_bond(d))
        self.destroy()


class BondPortfolioApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Obligations Portfolio Manager")
        self.geometry("1020x780")
        self.minsize(900, 650)

        self.portfolio = Total(use_cli_input=False)
        self.charts_frame = None
        self.metric_labels = {}

        self._build_header()

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(fill="both", expand=True)
        self.page_obligations = ctk.CTkFrame(self.content, fg_color="transparent")
        self.page_graphs = ctk.CTkFrame(self.content, fg_color="transparent")

        self._build_metrics()
        self.scroll_frame = ctk.CTkScrollableFrame(
            self.page_obligations, label_text="Облигации (свежие сверху)", fg_color="transparent"
        )
        self.scroll_frame.pack(fill="both", expand=True, padx=16, pady=(6, 16))

        self._build_graphs_page()
        self._switch_view("OBL")
        self.refresh_ui()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 8))

        title_box = ctk.CTkFrame(hdr, fg_color="transparent")
        title_box.pack(side="left")
        ctk.CTkLabel(title_box, text="💼 Портфель Облигаций", font=ctk.CTkFont(size=22, weight="bold")).pack(anchor="w")
        self.lbl_db = ctk.CTkLabel(title_box, text=f"БД: {self.portfolio.db_path.name}", font=ctk.CTkFont(size=11), text_color="#A0A0AB")
        self.lbl_db.pack(anchor="w")

        self.view_switch = ctk.CTkSegmentedButton(
            hdr, values=["OBL", "GRAPH"], command=self._switch_view,
            font=ctk.CTkFont(size=13, weight="bold"), selected_color="#8E44AD", selected_hover_color="#7D3C98",
        )
        self.view_switch.set("OBL")
        self.view_switch.pack(side="left", padx=(20, 0))

        btns = ctk.CTkFrame(hdr, fg_color="transparent")
        btns.pack(side="right")
        for text, color, hover, cmd, w in [
            ("📂 БД", "#2980B9", "#2471A3", self.select_db, 90),
            ("➕ Добавить", "#27AE60", "#219150", self.add_from_files, 125),
            ("🔄 Обновить", None, None, self.refresh_ui, 100),
        ]:
            kw = {"fg_color": color, "hover_color": hover} if color else {}
            ctk.CTkButton(btns, text=text, width=w, command=cmd, **kw).pack(side="left", padx=(0, 8))

    def _build_metrics(self):
        box = ctk.CTkFrame(self.page_obligations, fg_color="#1E1E2E", corner_radius=10)
        box.pack(fill="x", padx=16, pady=6)
        for c in range(4):
            box.columnconfigure(c, weight=1)

        for idx, (key, title, _, color) in enumerate(METRICS):
            card = ctk.CTkFrame(box, fg_color="transparent")
            card.grid(row=idx // 4, column=idx % 4, padx=12, pady=8, sticky="ew")
            ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=11), text_color="#A0A0AB").pack(anchor="w")
            val = ctk.CTkLabel(card, text="0", font=ctk.CTkFont(size=15, weight="bold"), text_color=color or "#FFFFFF")
            val.pack(anchor="w")
            self.metric_labels[key] = val

    def _build_graphs_page(self):
        if MonthlyPurchasesFrame is None:
            ctk.CTkLabel(self.page_graphs, text="Модуль Graphic.py не найден.", text_color="#E74C3C").pack(pady=40)
            return
        self.charts_frame = MonthlyPurchasesFrame(self.page_graphs, db_path=self.portfolio.db_path)
        self.charts_frame.pack(fill="both", expand=True, padx=16, pady=(6, 16))

    def _switch_view(self, value: str):
        show, hide = (self.page_graphs, self.page_obligations) if value == "GRAPH" else (self.page_obligations, self.page_graphs)
        hide.pack_forget()
        if value == "GRAPH" and self.charts_frame and self.charts_frame.winfo_exists():
            self.charts_frame.set_db_path(self.portfolio.db_path)
            self.charts_frame.refresh()
        show.pack(fill="both", expand=True)

    def select_db(self):
        path = filedialog.askopenfilename(filetypes=[("SQLite", "*.db *.sqlite *.sqlite3"), ("Все", "*.*")])
        if not path:
            return
        self.portfolio.set_database(Path(path))
        self.lbl_db.configure(text=f"БД: {self.portfolio.db_path.name}")
        if self.charts_frame and self.charts_frame.winfo_exists():
            self.charts_frame.set_db_path(self.portfolio.db_path)
        self.refresh_ui()

    def add_from_files(self):
        paths = filedialog.askopenfilenames(filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Все", "*.*")])
        for p in paths:
            data = process_image_file(Path(p))
            if data:
                self.portfolio.add_bond(data)
        if paths:
            self.refresh_ui()

    def edit_bond(self, idx: int):
        if not (0 <= idx < len(self.portfolio.t_list)):
            return
        def on_save(updated):
            self.portfolio.update_bond(idx, updated)
            self.refresh_ui()
        EditBondWindow(self, self.portfolio.t_list[idx], on_save)

    def delete_bond(self, idx: int):
        self.portfolio.delete_bond(idx)
        self.refresh_ui()

    def refresh_ui(self):
        self.portfolio.load_from_db()
        summary = self.portfolio.counter()
        for key, _, suffix, _ in METRICS:
            raw = summary.get(key, 0)
            text = f"{raw} шт" if suffix == " шт" else _fmt_money(raw)
            self.metric_labels[key].configure(text=text)

        for w in self.scroll_frame.winfo_children():
            w.destroy()
        bonds = self.portfolio.t_list
        if not bonds:
            ctk.CTkLabel(self.scroll_frame, text="Список пуст.", text_color="#71717A").pack(pady=30)
            return
        for idx in range(len(bonds) - 1, -1, -1):
            self._render_card(bonds[idx], idx)

        if self.charts_frame and self.charts_frame.winfo_exists():
            self.charts_frame.refresh()

    def _render_card(self, bond: dict, idx: int):
        card = ctk.CTkFrame(self.scroll_frame, fg_color="#27272A", corner_radius=8)
        card.pack(fill="x", pady=4, padx=4)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(8, 4))
        ctk.CTkLabel(top, text=f"📌 {bond.get('OVDP', 'ОБЛИГАЦИЯ')}", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")

        right = ctk.CTkFrame(top, fg_color="transparent")
        right.pack(side="right")
        ctk.CTkLabel(right, text=f" {bond.get('PROCENT', '0')}% ", fg_color="#3F3F46", corner_radius=5).pack(side="left", padx=(0, 8))
        ctk.CTkButton(right, text="✏️", width=36, height=22, fg_color="#D35400", command=lambda i=idx: self.edit_bond(i)).pack(side="left", padx=(0, 4))
        ctk.CTkButton(right, text="🗑", width=36, height=22, fg_color="#E74C3C", command=lambda i=idx: self.delete_bond(i)).pack(side="left")

        rows = [
            ("Кол-во", f"{bond.get('COUNT', 0)} шт"),
            ("Покупка", _fmt_money(bond.get("SUM OF BUY", 0.0))),
            ("Купон всего", _fmt_money(bond.get("TOTAL COPON SUM", 0.0))),
            ("Купон/год", _fmt_money(bond.get("ANNUAL COUPON INCOME", 0.0))),
            ("Возврат", _fmt_money(bond.get("TOTAL RETURN SUM", 0.0))),
            ("Погашение", bond.get("FINAL DATE", "-")),
            ("Остаток", bond.get("MATURITY PERIOD", "-")),
            ("Добавлено", bond.get("ADDED AT") or "-"),
        ]
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x", padx=12, pady=(2, 8))
        for c in range(4):
            grid.columnconfigure(c, weight=1)
        for i, (lbl, val) in enumerate(rows):
            cell = ctk.CTkFrame(grid, fg_color="transparent")
            cell.grid(row=i // 4, column=i % 4, sticky="w", padx=4, pady=2)
            ctk.CTkLabel(cell, text=lbl, font=ctk.CTkFont(size=10), text_color="#A0A0AB").pack(anchor="w")
            ctk.CTkLabel(cell, text=val, font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")


if __name__ == "__main__":
    BondPortfolioApp().mainloop()
