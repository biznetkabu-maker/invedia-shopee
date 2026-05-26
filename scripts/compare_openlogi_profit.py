"""OpenLogi 0 vs 460 円/件の利益比較（zero_capital_go20 対象）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.sourcing_cost import cost_from_row
from lib.sheets import clear_sheet_cache, load_config, worksheet_dataframe


def main() -> None:
    clear_sheet_cache()
    cfg = load_config()
    top = pd.read_csv("output_csv/zero_capital_go20.csv", encoding="utf-8-sig")
    skus = set(top["SKU"].astype(str))
    sourcing = worksheet_dataframe("Sourcing")
    sourcing = sourcing[sourcing["SKU"].astype(str).isin(skus)].copy()

    ex_rate = cfg["FX_SG"]
    comm_rate = cfg["Fee_SG"]
    target_profit = cfg["MinProfit_SG"]

    rows: list[dict] = []
    for _, row in sourcing.iterrows():
        sku = str(row["SKU"])
        purchase = float(cost_from_row(row.to_dict()))
        weight = float(pd.to_numeric(row.get("Weight_g", 200), errors="coerce") or 200)
        title = top.loc[top["SKU"].astype(str) == sku, "Title_EN"]
        title_en = str(title.iloc[0])[:40] if len(title) else sku

        zero = calculate_listing(
            purchase,
            weight,
            ex_rate=ex_rate,
            comm_rate=comm_rate,
            target_profit=target_profit,
            outbound_fee=0,
            material_fee=0,
        )
        ol = calculate_listing(
            purchase,
            weight,
            ex_rate=ex_rate,
            comm_rate=comm_rate,
            target_profit=target_profit,
            outbound_fee=380,
            material_fee=80,
        )

        rows.append(
            {
                "SKU": sku,
                "Title": title_en,
                "Cost_JPY": int(round(purchase)),
                "Price_SGD_0": zero["price_sgd"],
                "Profit_0": int(round(zero["profit"])),
                "Margin_0": round(zero["margin"], 1),
                "Signal_0": zero["signal"],
                "Price_SGD_OL": ol["price_sgd"],
                "Profit_OL": int(round(ol["profit"])),
                "Margin_OL": round(ol["margin"], 1),
                "Signal_OL": ol["signal"],
                "Diff_Profit": int(round(zero["profit"] - ol["profit"])),
                "Diff_Price_SGD": round(zero["price_sgd"] - ol["price_sgd"], 1),
            }
        )

    df = pd.DataFrame(rows).sort_values("Profit_0", ascending=False)
    out = Path("output_csv/zero_capital_profit_compare_openlogi.csv")
    df.to_csv(out, index=False, encoding="utf-8-sig")

    go0 = int(((df["Margin_0"] >= 15) & (df["Signal_0"] == "🔵")).sum())
    go_ol = int(((df["Margin_OL"] >= 15) & (df["Signal_OL"] == "🔵")).sum())

    print("=== 20件 利益比較: OpenLogi 0 vs OpenLogi 460円/件 ===")
    for _, r in df.iterrows():
        print(
            f"{r['SKU']} | cost {r['Cost_JPY']:,} | "
            f"OL0: ${r['Price_SGD_0']} / {r['Profit_0']:,}円 ({r['Margin_0']}%) | "
            f"OL460: ${r['Price_SGD_OL']} / {r['Profit_OL']:,}円 ({r['Margin_OL']}%) | "
            f"差 {r['Diff_Profit']:,}円"
        )
    print()
    print("--- 合計（各SKU 1個売れた場合）---")
    print(f"OpenLogi 0:   利益 {df['Profit_0'].sum():,} 円 / 売上 {df['Price_SGD_0'].sum():.1f} SGD")
    print(f"OpenLogi 460: 利益 {df['Profit_OL'].sum():,} 円 / 売上 {df['Price_SGD_OL'].sum():.1f} SGD")
    print(
        f"差額:         利益 -{df['Diff_Profit'].sum():,} 円 / "
        f"売上 +{df['Price_SGD_OL'].sum() - df['Price_SGD_0'].sum():.1f} SGD"
    )
    print(f"Go判定: OpenLogi 0 → {go0}/20 | OpenLogi 460 → {go_ol}/20")
    print(f"CSV: {out}")


if __name__ == "__main__":
    main()
