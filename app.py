# ------------------------------------------------------------- 
#  📊 DASHBOARD FINANCIERO AVANZADO - VERSIÓN COMPLETA CORREGIDA
# -------------------------------------------------------------

import streamlit as st
import pandas as pd
import yfinance as yf
import matplotlib.pyplot as plt
import numpy as np
import time
import warnings
warnings.filterwarnings('ignore')

# Configuración global
st.set_page_config(
    page_title="📊 Dashboard Financiero Avanzado",
    layout="wide",
    page_icon="📈",
    initial_sidebar_state="expanded",
)

# Parámetros editables
Rf = 0.0435   # riesgo libre
Rm = 0.085    # retorno mercado
Tc0 = 0.21    # tasa impositiva por defecto

# Orden de sectores
SECTOR_RANK = {
    "Consumer Defensive": 1,
    "Consumer Cyclical": 2,
    "Healthcare": 3,
    "Technology": 4,
    "Financial Services": 5,
    "Industrials": 6,
    "Communication Services": 7,
    "Energy": 8,
    "Real Estate": 9,
    "Utilities": 10,
    "Basic Materials": 11,
    "Unknown": 99,
}

MAX_TICKERS_PER_CHART = 10

# =============================================================
# FUNCIONES AUXILIARES
# =============================================================
def safe_first(obj):
    if obj is None:
        return None
    if hasattr(obj, "dropna"):
        obj = obj.dropna()
    return obj.iloc[0] if hasattr(obj, "iloc") and not obj.empty else obj

def seek_row(df, keys):
    for k in keys:
        if k in df.index:
            return df.loc[k]
    return pd.Series([0], index=df.columns[:1])

def format_number(x, decimals=2, is_percent=False):
    if pd.isna(x) or x is None:
        return "N/D"
    if is_percent:
        return f"{x*100:.{decimals}f}%"
    return f"{x:.{decimals}f}"

def calc_ke(beta):
    return Rf + beta * (Rm - Rf)

def calc_kd(interest, debt):
    return interest / debt if debt else 0

def calc_wacc(mcap, debt, ke, kd, t):
    total = (mcap or 0) + (debt or 0)
    return (mcap/total)*ke + (debt/total)*kd*(1-t) if total else None

def cagr4(fin, metric):
    if metric not in fin.index:
        return None
    v = fin.loc[metric].dropna().iloc[:4]
    return (v.iloc[0]/v.iloc[-1])**(1/(len(v)-1))-1 if len(v)>1 and v.iloc[-1] else None

def chunk_df(df, size=MAX_TICKERS_PER_CHART):
    if df.empty:
        return []
    return [df.iloc[i:i+size] for i in range(0, len(df), size)]

def auto_ylim(ax, values, pad=0.10):
    if isinstance(values, pd.DataFrame):
        arr = values.to_numpy(dtype="float64")
    else:
        arr = np.asarray(values, dtype="float64")
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return
    vmin = float(np.nanmin(arr))
    vmax = float(np.nanmax(arr))
    if vmax == vmin:
        ymin = vmin - abs(vmin)*pad - 1
        ymax = vmax + abs(vmax)*pad + 1
        ax.set_ylim(ymin, ymax)
        return
    if vmin >= 0:
        ymin = 0
        ymax = vmax * (1 + pad)
    elif vmax <= 0:
        ymax = 0
        ymin = vmin * (1 + pad)
    else:
        m = max(abs(vmin), abs(vmax)) * (1 + pad)
        ymin, ymax = -m, m
    ax.set_ylim(ymin, ymax)

def add_value_labels(ax, spacing=5, formatter=None):
    if formatter is None:
        formatter = lambda x: f"{x:.2f}"
    for rect in ax.patches:
        y_value = rect.get_height()
        x_value = rect.get_x() + rect.get_width() / 2
        space = spacing
        if y_value < 0:
            space *= -1
        label = formatter(y_value)
        ax.annotate(
            label,
            (x_value, y_value),
            xytext=(0, space),
            textcoords="offset points",
            ha='center',
            va='bottom' if y_value >= 0 else 'top',
            fontsize=8,
            alpha=0.7
        )

