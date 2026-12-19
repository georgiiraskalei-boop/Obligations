from pathlib import Path
import customtkinter as ctk
from customtkinter import filedialog
from Total_list import Total

# Настройка темы
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# Импортируем парсер одной бумаги
try:
    from Obligations import to_json, work_with_json, Finance_Analyzer
except ImportError:
    pass

# Импортируем фрейм графика
try:
    from Graphic import MonthlyPurchasesFrame
except ImportError:
    try:
        from Graphics import MonthlyPurchasesFrame
    except ImportError:
        MonthlyPurchasesFrame = None


def process_image_file(image_path: Path) -> dict:
    """Парсинг картинки по выбранному пути без консольного ввода"""
    results = to_json(image_path)
    if not results:
        return {}

    processor = work_with_json(results)
    processor.ovdp()
    processor.procent()
    processor.count()
    processor.buy_sum()
    processor.dates()
    processor.final_dates()
    processor.cupon_dates()
    processor.cupon_body()

    analyzer = Finance_Analyzer(processor.data)
    analyzer.all_cupons()
    analyzer.body_return()
    analyzer.calculate_time_to_maturity()
    analyzer.matuarity_per_year()
    if hasattr(analyzer, "added_date"):
        analyzer.added_date()

    return analyzer.data


class EditBondWindow(ctk.CTkToplevel):
    """Модальное окно для ручного редактирования всех полей облигации"""
    def __init__(self, parent, bond_data: dict, on_save_callback):
        super().__init__(parent)
        self.title("Редактирование облигации")
        self.geometry("500x650")
        self.resizable(False, False)

        self.bond_data = bond_data
        self.on_save_callback = on_save_callback

        self.transient(parent)
        self.grab_set()

        self._build_widgets()

    def _build_widgets(self):
        lbl = ctk.CTkLabel(
            self, text="✏️ Редактирование параметров", font=ctk.CTkFont(size=18, weight="bold")
        )
        lbl.pack(pady=15)

        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))

        self.entries = {}

        fields = [
            ("OVDP", "Код ОВДП (ISIN):"),
            ("PROCENT", "Процентная ставка (%):"),
            ("COUNT", "Количество (шт):"),
            ("SUM OF BUY", "Сумма покупки (₴):"),
            ("FINAL DATE", "Дата погашения (ДД.ММ.ГГГГ):"),
            ("COUPON", "Размер 1 купона (₴):"),
        ]

        for key, title in fields:
            box = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
            box.pack(fill="x", pady=6)

            ctk.CTkLabel(box, text=title, font=ctk.CTkFont(size=12)).pack(anchor="w")

            val = str(self.bond_data.get(key, ""))
            entry = ctk.CTkEntry(box, placeholder_text=title)
            entry.insert(0, val)
            entry.pack(fill="x", pady=(2, 0))

            self.entries[key] = entry

        btn_save = ctk.CTkButton(
            self,
            text="💾 Сохранить изменения",
            fg_color="#27AE60",
            hover_color="#219150",
            command=self.save
        )
        btn_save.pack(pady=15)

    def save(self):
        self.bond_data["OVDP"] = self.entries["OVDP"].get().strip()
        self.bond_data["PROCENT"] = self.entries["PROCENT"].get().strip()

        raw_count = self.entries["COUNT"].get().strip()
        if raw_count.lower() in ['l', 'i', 'I']:
            raw_count = '1'
        self.bond_data["COUNT"] = raw_count

        try:
            self.bond_data["SUM OF BUY"] = float(self.entries["SUM OF BUY"].get().strip())
        except ValueError:
            self.bond_data["SUM OF BUY"] = 0.0

        self.bond_data["FINAL DATE"] = self.entries["FINAL DATE"].get().strip()
        self.bond_data["COUPON"] = self.entries["COUPON"].get().strip()

        saved_added_at = self.bond_data.get("ADDED AT")
        try:
            analyzer = Finance_Analyzer(self.bond_data)
            analyzer.all_cupons()
            analyzer.body_return()
            analyzer.calculate_time_to_maturity()
            analyzer.matuarity_per_year()
            if saved_added_at and hasattr(analyzer, "added_date"):
                analyzer.added_date(saved_added_at)
            self.bond_data = analyzer.data
        except Exception as e:
            print(f"[Ошибка перерасчета при изменении]: {e}")

        self.on_save_callback(self.bond_data)
        self.destroy()


class BondPortfolioApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Obligations Portfolio Manager")
        self.geometry("1050x820")
        self.minsize(950, 700)

        # Вся работа с данными и расчетами делегирована в Total
        self.portfolio = Total(use_cli_input=False)
        self.charts_frame = None

        # Верхняя шапка + переключатель OBL / GRAPH
        self._build_header()

        # Единый контейнер для двух экранов
        self.content_container = ctk.CTkFrame(self, fg_color="transparent")
        self.content_container.pack(fill="both", expand=True)

        self.page_obligations = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.page_graphs = ctk.CTkFrame(self.content_container, fg_color="transparent")

        # Сборка экрана OBL
        self._build_metrics_dashboard()
        self._build_cards_scroll_area()

        # Сборка экрана GRAPH
        self._build_graphs_page()

        # По умолчанию показываем OBL
        self._switch_view("OBL")

        # Отображение данных
        self.refresh_ui()

    def _build_header(self):
        """Верхняя шапка приложения с переключателем OBL | GRAPH и кнопками действий"""
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=20, pady=(20, 10))

        title_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        title_box.pack(side="left")

        title_label = ctk.CTkLabel(
            title_box,
            text="💼 Портфель Облигаций",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(anchor="w")

        self.lbl_db_status = ctk.CTkLabel(
            title_box,
            text=f"БД: {self.portfolio.db_path.name}",
            font=ctk.CTkFont(size=11),
            text_color="#A0A0AB"
        )
        self.lbl_db_status.pack(anchor="w")

        # Переключатель экранов (OBL | GRAPH)
        self.view_switch = ctk.CTkSegmentedButton(
            self.header_frame,
            values=["OBL", "GRAPH"],
            command=self._switch_view,
            font=ctk.CTkFont(size=13, weight="bold"),
            selected_color="#8E44AD",
            selected_hover_color="#7D3C98",
        )
        self.view_switch.set("OBL")
        self.view_switch.pack(side="left", padx=(24, 0))

        btn_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        btn_box.pack(side="right")

        self.btn_select_db = ctk.CTkButton(
            btn_box,
            text="📂 Выбрать БД",
            width=120,
            fg_color="#2980B9",
            hover_color="#2471A3",
            command=self.select_database_file
        )
        self.btn_select_db.pack(side="left", padx=(0, 10))

        self.btn_add = ctk.CTkButton(
            btn_box,
            text="➕ Добавить облигации",
            width=170,
            fg_color="#27AE60",
            hover_color="#219150",
            command=self.add_bond_from_file
        )
        self.btn_add.pack(side="left", padx=(0, 10))

        self.btn_reload = ctk.CTkButton(
            btn_box,
            text="🔄 Обновить",
            width=100,
            command=self.refresh_ui
        )
        self.btn_reload.pack(side="left")

    def _build_graphs_page(self):
        """Встроенная страница с графиками внутри главного окна"""
        if MonthlyPurchasesFrame is None:
            ctk.CTkLabel(
                self.page_graphs,
                text="Модуль Graphic.py / Graphics.py с MonthlyPurchasesFrame не найден.",
                font=ctk.CTkFont(size=14),
                text_color="#E74C3C",
            ).pack(pady=40)
            return

        self.charts_frame = MonthlyPurchasesFrame(self.page_graphs, db_path=self.portfolio.db_path)
        self.charts_frame.pack(fill="both", expand=True, padx=20, pady=(10, 20))

    def _switch_view(self, value: str):
        """Переключение между OBL и GRAPH внутри одного окна"""
        if value == "GRAPH":
            self.page_obligations.pack_forget()
            if self.charts_frame is not None and self.charts_frame.winfo_exists():
                self.charts_frame.set_db_path(self.portfolio.db_path)
                self.charts_frame.refresh()
            self.page_graphs.pack(fill="both", expand=True)
        else:
            self.page_graphs.pack_forget()
            self.page_obligations.pack(fill="both", expand=True)

    def select_database_file(self):
        """Выбор существующего файла базы данных SQLite через проводник"""
        file_path = filedialog.askopenfilename(
            title="Выберите файл базы данных SQLite",
            filetypes=[("SQLite Database", "*.db *.sqlite *.sqlite3"), ("Все файлы", "*.*")]
        )
        if not file_path:
            return

        self.portfolio.set_database(Path(file_path))
        self.lbl_db_status.configure(text=f"БД: {self.portfolio.db_path}")
        if self.charts_frame is not None and self.charts_frame.winfo_exists():
            self.charts_frame.set_db_path(self.portfolio.db_path)
        self.refresh_ui()

    def _build_metrics_dashboard(self):
        """Панель итоговых показателей (7 метрик в 2 ряда)"""
        self.metrics_frame = ctk.CTkFrame(self.page_obligations, fg_color="#1E1E2E", corner_radius=12)
        self.metrics_frame.pack(fill="x", padx=20, pady=10)

        for i in range(4):
            self.metrics_frame.columnconfigure(i, weight=1)

        # Ряд 1: Базовые финансовые показатели
        self.lbl_count_val = self._create_metric_card(
            self.metrics_frame, "Всего бумаг", "0 шт", row=0, col=0
        )
        self.lbl_buy_val = self._create_metric_card(
            self.metrics_frame, "Инвестировано", "0.00 ₴", row=0, col=1
        )
        self.lbl_return_val = self._create_metric_card(
            self.metrics_frame, "Возврат номинала", "0.00 ₴", row=0, col=2
        )

        # Ряд 2: Доходность, купоны и безопасное снятие (год и месяц)
        self.lbl_coupon_val = self._create_metric_card(
            self.metrics_frame, "Купонный доход (всего)", "0.00 ₴", row=1, col=0, text_color="#2ECC71"
        )
        self.lbl_annual_coupon_val = self._create_metric_card(
            self.metrics_frame, "Купонный доход в год", "0.00 ₴", row=1, col=1, text_color="#2ECC71"
        )
        self.lbl_safe_withdrawal_val = self._create_metric_card(
            self.metrics_frame, "Безопасное снятие в год (3%)", "0.00 ₴", row=1, col=2, text_color="#3498DB"
        )
        self.lbl_monthly_withdrawal_val = self._create_metric_card(
            self.metrics_frame, "Безопасное снятие в месяц", "0.00 ₴", row=1, col=3, text_color="#3498DB"
        )

    def _create_metric_card(self, parent, title, default_val, row, col, text_color=None):
        card = ctk.CTkFrame(parent, fg_color="transparent")
        card.grid(row=row, column=col, padx=15, pady=12, sticky="ew")

        t_lbl = ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=11), text_color="#A0A0AB"
        )
        t_lbl.pack(anchor="w")

        v_lbl = ctk.CTkLabel(
            card,
            text=default_val,
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=text_color if text_color else "#FFFFFF"
        )
        v_lbl.pack(anchor="w", pady=(2, 0))
        return v_lbl

    def _build_cards_scroll_area(self):
        """Прокручиваемая область для карточек"""
        self.scroll_frame = ctk.CTkScrollableFrame(
            self.page_obligations,
            label_text="Список облигаций (свежие сверху)",
            label_font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent"
        )
        self.scroll_frame.pack(fill="both", expand=True, padx=20, pady=(10, 20))

    def add_bond_from_file(self):
        """Множественный выбор файлов скриншотов пачкой и их автопарсинг"""
        file_paths = filedialog.askopenfilenames(
            title="Выберите скриншоты облигаций (можно выделить несколько)",
            filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Все файлы", "*.*")]
        )
        if not file_paths:
            return

        for file_path in file_paths:
            image_path = Path(file_path)
            new_data = process_image_file(image_path)
            if new_data:
                self.portfolio.add_bond(new_data)

        self.refresh_ui()

    def edit_bond(self, original_index: int):
        """Открытие модального окна для редактирования выбранной записи"""
        if 0 <= original_index < len(self.portfolio.t_list):
            bond_data = self.portfolio.t_list[original_index]

            def on_save(updated_data):
                self.portfolio.update_bond(original_index, updated_data)
                self.refresh_ui()

            EditBondWindow(self, bond_data, on_save)

    def delete_bond(self, original_index: int):
        """Удаление облигации по её оригинальному индексу"""
        self.portfolio.delete_bond(original_index)
        self.refresh_ui()

    def refresh_ui(self):
        """Обновление интерфейса"""
        self.portfolio.load_from_db()
        self._update_metrics()
        self._render_bond_cards()
        if self.charts_frame is not None and self.charts_frame.winfo_exists():
            self.charts_frame.refresh()

    def _update_metrics(self):
        """Получение готовых расчетов из Total и вывод в плашки"""
        summary = self.portfolio.counter()

        self.lbl_count_val.configure(text=f"{summary['TOTAL PAPERS COUNT']} шт")
        self.lbl_buy_val.configure(text=f"{summary['TOTAL BUY SUM']:,.2f} ₴")
        self.lbl_return_val.configure(text=f"{summary['TOTAL RETURN SUM']:,.2f} ₴")
        self.lbl_coupon_val.configure(text=f"{summary['TOTAL COUPON INCOME']:,.2f} ₴")
        self.lbl_annual_coupon_val.configure(text=f"{summary['ANNUAL COUPON INCOME']:,.2f} ₴")
        self.lbl_safe_withdrawal_val.configure(text=f"{summary['SAFE WITHDRAWAL YEAR']:,.2f} ₴")
        self.lbl_monthly_withdrawal_val.configure(text=f"{summary['SAFE WITHDRAWAL MONTH']:,.2f} ₴")

    def _render_bond_cards(self):
        """Отрисовка карточек с кнопками редактирования и удаления"""
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        bonds = self.portfolio.t_list

        if not bonds:
            empty_lbl = ctk.CTkLabel(
                self.scroll_frame,
                text="Список пуст. Нажмите «📂 Выбрать БД» или «➕ Добавить облигации»!",
                font=ctk.CTkFont(size=14),
                text_color="#71717A"
            )
            empty_lbl.pack(pady=40)
            return

        for orig_idx in range(len(bonds) - 1, -1, -1):
            bond = bonds[orig_idx]
            self._execute_card_creation(bond, orig_idx)

    def _execute_card_creation(self, bond, orig_idx):
        card = ctk.CTkFrame(self.scroll_frame, fg_color="#27272A", corner_radius=10)
        card.pack(fill="x", pady=6, padx=5)

        top_row = ctk.CTkFrame(card, fg_color="transparent")
        top_row.pack(fill="x", padx=15, pady=(10, 5))

        title = bond.get('OVDP', 'ОБЛИГАЦИЯ')
        lbl_title = ctk.CTkLabel(
            top_row,
            text=f"📌 {title}",
            font=ctk.CTkFont(size=15, weight="bold")
        )
        lbl_title.pack(side="left")

        right_box = ctk.CTkFrame(top_row, fg_color="transparent")
        right_box.pack(side="right")

        procent = bond.get('PROCENT', '0')
        badge_proc = ctk.CTkLabel(
            right_box,
            text=f"  {procent}%  ",
            fg_color="#3F3F46",
            corner_radius=6,
            font=ctk.CTkFont(size=12, weight="bold")
        )
        badge_proc.pack(side="left", padx=(0, 10))

        btn_edit = ctk.CTkButton(
            right_box,
            text="✏️ Изменить",
            width=80,
            height=24,
            fg_color="#D35400",
            hover_color="#E67E22",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda idx=orig_idx: self.edit_bond(idx)
        )
        btn_edit.pack(side="left", padx=(0, 5))

        btn_del = ctk.CTkButton(
            right_box,
            text="🗑 Удалить",
            width=80,
            height=24,
            fg_color="#E74C3C",
            hover_color="#C0392B",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda idx=orig_idx: self.delete_bond(idx)
        )
        btn_del.pack(side="left")

        sep = ctk.CTkFrame(card, height=1, fg_color="#3F3F46")
        sep.pack(fill="x", padx=15, pady=3)

        grid_frame = ctk.CTkFrame(card, fg_color="transparent")
        grid_frame.pack(fill="x", padx=15, pady=(5, 10))

        try:
            sum_buy_val = f"{float(bond.get('SUM OF BUY', 0.0)):,.2f} ₴"
        except (ValueError, TypeError):
            sum_buy_val = f"{bond.get('SUM OF BUY', 0.0)} ₴"

        added_at = bond.get('ADDED AT') or '-'

        fields = [
            ("Количество:", f"{bond.get('COUNT', 0)} шт"),
            ("Покупка:", sum_buy_val),
            ("Купон (всего):", f"{float(bond.get('TOTAL COPON SUM', 0.0)):,.2f} ₴"),
            ("Купон в год:", f"{float(bond.get('ANNUAL COUPON INCOME', 0.0)):,.2f} ₴"),
            ("Возврат:", f"{float(bond.get('TOTAL RETURN SUM', 0.0)):,.2f} ₴"),
            ("Погашение:", bond.get('FINAL DATE', '-')),
            ("Остаток срока:", bond.get('MATURITY PERIOD', '-')),
            ("Дата добавления:", added_at),
        ]

        for idx, (label, val) in enumerate(fields):
            r = idx // 3
            c = idx % 3

            box = ctk.CTkFrame(grid_frame, fg_color="transparent")
            box.grid(row=r, column=c, sticky="ew", pady=4, padx=5)
            grid_frame.columnconfigure(c, weight=1)

            ctk.CTkLabel(
                box, text=label, font=ctk.CTkFont(size=11), text_color="#A0A0AB"
            ).pack(anchor="w")

            ctk.CTkLabel(
                box, text=val, font=ctk.CTkFont(size=13, weight="bold")
            ).pack(anchor="w")


if __name__ == "__main__":
    app = BondPortfolioApp()
    app.mainloop()
