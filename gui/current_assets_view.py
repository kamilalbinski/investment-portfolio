import tkinter as tk
from tkinter import ttk

import pandas as pd


def show_current_assets(parent, data):
    data = data.drop(columns=[
        "PORTFOLIO_NAME", "ACCOUNT_OWNER_ID", "CATEGORY", "SUB_CATEGORY", "TARGET_ALLOCATION"
    ])
    frame = ttk.Frame(parent)
    frame.pack(fill=tk.BOTH, expand=True)
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)

    tree = ttk.Treeview(frame, columns=list(data.columns), show="headings")
    horizontal_scroll = ttk.Scrollbar(frame, orient=tk.HORIZONTAL, command=tree.xview)
    vertical_scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
    tree.configure(xscrollcommand=horizontal_scroll.set, yscrollcommand=vertical_scroll.set)

    column_widths = {"ACCOUNT_NAME": 147, "PROFILE": 163}
    for column in data.columns:
        tree.heading(column, text=column)
        anchor = tk.E if pd.api.types.is_numeric_dtype(data[column]) else tk.W
        width = column_widths.get(column, max(130, len(column) * 9))
        tree.column(column, width=width, stretch=False, anchor=anchor)

    for row in data.itertuples(index=False, name=None):
        values = []
        for column, value in zip(data.columns, row):
            if pd.isna(value):
                values.append("")
            elif column == "CURRENT_ASSET_VALUE":
                values.append(f"{value:,.2f}")
            elif column in ("RETURN_RATE", "RETURN_RATE_BASE"):
                values.append(f"{value:.2%}")
            else:
                values.append(value)
        tree.insert("", tk.END, values=values)

    tree.grid(row=0, column=0, sticky="nsew")
    horizontal_scroll.grid(row=1, column=0, sticky="ew")
    vertical_scroll.grid(row=0, column=1, sticky="ns")
