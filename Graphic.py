from collections import defaultdict
from datetime import datetime
from pathlib import Path
import sqlite3
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "Database_for_obligations.bd"


def load_monthly_purchases(db_path: Path = DEFAULT_DB_PATH) -> dict[str, float]:
    """Читает sum_of_buy и added_at из SQLite и группирует покупки по месяцам (YYYY-MM)."""
    totals = defaultdict(float)
    path = Path(db_path)
    if not path.is_file():
        return {}

    try:
        with sqlite3.connect(path) as conn:
            columns = {row[1] for row in conn.execute("PRAGMA table_info(bonds)")}
            if "added_at" not in columns or "sum_of_buy" not in columns:
                return {}

            rows = conn.execute(
                """
                SELECT sum_of_buy, added_at
                FROM bonds
                WHERE added_at IS NOT NULL
                  AND TRIM(added_at) != ''
                  AND TRIM(added_at) != '0'
                """
            ).fetchall()
    except sqlite3.Error as e:
        print(f"[Ошибка чтения БД для графика]: {e}")
        return {}

    for amount, raw_date in rows:
        date_str = str(raw_date).strip()
        parsed = None
        for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
            try:
                parsed = datetime.strptime(date_str, fmt)
                break
            except ValueError:
                continue

        if parsed is None:
            continue

        month_key = parsed.strftime("%Y-%m")
        try:
            totals[month_key] += float(amount or 0.0)
        except (ValueError, TypeError):
            continue

    return dict(sorted(totals.items()))


class MonthlyPurchasesFrame(ctk.CTkFrame):
    """Вкладка/фрейм со столбчатой диаграммой покупок по месяцам."""

    def __init__(self, master, db_path: Path = DEFAULT_DB_PATH, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.db_path = Path(db_path)

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=10, pady=(10, 0))

        self.lbl_info = ctk.CTkLabel(
            top_bar,
            text=f"Источник: {self.db_path.name}",
            font=ctk.CTkFont(size=12),
            text_color="#A1A1AA",
        )
        self.lbl_info.pack(side="left")

        btn_refresh = ctk.CTkButton(
            top_bar,
            text="🔄 Обновить график",
            width=140,
            command=self.refresh,
        )
        btn_refresh.pack(side="right")

        self.figure = Figure(figsize=(8.5, 4.5), dpi=100, facecolor="#1E1E2E")
        self.ax = self.figure.add_subplot(111)

        self.canvas = FigureCanvasTkAgg(self.figure, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        self.refresh()

    def set_db_path(self, db_path: Path):
        self.db_path = Path(db_path)
        self.lbl_info.configure(text=f"Источник: {self.db_path.name}")
        self.refresh()

    def refresh(self):
        data = load_monthly_purchases(self.db_path)
        self.ax.clear()

        self.ax.set_facecolor("#27272A")
        self.ax.tick_params(colors="#E4E4E7")
        self.ax.spines["top"].set_visible(False)
        self.ax.spines["right"].set_visible(False)
        self.ax.spines["left"].set_color("#52525B")
        self.ax.spines["bottom"].set_color("#52525B")

        if not data:
            self.ax.text(
                0.5,
                0.5,
                "Нет записей с заполненным added_at",
                color="#A1A1AA",
                ha="center",
                va="center",
                transform=self.ax.transAxes,
            )
        else:
            months = list(data.keys())
            values = list(data.values())
            bars = self.ax.bar(months, values, color="#3498DB", width=0.55)
            self.ax.set_title("Покупки облигаций по месяцам", color="#FFFFFF", pad=12)
            self.ax.set_ylabel("Сумма покупки, ₴", color="#E4E4E7")
            self.ax.set_xlabel("Месяц добавления", color="#E4E4E7")
            self.ax.grid(axis="y", linestyle="--", alpha=0.25, color="#A1A1AA")

            for bar, val in zip(bars, values):
                self.ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height(),
                    f"{val:,.0f}",
                    ha="center",
                    va="bottom",
                    color="#E4E4E7",
                    fontsize=9,
                )

        self.figure.tight_layout()
        self.canvas.draw_idle()


def main():
    ctk.set_appearance_mode("Dark")
    app = ctk.CTk()
    app.title("Графики облигаций")
    app.geometry("920x560")

    tabview = ctk.CTkTabview(app)
    tabview.pack(fill="both", expand=True, padx=16, pady=16)

    tab_chart = tabview.add("Графики")
    frame = MonthlyPurchasesFrame(tab_chart, db_path=DEFAULT_DB_PATH)
    frame.pack(fill="both", expand=True)

    app.mainloop()


if __name__ == "__main__":
    main()
