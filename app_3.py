import streamlit as st
import requests
from bs4 import BeautifulSoup
import pandas as pd
import re

# ----------------- Helper Functions -----------------
def clean_domain(domain: str) -> str:
    """Remove http(s), www, and extra spaces to keep only domain.com"""
    domain = domain.strip().lower()
    domain = re.sub(r"^https?://", "", domain)   # remove http:// or https://
    domain = re.sub(r"^www\.", "", domain)       # remove www.
    domain = domain.split("/")[0]                # remove any path
    return domain

def get_csrf_token(session):
    """Fetch a fresh CSRF token from the homepage."""
    home = session.get("https://linkdetective.pro/")
    soup = BeautifulSoup(home.text, "html.parser")
    token_input = soup.find("input", {"name": "_token"})
    if token_input:
        return token_input["value"]
    return session.cookies.get("XSRF-TOKEN")

def fetch_domain_data(session, csrf_token, domain_name):
    """Fetch domain stats data."""
    payload = {
        "draw": 5,
        "start": 0,
        "length": 50,
        "_token": csrf_token,
        "domains[]": domain_name,
        "buttons": "true"
    }
    resp = session.post("https://linkdetective.pro/api/domains", data=payload)

    if resp.status_code == 419 or "invalid" in resp.text.lower():
        csrf_token = get_csrf_token(session)
        payload["_token"] = csrf_token
        resp = session.post("https://linkdetective.pro/api/domains", data=payload)

    try:
        return resp.json()
    except ValueError:
        return None

# ----------------- Streamlit UI -----------------
st.title("🔎 Domain Info & Reseller Lookup")

# User input
user_input = st.text_input("Enter a domain (e.g. google.com, https://yahoo.com, www.amazon.com):")
if st.button("Fetch Info") and user_input:
    domain = clean_domain(user_input)

    session = requests.Session()
    csrf_token = get_csrf_token(session)
    data = fetch_domain_data(session, csrf_token, domain)

    if not data:
        st.error("❌ Failed to fetch data. Please try again.")
    else:
        # ---------- First Table: Domain Stats ----------
        st.subheader("🌍 Domain Stats")
        domain_stats = []
        for row in data.get("data", []):
            domain_stats.append({
                "Domain": row.get("Domain"),
                "Price": row.get("Price"),
                "DR": row.get("DR"),
                "RefDomains": row.get("RefDomains"),
                "Backlinks": row.get("Backlinks"),
                "Traffic": row.get("Traffic"),
                "Country": row.get("Country"),
            })

        if domain_stats:
            df_stats = pd.DataFrame(domain_stats)
            st.table(df_stats)
        else:
            st.warning("⚠️ No domain stats found.")

        # ---------- Second Table: Reseller Info ----------
        st.subheader("💼 Reseller Info")
        sellers_by_domain = data.get("sellers", [])
        domain_info = [row.get("Domain") for row in data.get("data", [])]

        reseller_list = []
        for i, sellers in enumerate(sellers_by_domain):
            dom = domain_info[i] if i < len(domain_info) else domain
            for s in sellers:
                reseller_list.append({
                    "Domain": dom,
                    "Contact": s.get("contacts"),
                    "Price": f"${s.get('price')}",  # ensure $ symbol
                    "Date": s.get("date")
                })

        if reseller_list:
            df_resellers = pd.DataFrame(reseller_list)
            st.table(df_resellers)
        else:
            st.warning("⚠️ No resellers found.")
