import streamlit as st
import pandas as pd
from datetime import date
from supabase import create_client

sb = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
st.title("Gastos do mês")

with st.form("novo", clear_on_submit=True):
    item = st.text_input("Item")
    valor = st.number_input("Valor (R$)", min_value=0.0, step=0.5)
    dia = st.date_input("Data", date.today())
    if st.form_submit_button("Adicionar") and item:
        sb.table("gastos").insert(
            {"data": str(dia), "item": item, "valor": valor}
        ).execute()
        st.rerun()

dados = sb.table("gastos").select("*").execute().data
df = pd.DataFrame(dados, columns=["id", "data", "item", "valor"])
df["data"] = pd.to_datetime(df["data"])
df["valor"] = df["valor"].astype(float)

hoje = date.today()
mes = df[(df["data"].dt.month == hoje.month) & (df["data"].dt.year == hoje.year)]
st.metric("Total do mês", f"R$ {mes['valor'].sum():.2f}")
st.dataframe(mes.sort_values("data", ascending=False).drop(columns="id"),
             use_container_width=True)
