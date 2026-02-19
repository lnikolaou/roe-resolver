import streamlit as st
from fpdf import FPDF
import datetime
import requests

# --- HUB SPOT INTEGRATION ---
HS_ACCESS_TOKEN = st.secrets.get("HS_ACCESS_TOKEN", "YOUR_HUB_TOKEN")

def fetch_hubspot_deal_data(deal_id):
    """Fetches deal and associated contact locations from HubSpot."""
    headers = {"Authorization": f"Bearer {HS_ACCESS_TOKEN}"}
    url = f"https://api.hubapi.com/crm/v3/objects/deals/{deal_id}/associations/contacts"
    
    # Defaults if API fails or no contacts found
    locations = {"DM": "AMER", "EB": "AMER", "CHAMP": "AMER", "name": "Unknown Account"}
    
    try:
        # Get Deal Name
        d_url = f"https://api.hubapi.com/crm/v3/objects/deals/{deal_id}?properties=dealname"
        d_data = requests.get(d_url, headers=headers).json()
        locations["name"] = d_data.get('properties', {}).get('dealname', 'Unknown Account')

        # Get Contacts
        resp = requests.get(url, headers=headers).json()
        contact_ids = [res['id'] for res in resp.get('results', [])]
        
        for cid in contact_ids:
            c_url = f"https://api.hubapi.com/crm/v3/objects/contacts/{cid}?properties=jobtitle,country"
            c_data = requests.get(c_url, headers=headers).json().get('properties', {})
            
            job = c_data.get('jobtitle', '').lower()
            country = c_data.get('country', 'USA')
            
            # Simple Mapping Logic
            geo = "EMEA" if country in ["Israel", "UK", "France", "Germany", "United Kingdom"] else "AMER"
            
            if any(x in job for x in ["vp", "director", "head"]): locations["DM"] = geo
            elif any(x in job for x in ["finance", "cfo", "procurement"]): locations["EB"] = geo
            else: locations["CHAMP"] = geo
            
        return locations
    except:
        return locations

# --- LOGIC ENGINE ---
def calculate_roe_split(hq, dm, eb, champ, notified):
    if not notified:
        return 50.0, 50.0, "PENALTY: Failure to notify counterpart (Mandatory 50/50)."
    
    geos = [dm, eb, champ]
    hq_count = sum(1 for g in geos if g == hq)
    
    if hq_count == 3:
        return 100.0, 0.0, "Full Alignment: All stakeholders in HQ Geo."
    
    hq_split = round(hq_count * 33.33)
    return hq_split, 100 - hq_split, f"Standard Split: {hq_count}/3 stakeholders in HQ."

# --- PDF GENERATOR (Fixed Binary Output) ---
class ROECertificate(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 14)
        self.cell(0, 10, "OFFICIAL ROE RESOLUTION CERTIFICATE", ln=True, align="C")
        self.line(10, 20, 200, 20)
        self.ln(10)

def create_pdf_bytes(data):
    pdf = ROECertificate()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    
    pdf.cell(0, 10, f"Date: {datetime.date.today()}", ln=True)
    pdf.cell(0, 10, f"Account: {data['name']}", ln=True)
    pdf.cell(0, 10, f"Lead HQ: {data['hq']}", ln=True)
    pdf.ln(5)
    
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 10, "Stakeholder Mapping:", ln=True)
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 8, f"- DM: {data['dm']}", ln=True)
    pdf.cell(0, 8, f"- EB: {data['eb']}", ln=True)
    pdf.cell(0, 8, f"- Champ: {data['champ']}", ln=True)
    pdf.ln(10)
    
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, f"FINAL ALLOCATION: {data['hq_split']}% / {data['other_split']}%", ln=True)
    pdf.ln(5)
    pdf.set_font("Helvetica", "I", 11)
    pdf.multi_cell(0, 10, txt=f"Justification: {data['reason']}")
    
    # THE FIX: Explicitly convert bytearray to bytes
    return bytes(pdf.output())

# --- UI ---
st.set_page_config(page_title="RoE Resolver", page_icon="⚖️")
st.title("⚖️ Automated RoE Resolver")

deal_id = st.text_input("Enter HubSpot Deal ID (e.g., 123456789)")

if deal_id:
    with st.spinner("Fetching data..."):
        auto_data = fetch_hubspot_deal_data(deal_id)
        
        st.success(f"Connected to: {auto_data['name']}")
        
        hq_geo = st.selectbox("Legal HQ Geo", ["AMER", "EMEA", "APAC", "ROW"], index=0)
        notified = st.checkbox("Immediate Notification Given?", value=True)
        
        options = ["AMER", "EMEA", "APAC", "ROW"]
        dm_loc = st.selectbox("DM Location", options, index=options.index(auto_data["DM"]))
        eb_loc = st.selectbox("EB Location", options, index=options.index(auto_data["EB"]))
        ch_loc = st.selectbox("Champ Location", options, index=options.index(auto_data["CHAMP"]))

        if st.button("Generate & Download Certificate"):
            hq_s, ot_s, reason = calculate_roe_split(hq_geo, dm_loc, eb_loc, ch_loc, notified)
            
            report_data = {
                "name": auto_data['name'], "hq": hq_geo, "dm": dm_loc, 
                "eb": eb_loc, "champ": ch_loc, "hq_split": hq_s, 
                "other_split": ot_s, "reason": reason
            }
            
            pdf_output = create_pdf_bytes(report_data)
            
            st.metric("Final Split", f"{hq_s}% / {ot_s}%")
            st.download_button(
                label="📄 Download PDF Certificate",
                data=pdf_output,
                file_name=f"RoE_{deal_id}.pdf",
                mime="application/pdf"
            )
