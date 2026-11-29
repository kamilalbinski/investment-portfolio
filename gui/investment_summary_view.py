import tkinter as tk
from tkinter import ttk

import pandas as pd


def show_investment_summary(parent, data, status):
    toolbar = ttk.Frame(parent)
    toolbar.pack(fill=tk.X, padx=8, pady=8)
    ttk.Label(toolbar, text="Positions").pack(side=tk.LEFT)
    selector = ttk.Combobox(toolbar, textvariable=status, values=("All", "Open", "Closed"),
                            state="readonly", width=8)
    selector.pack(side=tk.LEFT, padx=8)
    headline = ttk.Label(toolbar)
    headline.pack(side=tk.LEFT)

    frame = ttk.Frame(parent)
    frame.pack(fill=tk.BOTH, expand=True)
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    tree = ttk.Treeview(frame, columns=list(data.columns), show="headings")
    widths = {"Account": 147, "Security": 180, "Status": 65, "Shares held": 90, "Unrealized change": 125}
    if "Unrealized change" in data.columns:
        widths["Security"] = 125
    for column in data.columns:
        tree.heading(column, text=column)
        tree.column(column, width=widths.get(column, 110), anchor=tk.W if column in ("Account", "Security", "Status") else tk.E)
    tree.grid(row=0, column=0, sticky="nsew")
    for axis, orient, row, col, sticky in (("x", tk.HORIZONTAL, 1, 0, "ew"), ("y", tk.VERTICAL, 0, 1, "ns")):
        scroll = ttk.Scrollbar(frame, orient=orient, command=getattr(tree, axis + "view"))
        tree.configure(**{axis + "scrollcommand": scroll.set})
        scroll.grid(row=row, column=col, sticky=sticky)

    def money(value):
        return f"{value:,.2f}" if pd.notna(value) else "N/A"

    def refresh(event=None):
        visible = data if status.get() == "All" else data[data["Status"] == status.get()]
        unrealized = "Unrealized change" if "Unrealized change" in data else "Unrealized"
        totals = visible[["Total gain/loss", "Realized", unrealized]].sum(skipna=False)
        headline.configure(text=f"Trading gain/loss  {money(totals.iloc[0])}     "
                                f"Realized (net of withholding)  {money(totals.iloc[1])}     {unrealized}  {money(totals.iloc[2])}")
        tree.delete(*tree.get_children())
        for row in visible.itertuples(index=False, name=None):
            tree.insert("", tk.END, values=(*row[:-4], *map(money, row[-4:])))

    selector.bind("<<ComboboxSelected>>", refresh)
    refresh()