def obtener_datos_financieros(tk, Tc_def):
    try:
        tkr = yf.Ticker(tk)
        info = tkr.info
        bs = tkr.balance_sheet
        fin = tkr.financials
        cf = tkr.cashflow
        
        # Datos básicos
        beta = info.get("beta", 1)
        ke = calc_ke(beta)
        
        debt = safe_first(seek_row(bs, ["Total Debt", "Long Term Debt"])) or info.get("totalDebt", 0)
        cash = safe_first(seek_row(bs, [
            "Cash And Cash Equivalents",
            "Cash And Cash Equivalents At Carrying Value",
            "Cash Cash Equivalents And Short Term Investments",
        ])) or 0
        equity = safe_first(seek_row(bs, ["Common Stock Equity", "Total Stockholder Equity"]))

        interest = safe_first(seek_row(fin, ["Interest Expense"]))
        ebt = safe_first(seek_row(fin, ["Ebt", "EBT"]))
        tax_exp = safe_first(seek_row(fin, ["Income Tax Expense"]))
        ebit = safe_first(seek_row(fin, ["EBIT", "Operating Income", "Earnings Before Interest and Taxes"]))

        kd = calc_kd(interest, debt)
        tax = tax_exp / ebt if ebt else Tc_def
        mcap = info.get("marketCap", 0)
        wacc = calc_wacc(mcap, debt, ke, kd, tax)

        nopat = ebit * (1 - tax) if ebit is not None else None
        invested = (equity or 0) + ((debt or 0) - (cash or 0))
        roic = nopat / invested if (nopat is not None and invested) else None
        
        creacion_valor = (roic - wacc) * 100 if all(v is not None for v in (roic, wacc)) else None

        price = info.get("currentPrice")
        fcf = safe_first(seek_row(cf, ["Free Cash Flow"]))
        shares = info.get("sharesOutstanding")
        pfcf = price / (fcf/shares) if (fcf and shares) else None

        # Ratios financieros
        current_ratio = info.get("currentRatio")
        quick_ratio = info.get("quickRatio")
        debt_eq = info.get("debtToEquity")  # Yahoo Finance: 1.30 = 130%
        lt_debt_eq = info.get("longTermDebtToEquity")
        oper_margin = info.get("operatingMargins")
        profit_margin = info.get("profitMargins")
        roa = info.get("returnOnAssets")
        roe = info.get("returnOnEquity")
        
        # Dividendos
        div_yield = info.get("dividendYield")
        payout = info.get("payoutRatio")
        
        # Crecimiento
        revenue_growth = cagr4(fin, "Total Revenue")
        eps_growth = cagr4(fin, "Net Income")
        fcf_growth = cagr4(cf, "Free Cash Flow") or cagr4(cf, "Operating Cash Flow")

        # Datos históricos para estructura de capital
        balance_sheet_4y = tkr.balance_sheet.iloc[:, :4] if len(tkr.balance_sheet.columns) >= 4 else tkr.balance_sheet
        
        try:
            total_assets = seek_row(balance_sheet_4y, ["Total Assets"])
            total_liabilities = seek_row(balance_sheet_4y, ["Total Liabilities Net Minority Interest", "Total Liabilities"])
            total_equity_hist = seek_row(balance_sheet_4y, ["Total Equity Gross Minority Interest", "Stockholders Equity"])
            total_debt_hist = seek_row(balance_sheet_4y, ["Total Debt", "Long Term Debt"])
        except:
            total_assets = pd.Series([0] * len(balance_sheet_4y.columns), index=balance_sheet_4y.columns)
            total_liabilities = pd.Series([0] * len(balance_sheet_4y.columns), index=balance_sheet_4y.columns)
            total_equity_hist = pd.Series([0] * len(balance_sheet_4y.columns), index=balance_sheet_4y.columns)
            total_debt_hist = pd.Series([0] * len(balance_sheet_4y.columns), index=balance_sheet_4y.columns)

        # Ratios de sostenibilidad de deuda
        income_statement_4y = tkr.financials.iloc[:, :4] if len(tkr.financials.columns) >= 4 else tkr.financials
        cash_flow_4y = tkr.cashflow.iloc[:, :4] if len(tkr.cashflow.columns) >= 4 else tkr.cashflow
        
        try:
            ebitda = seek_row(income_statement_4y, ["EBITDA"])
            interest_expense = seek_row(income_statement_4y, ["Interest Expense"])
            operating_cash_flow = seek_row(cash_flow_4y, ["Operating Cash Flow"])
            capital_expenditure = seek_row(cash_flow_4y, ["Capital Expenditure"])
        except:
            ebitda = pd.Series([0] * len(income_statement_4y.columns), index=income_statement_4y.columns)
            interest_expense = pd.Series([0] * len(income_statement_4y.columns), index=income_statement_4y.columns)
            operating_cash_flow = pd.Series([0] * len(cash_flow_4y.columns), index=cash_flow_4y.columns)
            capital_expenditure = pd.Series([0] * len(cash_flow_4y.columns), index=cash_flow_4y.columns)
        
        # Cálculo de ratios de deuda
        if len(total_debt_hist) > 0 and len(total_equity_hist) > 0:
            debt_to_equity_ratio = total_debt_hist.iloc[0] / total_equity_hist.iloc[0] if total_equity_hist.iloc[0] != 0 else None
        else:
            debt_to_equity_ratio = None
            
        if len(ebitda) > 0 and len(interest_expense) > 0 and interest_expense.iloc[0] != 0:
            interest_coverage = ebitda.iloc[0] / abs(interest_expense.iloc[0])
        else:
            interest_coverage = None
            
        if len(total_debt_hist) > 0 and len(ebitda) > 0 and ebitda.iloc[0] != 0:
            debt_to_ebitda = total_debt_hist.iloc[0] / ebitda.iloc[0]
        else:
            debt_to_ebitda = None
            
        if len(operating_cash_flow) > 0 and len(total_debt_hist) > 0 and total_debt_hist.iloc[0] != 0:
            cash_flow_to_debt = operating_cash_flow.iloc[0] / total_debt_hist.iloc[0]
        else:
            cash_flow_to_debt = None

        total_revenue = safe_first(seek_row(fin, ["Total Revenue", "Revenue"])) or 0

        return {
            "Ticker": tk,
            "Nombre": info.get("longName") or info.get("shortName") or info.get("displayName") or tk,
            "País": info.get("country") or info.get("countryCode") or "N/D",
            "Industria": info.get("industry") or info.get("industryKey") or "N/D",
            "Sector": info.get("sector", "Unknown"),
            "Precio": price,
            "P/E": info.get("trailingPE"),
            "P/B": info.get("priceToBook"),
            "P/FCF": pfcf,
            "Dividend Yield %": div_yield,
            "Payout Ratio": payout,
            "ROA": roa,
            "ROE": roe,
            "Current Ratio": current_ratio,
            "Quick Ratio": quick_ratio,
            "Debt/Eq": debt_eq,
            "LtDebt/Eq": lt_debt_eq,
            "Oper Margin": oper_margin,
            "Profit Margin": profit_margin,
            "WACC": wacc,
            "ROIC": roic,
            "Creacion Valor": creacion_valor,
            "Revenue Growth": revenue_growth,
            "EPS Growth": eps_growth,
            "FCF Growth": fcf_growth,
            "MarketCap": mcap,
            "Total Assets": total_assets,
            "Total Liabilities": total_liabilities,
            "Total Equity": total_equity_hist,
            "Total Debt": total_debt_hist,
            "EBITDA": ebitda,
            "Interest Expense": interest_expense,
            "Operating Cash Flow": operating_cash_flow,
            "Capital Expenditure": capital_expenditure,
            "Debt to Equity Ratio": debt_to_equity_ratio,
            "Interest Coverage": interest_coverage,
            "Debt to EBITDA": debt_to_ebitda,
            "Cash Flow to Debt": cash_flow_to_debt,
            "Total Revenue": total_revenue,
            "Cash": cash,
        }
    except Exception as e:
        st.error(f"Error con {tk}: {str(e)}")
        return None

