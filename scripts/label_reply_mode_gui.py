"""Reply-mode labeler (list view + direct row editing).

Workflow:
  - LLM prelabels are shown in the `AI` column.
  - "接受全部 AI（只填未标）" fills every unconfirmed row.
  - Click any row (e.g. #22), press 1/2/3 to correct only that row.
  - Every change is written back to CSV immediately.

Run:
  D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe scripts\\label_reply_mode_gui.py
"""
from __future__ import annotations

import argparse
import csv
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "course" / "eval" / "reply_mode_pool.csv"
LABELS = {"1": "chat", "2": "decision", "3": "special"}  # 人工按键：1/2/3 选三类标签
NICE = {"chat": "日常聊天", "decision": "需要本人决定", "special": "特殊/敏感"}
ORDER = ["chat", "decision", "special"]


def load(path: Path) -> list[dict]:  # 读取 CSV；label_llm 是 AI 预标，label 是人工确认
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path: Path, rows: list[dict]) -> None:  # 写回 CSV；reviewed=1 才算人工复核完成
    fields = list(rows[0].keys()) if rows else ["id", "text", "label", "source", "note"]
    for required in ("id", "text", "label", "source", "note"):
        if required not in fields:
            fields.append(required)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


class App:
    def __init__(self, root: tk.Tk, path: Path, rows: list[dict]) -> None:
        self.root = root
        self.path = path
        self.rows = rows
        for row in self.rows:
            row.setdefault("reviewed", "")
        # Resume at the first row that has not been human-reviewed, not row 1.
        self.selected = next(
            (i for i, r in enumerate(self.rows)
             if str(r.get("reviewed") or "").strip() not in ("1", "true", "yes", "✓")),
            0,
        )
        self._resume = self.selected
        self._syncing = False
        self.show_unreviewed_only = tk.BooleanVar(value=False)
        self.high_risk_only = tk.BooleanVar(value=False)
        self.only_fill_unlabeled = tk.BooleanVar(value=True)
        self.filtered: list[int] = []
        self.iid_to_index: dict[str, int] = {}
        self._build()
        self.refresh(keep=self._resume)

    def _build(self) -> None:
        self.root.title("小零 · 回复模式标注")
        self.root.geometry("1180x760")
        self.root.configure(bg="#f6f6f2")
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("Treeview", font=("Microsoft YaHei", 10), rowheight=28)
        style.configure("Treeview.Heading", font=("Microsoft YaHei", 10, "bold"))
        style.configure("TButton", font=("Microsoft YaHei", 10), padding=6)

        top = tk.Frame(self.root, bg="#f6f6f2")
        top.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(top, text="小零 · 回复模式标注", font=("Microsoft YaHei", 16, "bold"),
                 bg="#f6f6f2", fg="#111").pack(side="left")
        self.stats = tk.Label(top, text="", font=("Microsoft YaHei", 10), bg="#f6f6f2", fg="#555")
        self.stats.pack(side="right")

        bar = tk.Frame(self.root, bg="#f6f6f2")
        bar.pack(fill="x", padx=14, pady=4)
        tk.Label(bar, text="跳转编号", bg="#f6f6f2").pack(side="left")
        self.jump = tk.Entry(bar, width=7)
        self.jump.pack(side="left", padx=4)
        self.jump.bind("<Return>", lambda _e: self.jump_to())
        ttk.Button(bar, text="跳转", command=self.jump_to).pack(side="left")
        ttk.Button(bar, text="接受当前 AI（Enter）", command=self.accept_current).pack(side="left", padx=(12, 4))
        ttk.Button(bar, text="接受全部 AI", command=self.accept_all).pack(side="left", padx=4)
        ttk.Checkbutton(bar, text="只填未标", variable=self.only_fill_unlabeled).pack(side="left", padx=6)
        ttk.Checkbutton(bar, text="只看高风险", variable=self.high_risk_only,
                        command=self.refresh).pack(side="left", padx=4)
        ttk.Checkbutton(bar, text="只看未确认", variable=self.show_unreviewed_only,
                        command=self.refresh).pack(side="left", padx=10)
        ttk.Button(bar, text="刷新", command=self.refresh).pack(side="left")

        table_frame = tk.Frame(self.root, bg="#f6f6f2")
        table_frame.pack(fill="both", expand=True, padx=14, pady=6)
        columns = ("no", "id", "text", "ai", "label", "importance", "reviewed")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        for col, title, width, anchor in (
            ("no", "#", 50, "center"),
            ("id", "ID", 70, "center"),
            ("text", "文本", 560, "w"),
            ("ai", "AI 建议", 85, "center"),
            ("label", "人工最终", 85, "center"),
            ("importance", "重要", 60, "center"),
            ("reviewed", "审核", 60, "center"),
        ):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor=anchor, stretch=col == "text")
        self.tree.tag_configure("unreviewed", background="#fff7e0")
        self.tree.tag_configure("disagree", background="#fde8e8")
        self.tree.tag_configure("agreed", background="#eaf7ee")
        self.tree.tag_configure("noai", background="#f2f2f2")
        ysb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ysb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ysb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda _e: self.accept_current())

        detail = tk.Frame(self.root, bg="#ffffff", highlightbackground="#dddddd", highlightthickness=1)
        detail.pack(fill="x", padx=14, pady=(4, 8))
        self.detail_head = tk.Label(detail, text="选中一条查看详情", anchor="w",
                                    bg="#ffffff", fg="#555", font=("Microsoft YaHei", 10))
        self.detail_head.pack(fill="x", padx=12, pady=(8, 2))
        self.detail_text = tk.Label(detail, text="", anchor="w", justify="left",
                                    wraplength=1120, bg="#ffffff", fg="#111",
                                    font=("Microsoft YaHei", 13))
        self.detail_text.pack(fill="x", padx=12, pady=2)
        self.detail_reason = tk.Label(detail, text="", anchor="w", justify="left",
                                      wraplength=1120, bg="#ffffff", fg="#666",
                                      font=("Microsoft YaHei", 9))
        self.detail_reason.pack(fill="x", padx=12, pady=(0, 8))

        bottom = tk.Frame(self.root, bg="#f6f6f2")
        bottom.pack(fill="x", padx=14, pady=(0, 12))
        for key, label in LABELS.items():
            ttk.Button(bottom, text=f"{key} {NICE[label]}",
                       command=lambda lab=label: self.apply(lab)).pack(side="left", padx=4)
        ttk.Button(bottom, text="跳过", command=self.skip).pack(side="left", padx=(12, 4))
        ttk.Button(bottom, text="重要 high（h）", command=self.toggle_importance).pack(side="left", padx=4)
        ttk.Button(bottom, text="标记已审核（r）", command=self.mark_reviewed).pack(side="left", padx=4)
        ttk.Button(bottom, text="保存并退出", command=self.quit).pack(side="right", padx=4)
        self.status = tk.Label(bottom, text="", bg="#f6f6f2", fg="#2456a6",
                                font=("Microsoft YaHei", 10))
        self.status.pack(side="left", padx=16)

        self.root.bind("1", lambda _e: self.apply("chat"))
        self.root.bind("2", lambda _e: self.apply("decision"))
        self.root.bind("3", lambda _e: self.apply("special"))
        self.root.bind("<Return>", lambda _e: self.accept_current())
        self.root.bind("s", lambda _e: self.skip())
        self.root.bind("h", lambda _e: self.toggle_importance())
        self.root.bind("r", lambda _e: self.mark_reviewed())
        self.root.bind("q", lambda _e: self.quit())
        self.root.bind("<Control-s>", lambda _e: self.persist("已保存"))
        self.root.protocol("WM_DELETE_WINDOW", self.quit)

    def visible_indices(self) -> list[int]:
        rows = list(range(len(self.rows)))
        if self.high_risk_only.get():
            rows = [i for i in rows
                    if (self.rows[i].get("label_llm") or self.rows[i].get("label") or "")
                    in ("decision", "special")]
        if self.show_unreviewed_only.get():
            rows = [i for i in rows
                    if str(self.rows[i].get("reviewed") or "").strip() not in ("1", "true", "yes", "✓")]
        return rows

    def refresh(self, keep: int | None = None) -> None:
        self.filtered = self.visible_indices()
        self.tree.delete(*self.tree.get_children())
        self.iid_to_index = {}
        for pos, idx in enumerate(self.filtered):
            r = self.rows[idx]
            human = (r.get("label") or "").strip()
            ai = (r.get("label_llm") or "").strip()
            reviewed = str(r.get("reviewed") or "").strip() in ("1", "true", "yes", "✓")
            if not reviewed:
                tag = "unreviewed"
            elif not human:
                tag = "noai"
            elif human == ai:
                tag = "agreed"
            else:
                tag = "disagree"
            text = " ".join((r.get("text") or "").split())
            imp = (r.get("importance") or "normal").strip()
            iid = self.tree.insert("", "end", values=(
                pos + 1, r.get("id", ""), text[:90], ai or "—", human or "未标",
                "high" if imp == "high" else "",
                "✓" if reviewed else "—",
            ), tags=(tag,))
            self.iid_to_index[iid] = idx
        self.update_stats()
        if keep is not None and keep in self.filtered:
            self.selected = keep
        elif self.filtered:
            self.selected = self.filtered[0]
        else:
            self.selected = 0
        self.select_row(self.selected)
        self.detail_head.config(text=self._head_text())

    def _head_text(self) -> str:
        if not self.filtered:
            return "没有可显示的条目"
        pos = self.filtered.index(self.selected) + 1 if self.selected in self.filtered else 1
        r = self.rows[self.selected]
        return f"当前第 {pos} 条（# {pos}，id={r.get('id','')}）  source={r.get('source','')}"

    def update_stats(self) -> None:
        from collections import Counter
        c = Counter((r.get("label") or "未标") for r in self.rows)
        reviewed = sum(1 for r in self.rows
                       if str(r.get("reviewed") or "").strip() in ("1", "true", "yes", "✓"))
        high = sum(1 for r in self.rows if (r.get("importance") or "") == "high")
        ai_count = sum(1 for r in self.rows if (r.get("label_llm") or "").strip())
        both = [r for r in self.rows if str(r.get("reviewed") or "").strip() in ("1", "true", "yes", "✓")
                and (r.get("label_llm") or "").strip()]
        agree = sum(1 for r in both if r["label"] == r["label_llm"])
        self.stats.config(
            text=f"总 {len(self.rows)}  已审核 {reviewed}  "
                 f"chat {c.get('chat',0)} / decision {c.get('decision',0)} / special {c.get('special',0)} / 未标 {c.get('未标',0)}  "
                 f"high {high}  AI建议 {ai_count}  一致率 {agree}/{len(both)}"
        )

    def select_row(self, idx: int) -> None:
        self.selected = idx
        self._syncing = True
        try:
            for iid, i in self.iid_to_index.items():
                if i == idx:
                    self.tree.selection_set(iid)
                    self.tree.see(iid)
                    break
        finally:
            self._syncing = False
        self._show_detail(idx)

    def _show_detail(self, idx: int) -> None:
        if idx < 0 or idx >= len(self.rows):
            return
        r = self.rows[idx]
        self.detail_head.config(text=self._head_text())
        self.detail_text.config(text=r.get("text", ""))
        ai = r.get("label_llm") or ""
        reason = r.get("label_llm_reason") or ""
        human = r.get("label") or ""
        reviewed = str(r.get("reviewed") or "").strip() in ("1", "true", "yes", "✓")
        imp = (r.get("importance") or "normal").strip()
        self.detail_reason.config(
            text=f"AI 建议：{ai or '无'}    {reason}    ｜    人工最终：{human or '未标'}    ｜    "
                 f"重要：{'high' if imp == 'high' else 'normal'}    ｜    "
                 f"审核：{'已审核' if reviewed else '未审核'}"
        )
        self.jump.delete(0, "end")
        pos = self.filtered.index(idx) + 1 if idx in self.filtered else 0
        self.jump.insert(0, str(pos))

    def on_select(self, _event=None) -> None:
        if self._syncing:
            return
        sel = self.tree.selection()
        if sel:
            idx = self.iid_to_index.get(sel[0])
            if idx is not None and idx != self.selected:
                self.selected = idx
                self._show_detail(idx)

    def apply(self, label: str) -> None:
        if not self.rows:
            return
        r = self.rows[self.selected]
        old_ai = r.get("label_llm") or ""
        old_human = r.get("label") or ""
        r["label"] = label
        r["reviewed"] = "1"
        self.persist()
        self.status.config(
            text=f"已把 {self._pos_label()} 设为 {label}（{NICE[label]}）并标记已审核；"
                 f"原 AI={old_ai or '无'}，原人工={old_human or '未标'}"
        )
        self.advance()
        self.update_stats()
        self.select_row(self.selected)

    def accept_current(self) -> None:
        if not self.rows:
            return
        r = self.rows[self.selected]
        ai = (r.get("label_llm") or "").strip()
        if ai not in ORDER:
            self.status.config(text=f"{self._pos_label()} 没有有效 AI 建议，请按 1/2/3")
            return
        self.apply(ai)

    def accept_all(self) -> None:
        targets = [r for r in self.rows if (r.get("label_llm") or "") in ORDER
                   and (not self.only_fill_unlabeled.get() or not (r.get("label") or "").strip())]
        if not targets:
            messagebox.showinfo("没有可接受的建议", "没有符合条件的 AI 建议。")
            return
        if not messagebox.askyesno(
            "确认批量接受",
            f"将接受 {len(targets)} 条 AI 建议。\n"
            "只填未标时不会覆盖已有人工标签。\n"
            "请随后重点复核 decision/special；确定继续？",
        ):
            return
        for r in targets:
            r["label"] = r["label_llm"].strip()
        self.persist()
        self.update_stats()
        self.refresh(keep=self.selected)
        self.status.config(text=f"已批量接受 {len(targets)} 条 AI 建议；请复核 decision/special")

    def advance(self) -> None:
        if not self.filtered:
            return
        try:
            pos = self.filtered.index(self.selected)
        except ValueError:
            pos = 0
        # Prefer the next unreviewed row; otherwise next row.
        for j in range(pos + 1, len(self.filtered)):
            idx = self.filtered[j]
            if str(self.rows[idx].get("reviewed") or "").strip() not in ("1", "true", "yes", "✓"):
                self.selected = idx
                return
        for j in range(0, pos + 1):
            idx = self.filtered[j]
            if str(self.rows[idx].get("reviewed") or "").strip() not in ("1", "true", "yes", "✓"):
                self.selected = idx
                return
        self.selected = self.filtered[min(pos + 1, len(self.filtered) - 1)]

    def _pos_label(self) -> str:
        try:
            pos = self.filtered.index(self.selected) + 1
        except ValueError:
            pos = 0
        return f"第 {pos} 条 / {self.rows[self.selected].get('id','')}"

    def skip(self) -> None:
        self.advance()
        self.select_row(self.selected)
        self.status.config(text=f"已跳过，当前 {self._pos_label()}")

    def mark_reviewed(self) -> None:
        if not self.rows:
            return
        r = self.rows[self.selected]
        if not (r.get("label") or "").strip():
            self.status.config(text=f"{self._pos_label()} 还没有人工标签，不能标记已审核")
            return
        r["reviewed"] = "1"
        self.persist()
        self.update_stats()
        self.advance()
        self.select_row(self.selected)
        self.status.config(text=f"已标记 {self._pos_label()} 为已审核；继续下一条")

    def toggle_importance(self) -> None:
        if not self.rows:
            return
        r = self.rows[self.selected]
        old = (r.get("importance") or "normal").strip()
        new = "normal" if old == "high" else "high"
        r["importance"] = new
        self.persist()
        self.update_stats()
        self.select_row(self.selected)
        self.status.config(text=f"{self._pos_label()} 重要度：{old} → {new}")

    def jump_to(self) -> None:
        try:
            n = int(self.jump.get().strip())
        except Exception:
            self.status.config(text="请输入数字编号")
            return
        if not self.filtered:
            return
        n = max(1, min(len(self.filtered), n))
        self.selected = self.filtered[n - 1]
        self.select_row(self.selected)
        self.status.config(text=f"已跳到第 {n} 条 {self.rows[self.selected].get('id','')}")

    def persist(self, message: str | None = None) -> None:
        save(self.path, self.rows)
        if message:
            self.status.config(text=message)

    def quit(self) -> None:
        self.persist()
        self.root.destroy()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(DEFAULT_CSV))
    args = ap.parse_args()
    path = Path(args.csv)
    if not path.is_file():
        print(f"找不到 {path}；先运行 scripts/collect_reply_pool.py")
        return 1
    rows = load(path)
    if not rows:
        print("CSV 没有数据")
        return 1
    root = tk.Tk()
    App(root, path, rows)
    root.mainloop()
    print(f"已保存 -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
