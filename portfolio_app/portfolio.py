"""İşlem geçmişinden (Transaction) güncel portföy durumunu (adet, ortalama maliyet) hesaplar.

Ortalama maliyet yöntemi kullanılır: satışlarda toplam maliyet, kalan adede
orantılı olarak düşürülür; ortalama maliyet satıştan etkilenmez.
"""
from . import db


def compute_holding(transactions: list[dict]) -> dict:
    quantity = 0.0
    total_cost = 0.0
    for tx in transactions:
        if tx["tx_type"] == "buy":
            quantity += tx["quantity"]
            total_cost += tx["quantity"] * tx["price"]
        else:  # sell
            if quantity > 0:
                avg_cost = total_cost / quantity
                total_cost -= tx["quantity"] * avg_cost
            quantity -= tx["quantity"]

    avg_cost = (total_cost / quantity) if quantity > 1e-9 else 0.0
    return {"quantity": quantity, "avg_cost": avg_cost}


def get_portfolio(portfolio_id: int) -> list[dict]:
    """Her varlık için {asset, quantity, avg_cost} içeren liste döner.
    Adedi 0 olan (tamamen satılmış) varlıklar listeye dahil edilmez."""
    rows = db.get_assets_with_transactions(portfolio_id)
    portfolio = []
    for row in rows:
        holding = compute_holding(row["transactions"])
        if holding["quantity"] > 1e-9:
            portfolio.append({
                "asset": row["asset"],
                "quantity": holding["quantity"],
                "avg_cost": holding["avg_cost"],
            })
    return portfolio