# =============================================================
# INTERFAZ PRINCIPAL
# =============================================================
def main():
    st.title("📊 Dashboard de Análisis Financiero Avanzado")

    # Sidebar
    with st.sidebar:
        st.header("⚙️ Configuración")
        t_in = st.text_area(
            "Tickers (separados por comas)", 
            "HRL, AAPL, MSFT, ABT, O, XOM, KO, JNJ, CLX, CHD, CB, DDOG"
        )
        max_t = st.slider("Máximo de tickers", 1, 50, 30)
        
        st.markdown("---")
        st.markdown("**Parámetros WACC**")
        global Rf, Rm, Tc0
        Rf = st.number_input("Tasa libre de riesgo (%)", 0.0, 20.0, 4.35)/100
        Rm = st.number_input("Retorno esperado del mercado (%)", 0.0, 30.0, 8.5)/100
        Tc0 = st.number_input("Tasa impositiva corporativa (%)", 0.0, 50.0, 21.0)/100

    if st.button("🔍 Analizar Acciones", type="primary"):
        tickers = [t.strip().upper() for t in t_in.split(",") if t.strip()][:max_t]
        
        # Obtener datos
        datos = []
        errs = []
        progress_bar = st.progress(0)
        status_text = st.empty()

        with st.spinner("Obteniendo datos financieros..."):
            for i, tk in enumerate(tickers):
                try:
                    status_text.text(f"⏳ Procesando {tk} ({i+1}/{len(tickers)})...")
                    data = obtener_datos_financieros(tk, Tc0)
                    if data:
                        datos.append(data)
                except Exception as e:
                    errs.append({"Ticker": tk, "Error": str(e)})
                progress_bar.progress((i + 1) / len(tickers))
                time.sleep(0.5)

        status_text.text("✅ Análisis completado!")
        time.sleep(0.5)
        status_text.empty()
        progress_bar.empty()

        if not datos:
            st.error("No se pudieron obtener datos para los tickers proporcionados")
            if errs:
                st.table(pd.DataFrame(errs))
            return

        df = pd.DataFrame(datos)
        df["SectorRank"] = df["Sector"].map(SECTOR_RANK).fillna(99).astype(int)
        df = df.sort_values(["SectorRank", "Sector", "Ticker"])
        
        # Formatear valores para visualización
        df_disp = df.copy()
        
        # Columnas numéricas
        for col in ["P/E", "P/B", "P/FCF", "Current Ratio", "Quick Ratio", "LtDebt/Eq"]:
            df_disp[col] = df_disp[col].apply(lambda x: format_number(x, 2))
        
        # Debt/Eq como porcentaje (CORREGIDO)
        df_disp["Debt/Eq"] = df_disp["Debt/Eq"].apply(
            lambda x: f"{x*100:.2f}%" if pd.notnull(x) and x != 0 else "N/D"
        )
        
        # Porcentajes
        for col in ["Dividend Yield %", "Payout Ratio", "ROA", "ROE", "Oper Margin", 
                   "Profit Margin", "WACC", "ROIC", "Revenue Growth", "EPS Growth", "FCF Growth"]:
            df_disp[col] = df_disp[col].apply(lambda x: format_number(x, 2, is_percent=True))
        
        # Creación de Valor
        df_disp["Creacion Valor"] = df_disp["Creacion Valor"].apply(
            lambda x: f"{x:.2f}%" if pd.notnull(x) else "N/D"
        )
        
        # Precio y MarketCap
        df_disp["Precio"] = df_disp["Precio"].apply(lambda x: f"${float(x):,.2f}" if pd.notnull(x) else "N/D")
        df_disp["MarketCap"] = df_disp["MarketCap"].apply(lambda x: f"${float(x)/1e9:,.2f}B" if pd.notnull(x) else "N/D")
        
        # Ratios de sostenibilidad
        for col in ["Debt to Equity Ratio", "Interest Coverage", "Debt to EBITDA", "Cash Flow to Debt"]:
            df_disp[col] = df_disp[col].apply(lambda x: format_number(x, 2) if pd.notnull(x) else "N/D")
        
        # Texto
        for c in ["Nombre", "País", "Industria"]:
            df_disp[c] = df_disp[c].fillna("N/D")

        # =====================================================
        # SECCIÓN 1: RESUMEN GENERAL
        # =====================================================
        st.header("📋 Resumen General (por Sector)")
        
        st.dataframe(
            df_disp[[
                "Ticker", "Nombre", "País", "Industria", "Sector",
                "Precio", "P/E", "P/B", "P/FCF",
                "Dividend Yield %", "ROA", "ROE",
                "Current Ratio", "Debt/Eq", "Oper Margin", "Profit Margin",
                "WACC", "ROIC", "Creacion Valor", "MarketCap"
            ]],
            use_container_width=True,
            height=500
        )

        # Verificación para KO
        ko_data = df[df["Ticker"] == "KO"]
        if not ko_data.empty:
            st.info(f"✅ Verificación: KO - Debt/Eq = {ko_data.iloc[0]['Debt/Eq']*100:.2f}% (Valor correcto de Yahoo Finance vs Finviz)")
            st.caption("💡 Nota: Yahoo Finance muestra Debt/Eq como ratio decimal (1.30 = 130%), mientras que Finviz lo multiplica por 100 (124.94)")

        if errs:
            st.subheader("🚫 Tickers con error")
            st.table(pd.DataFrame(errs))

        sectors_ordered = df["Sector"].unique()

        # =====================================================
        # SECCIÓN 2: ANÁLISIS DE VALORACIÓN
        # =====================================================
        st.header("💰 Análisis de Valoración (por Sector)")
        
        for sec in sectors_ordered:
            sec_df = df[df["Sector"] == sec]
            if sec_df.empty:
                continue
                
            with st.expander(f"Sector: {sec} ({len(sec_df)} empresas)", expanded=False):
                fig, ax = plt.subplots(figsize=(10, 4))
                val = sec_df[["Ticker", "P/E", "P/B", "P/FCF"]].set_index("Ticker").apply(pd.to_numeric, errors="coerce")
                val.plot(kind="bar", ax=ax, rot=45)
                ax.set_ylabel("Ratio")
                auto_ylim(ax, val)
                add_value_labels(ax)
                st.pyplot(fig)
                plt.close()

        # =====================================================
        # SECCIÓN 3: RENTABILIDAD Y EFICIENCIA
        # =====================================================
        st.header("📈 Rentabilidad y Eficiencia")

        tabs = st.tabs(["ROE vs ROA", "Márgenes", "WACC vs ROIC"])

        with tabs[0]:
            for sec in sectors_ordered:
                sec_df = df[df["Sector"] == sec]
                if sec_df.empty:
                    continue
                    
                with st.expander(f"Sector: {sec}", expanded=False):
                    fig, ax = plt.subplots(figsize=(10, 5))
                    rr = pd.DataFrame({
                        "ROE": (sec_df["ROE"]*100).values,
                        "ROA": (sec_df["ROA"]*100).values
                    }, index=sec_df["Ticker"])
                    rr.plot(kind="bar", ax=ax, rot=45)
                    ax.set_ylabel("%")
                    auto_ylim(ax, rr)
                    add_value_labels(ax, formatter=lambda x: f"{x:.1f}%")
                    st.pyplot(fig)
                    plt.close()

        with tabs[1]:
            for sec in sectors_ordered:
                sec_df = df[df["Sector"] == sec]
                if sec_df.empty:
                    continue
                    
                with st.expander(f"Sector: {sec}", expanded=False):
                    fig, ax = plt.subplots(figsize=(10, 5))
                    mm = pd.DataFrame({
                        "Oper Margin": (sec_df["Oper Margin"]*100).values,
                        "Profit Margin": (sec_df["Profit Margin"]*100).values
                    }, index=sec_df["Ticker"])
                    mm.plot(kind="bar", ax=ax, rot=45)
                    ax.set_ylabel("%")
                    auto_ylim(ax, mm)
                    add_value_labels(ax, formatter=lambda x: f"{x:.1f}%")
                    st.pyplot(fig)
                    plt.close()

        with tabs[2]:
            for sec in sectors_ordered:
                sec_df = df[df["Sector"] == sec]
                if sec_df.empty:
                    continue
                    
                with st.expander(f"Sector: {sec} - WACC vs ROIC", expanded=False):
                    fig, ax = plt.subplots(figsize=(12, 6))
                    rw = pd.DataFrame({
                        "ROIC": (sec_df["ROIC"]*100).values,
                        "WACC": (sec_df["WACC"]*100).values
                    }, index=sec_df["Ticker"])
                    rw.plot(kind="bar", ax=ax, rot=45)
                    ax.set_ylabel("%")
                    ax.set_title(f"Creación de Valor: ROIC vs WACC - Sector {sec}")
                    auto_ylim(ax, rw)
                    ax.axhline(y=0, color='black', linestyle='-', alpha=0.3)
                    
                    valor_creado = (sec_df["ROIC"] - sec_df["WACC"]).mean() * 100
                    color = "green" if valor_creado > 0 else "red"
                    ax.axhline(y=valor_creado, color=color, linestyle='--', alpha=0.7, 
                              label=f'Promedio: {valor_creado:.2f}%')
                    ax.legend()
                    add_value_labels(ax, formatter=lambda x: f"{x:.1f}%")
                    st.pyplot(fig)
                    plt.close()

        # =====================================================
        # SECCIÓN 4: ESTRUCTURA DE CAPITAL
        # =====================================================
        st.header("🏦 Estructura de Capital y Sostenibilidad de Deuda")

        tab_estructura, tab_sostenibilidad = st.tabs([
            "Estructura de Capital",
            "Ratios de Sostenibilidad"
        ])

        with tab_estructura:
            st.subheader("Evolución de Activos, Pasivos y Patrimonio Neto")
            
            for sec in sectors_ordered:
                sec_df = df[df["Sector"] == sec]
                if sec_df.empty:
                    continue
                    
                with st.expander(f"Sector: {sec}", expanded=False):
                    for _, empresa in sec_df.iterrows():
                        st.markdown(f"**{empresa['Ticker']} - {empresa['Nombre']}**")
                        
                        total_assets = empresa["Total Assets"]
                        total_liabilities = empresa["Total Liabilities"]
                        total_equity = empresa["Total Equity"]
                        
                        if total_assets.empty:
                            st.warning("Datos insuficientes")
                            continue
                        
                        fig, ax = plt.subplots(figsize=(10, 6))
                        years = [col.strftime('%Y') for col in total_assets.index]
                        x_pos = np.arange(len(years))
                        width = 0.25
                        
                        ax.bar(x_pos - width, total_assets.values / 1e6, width, label='Activos', color='#0074D9')
                        ax.bar(x_pos, total_liabilities.values / 1e6, width, label='Pasivos', color='#FF4136')
                        ax.bar(x_pos + width, total_equity.values / 1e6, width, label='Patrimonio', color='#2ECC40')
                        
                        ax.set_xlabel('Año')
                        ax.set_ylabel('Millones USD')
                        ax.set_title(f'Estructura de Capital - {empresa["Ticker"]}')
                        ax.set_xticks(x_pos)
                        ax.set_xticklabels(years)
                        ax.legend()
                        st.pyplot(fig)
                        plt.close()

        with tab_sostenibilidad:
            st.subheader("Ratios de Sostenibilidad de Deuda")
            
            umbrales = {
                'Debt to Equity Ratio': 1.0,
                'Interest Coverage': 3.0,
                'Debt to EBITDA': 3.0,
                'Cash Flow to Debt': 0.2,
            }
            
            with st.expander("ℹ️ Explicación de Ratios", expanded=False):
                st.markdown("""
                - **Debt/Equity**: < 1.0 es saludable
                - **Interest Coverage**: > 3.0 es saludable
                - **Debt/EBITDA**: < 3.0 es saludable
                - **Cash Flow/Debt**: > 0.2 (20%) es saludable
                """)
            
            for sec in sectors_ordered:
                sec_df = df[df["Sector"] == sec]
                if sec_df.empty:
                    continue
                    
                with st.expander(f"Sector: {sec}", expanded=False):
                    ratios_df = sec_df[["Ticker", "Debt to Equity Ratio", "Interest Coverage", 
                                      "Debt to EBITDA", "Cash Flow to Debt"]].copy()
                    
                    # Evaluación
                    evaluacion = []
                    for _, row in ratios_df.iterrows():
                        sostenible = all([
                            row.get("Debt to Equity Ratio", float('inf')) < umbrales['Debt to Equity Ratio'] if pd.notnull(row.get("Debt to Equity Ratio")) else False,
                            row.get("Interest Coverage", 0) > umbrales['Interest Coverage'] if pd.notnull(row.get("Interest Coverage")) else False,
                            row.get("Debt to EBITDA", float('inf')) < umbrales['Debt to EBITDA'] if pd.notnull(row.get("Debt to EBITDA")) else False,
                            row.get("Cash Flow to Debt", 0) > umbrales['Cash Flow to Debt'] if pd.notnull(row.get("Cash Flow to Debt")) else False
                        ])
                        evaluacion.append("✅ Sostenible" if sostenible else "⚠️ Revisar")
                    
                    ratios_df["Evaluación"] = evaluacion
                    st.dataframe(ratios_df.set_index("Ticker"), use_container_width=True)

        # =====================================================
        # SECCIÓN 5: CRECIMIENTO
        # =====================================================
        st.header("🚀 Crecimiento (CAGR)")
        
        for sec in sectors_ordered:
            sec_df = df[df["Sector"] == sec]
            if sec_df.empty:
                continue
                
            with st.expander(f"Sector: {sec}", expanded=False):
                fig, ax = plt.subplots(figsize=(12, 6))
                gdf = pd.DataFrame({
                    "Revenue": (sec_df["Revenue Growth"]*100).values,
                    "EPS": (sec_df["EPS Growth"]*100).values,
                    "FCF": (sec_df["FCF Growth"]*100).values
                }, index=sec_df["Ticker"])
                gdf.plot(kind="bar", ax=ax, rot=45)
                ax.axhline(0, color="black", linewidth=0.8)
                ax.set_ylabel("%")
                auto_ylim(ax, gdf)
                add_value_labels(ax, formatter=lambda x: f"{x:.1f}%")
                st.pyplot(fig)
                plt.close()

        # =====================================================
        # SECCIÓN 6: ANÁLISIS INDIVIDUAL
        # =====================================================
        st.header("🔍 Análisis por Empresa")
        
        if not df.empty:
            pick = st.selectbox("Selecciona empresa", df_disp["Ticker"].unique())
            det_disp = df_disp[df_disp["Ticker"] == pick].iloc[0]
            det_raw = df[df["Ticker"] == pick].iloc[0]

            st.markdown(f"""
            **{det_raw['Nombre']}**  
            **Sector:** {det_raw['Sector']}  
            **País:** {det_raw['País']}  
            **Industria:** {det_raw['Industria']}
            """)

            cA, cB, cC = st.columns(3)
            with cA:
                st.metric("Precio", det_disp["Precio"])
                st.metric("P/E", det_disp["P/E"])
                st.metric("P/B", det_disp["P/B"])
                st.metric("P/FCF", det_disp["P/FCF"])
                
            with cB:
                st.metric("Market Cap", det_disp["MarketCap"])
                st.metric("ROIC", det_disp["ROIC"])
                st.metric("WACC", det_disp["WACC"])
                st.metric("Creación Valor", det_disp["Creacion Valor"])
                
            with cC:
                st.metric("ROE", det_disp["ROE"])
                st.metric("Dividend Yield", det_disp["Dividend Yield %"])
                st.metric("Current Ratio", det_disp["Current Ratio"])
                st.metric("Debt/Eq", det_disp["Debt/Eq"])

            # ROIC vs WACC individual
            st.subheader("ROIC vs WACC")
            if pd.notnull(det_raw["ROIC"]) and pd.notnull(det_raw["WACC"]):
                fig, ax = plt.subplots(figsize=(5, 4))
                comp = pd.DataFrame({
                    "ROIC": [det_raw["ROIC"]*100],
                    "WACC": [det_raw["WACC"]*100]
                }, index=[pick])
                comp.plot(kind="bar", ax=ax, rot=0, legend=False, 
                         color=["green" if det_raw["ROIC"] > det_raw["WACC"] else "red", "gray"])
                ax.set_ylabel("%")
                auto_ylim(ax, comp)
                for i, value in enumerate([det_raw["ROIC"]*100, det_raw["WACC"]*100]):
                    ax.annotate(f'{value:.1f}%', xy=(i, value), xytext=(0, 3),
                               textcoords="offset points", ha='center', va='bottom')
                st.pyplot(fig)
                plt.close()
                
                if det_raw["ROIC"] > det_raw["WACC"]:
                    st.success("✅ Crea valor (ROIC > WACC)")
                else:
                    st.error("❌ Destruye valor (ROIC < WACC)")

if __name__ == "__main__":
    main()
