"""
ui/components/data_table.py
---------------------------
Reusable sortable data table built on tkinter.ttk.Treeview
with a CustomTkinter-compatible style.
"""

import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from config.settings import (
    COLOR_PRIMARY, COLOR_BORDER, FONT_FAMILY, FONT_SIZE_BODY, FONT_SIZE_SMALL,
)


class DataTable(ctk.CTkFrame):
    """
    A sortable, scrollable table with alternating row colours.

    Usage:
        table = DataTable(parent, columns=["ID", "Name", "Dept"],
                          on_select=my_callback)
        table.set_rows([("HU001", "Abebe", "CS"), ...])
    """

    def __init__(self, parent, columns: list, on_select=None,
                 row_height: int = 28, **kwargs):
        super().__init__(parent, fg_color="white", corner_radius=8,
                         border_width=1, border_color=COLOR_BORDER, **kwargs)
        self.columns = columns
        self.on_select = on_select
        self._sort_col = None
        self._sort_reverse = False
        self._rows_data: list = []

        self._build(row_height)

    def _build(self, row_height: int):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "AttTable.Treeview",
            background="white",
            foreground="#202124",
            rowheight=row_height,
            fieldbackground="white",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            borderwidth=0,
        )
        style.configure(
            "AttTable.Treeview.Heading",
            background="#f1f3f4",
            foreground="#202124",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            relief="flat",
        )
        style.map(
            "AttTable.Treeview",
            background=[("selected", COLOR_PRIMARY)],
            foreground=[("selected", "white")],
        )
        style.map("AttTable.Treeview.Heading",
                  background=[("active", "#e8eaed")])

        self.tree = ttk.Treeview(
            self, columns=self.columns, show="headings",
            style="AttTable.Treeview", selectmode="browse",
        )

        for col in self.columns:
            self.tree.heading(col, text=col,
                              command=lambda c=col: self._sort_by(c))
            # Auto-width: wider for name columns
            w = 160 if "name" in col.lower() or "course" in col.lower() else 110
            self.tree.column(col, width=w, anchor="w", stretch=True)

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        if self.on_select:
            self.tree.bind("<<TreeviewSelect>>", self._handle_select)

        # Alternating row colours
        self.tree.tag_configure("even", background="#f8f9fa")
        self.tree.tag_configure("odd",  background="white")

    # ── Public API ─────────────────────────────────────────────────────────

    def set_rows(self, rows: list):
        """
        Replace all rows.
        rows — list of tuples, each matching the columns order.
        Each row may optionally carry an extra element used as the item
        'iid' (useful for passing database IDs):
            (col1, col2, ..., db_id)
        """
        self._rows_data = rows
        self._refresh()

    def clear(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def get_selected_iid(self):
        """Return the iid of the currently selected row, or None."""
        sel = self.tree.selection()
        return sel[0] if sel else None

    def get_selected_values(self):
        """Return the visible column values of the selected row."""
        iid = self.get_selected_iid()
        if iid is None:
            return None
        return self.tree.item(iid, "values")

    # ── Internal ───────────────────────────────────────────────────────────

    def _refresh(self):
        self.clear()
        for i, row in enumerate(self._rows_data):
            tag = "even" if i % 2 == 0 else "odd"
            # If row has an extra element, use it as the iid
            if len(row) > len(self.columns):
                values = row[:len(self.columns)]
                iid    = str(row[-1])
            else:
                values = row
                iid    = str(i)
            self.tree.insert("", "end", iid=iid, values=values, tags=(tag,))

    def _sort_by(self, col: str):
        if self._sort_col == col:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_col = col
            self._sort_reverse = False

        idx = self.columns.index(col)
        try:
            self._rows_data.sort(key=lambda r: r[idx], reverse=self._sort_reverse)
        except TypeError:
            self._rows_data.sort(key=lambda r: str(r[idx]),
                                 reverse=self._sort_reverse)
        self._refresh()

    def _handle_select(self, event):
        if self.on_select:
            iid = self.get_selected_iid()
            vals = self.get_selected_values()
            self.on_select(iid, vals)
