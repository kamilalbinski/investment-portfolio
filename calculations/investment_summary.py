from collections import deque

import pandas as pd

from utils.database_setup import fetch_data_from_database, get_current_portfolio_data


COLUMNS = ["Account", "Security", "Status", "Shares held", "Current value",
           "Realized", "Unrealized", "Total gain/loss"]


def summary_transactions(portfolio_id):
    return get_current_portfolio_data("TRANSACTIONS_ALL", portfolio_id)


def _positions(transactions, holdings, names):
    rows = []
    for key, trades in transactions.sort_values("TIMESTAMP").groupby(["ACCOUNT_ID", "ASSET_ID"]):
        lots = deque()
        realized = 0.0
        for trade in trades.itertuples():
            qty = trade.VOLUME
            if qty <= 0 or pd.isna(qty):
                raise ValueError(f"Invalid volume for asset {trade.ASSET_ID} on {trade.TIMESTAMP}")
            if trade.BUY_SELL == "B":
                unit_cost = (trade.PRICE + trade.TRANSACTION_FEE / qty) * trade.FX_RATE
                lots.append((qty, unit_cost))
            elif trade.BUY_SELL == "S":
                realized += (qty * trade.PRICE - trade.TRANSACTION_FEE - trade.WITHHOLDING_TAX) * trade.FX_RATE
                while qty > 1e-10:
                    if not lots:
                        raise ValueError(f"Sale exceeds recorded purchases for asset {trade.ASSET_ID} on {trade.TIMESTAMP}")
                    available, unit_cost = lots.popleft()
                    matched = min(qty, available)
                    realized -= matched * unit_cost
                    qty -= matched
                    if available - matched > 1e-10:
                        lots.appendleft((available - matched, unit_cost))
            else:
                raise ValueError(f"Unknown transaction type {trade.BUY_SELL}")

        quantity = sum(qty for qty, _ in lots)
        value = 0.0
        if lots:
            value = float("nan")
            if key in holdings.index:
                holding = holdings.loc[key]
                if pd.notna(holding.CURRENT_PRICE) and pd.notna(holding.FX_RATE):
                    value = quantity * float(holding.CURRENT_PRICE) * holding.FX_RATE
        unrealized = value - sum(qty * cost for qty, cost in lots)
        rows.append((key[1], trades.iloc[0].ACCOUNT_NAME, names.get(key[1], key[1]),
                     "Open" if lots else "Closed", quantity, value,
                     realized, unrealized, realized + unrealized))
    positions = pd.DataFrame(rows, columns=["ASSET_ID", *COLUMNS])
    return positions.astype({col: float for col in COLUMNS[4:]}).sort_values(["Account", "Security"])


def _latest_holdings(portfolio_id):
    return get_current_portfolio_data("CURRENT_HOLDINGS_ALL", portfolio_id).set_index(
        ["ACCOUNT_ID", "ASSET_ID"])


def _asset_names():
    return fetch_data_from_database("ASSETS", "SELECT ASSET_ID, NAME FROM ASSETS").set_index("ASSET_ID")["NAME"]


def investment_summary(portfolio_id):
    positions = _positions(summary_transactions(portfolio_id), _latest_holdings(portfolio_id), _asset_names())
    return positions[COLUMNS]


def _by_instrument(positions):
    numeric = COLUMNS[3:]
    groups = positions.groupby("ASSET_ID")
    amounts = groups[numeric].agg(lambda column: column.sum(skipna=False))
    amounts["Status"] = amounts["Shares held"].gt(0).map({True: "Open", False: "Closed"})
    amounts["Security"] = groups["Security"].first()
    return amounts[COLUMNS[1:]].sort_values("Security")


def instrument_summary(portfolio_id):
    positions = _positions(summary_transactions(portfolio_id), _latest_holdings(portfolio_id), _asset_names())
    return _by_instrument(positions).reset_index(drop=True)


def _historical_holdings(transactions, year):
    # Use the last available quote on or before December 31 for each leg.
    cutoff = f"{year + 1:04d}-01-01"
    quotes = fetch_data_from_database("PRICES", f"""
        SELECT a.ASSET_ID,
               (SELECT p.PRICE FROM PRICES p WHERE p.ASSET_ID = a.ASSET_ID AND p.DATE < '{cutoff}'
                ORDER BY p.DATE DESC LIMIT 1) AS CURRENT_PRICE,
               CASE WHEN a.CURRENCY = 'PLN' THEN 1 ELSE (
                   SELECT c.PRICE FROM CURRENCIES c JOIN ASSETS fx ON fx.ASSET_ID = c.ASSET_ID
                   WHERE fx.CURRENCY = a.CURRENCY AND c.DATE < '{cutoff}'
                   ORDER BY c.DATE DESC LIMIT 1
               ) END AS FX_RATE
        FROM ASSETS a
    """)
    keys = transactions[["ACCOUNT_ID", "ASSET_ID"]].drop_duplicates()
    return keys.merge(quotes, on="ASSET_ID", how="left").set_index(["ACCOUNT_ID", "ASSET_ID"])


def annual_instrument_summary(portfolio_id, year, transactions=None):
    year = int(year)
    trades = summary_transactions(portfolio_id) if transactions is None else transactions
    years = pd.to_datetime(trades["TIMESTAMP"]).dt.year
    names = _asset_names()
    before = trades[years < year]
    through = trades[years <= year]
    opening = _by_instrument(_positions(before, _historical_holdings(before, year - 1), names))
    end_quotes = (_latest_holdings(portfolio_id) if year == pd.Timestamp.today().year
                  else _historical_holdings(through, year))
    closing = _by_instrument(_positions(through, end_quotes, names))
    active = opening.index[opening["Status"] == "Open"].union(trades.loc[years == year, "ASSET_ID"])
    result = closing.loc[closing.index.isin(active)].copy()
    for column in ("Realized", "Unrealized"):
        result[column] -= opening[column].reindex(result.index, fill_value=0)
    result["Total gain/loss"] = result["Realized"] + result["Unrealized"]
    return result.rename(columns={"Current value": "Ending value", "Unrealized": "Unrealized change"}).reset_index(drop=True)
