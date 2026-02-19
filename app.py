import streamlit as st
from fpdf import FPDF
import datetime

# --- 1. CORE LOGIC ENGINE ---
def calculate_roe_split(hq, dm, eb, champ, notified):
    """Calculates the split based on the 33/33/33 rule or 50/50 penalty."""
    if not notified:
        # We use standard text for the PDF to avoid encoding errors
        return 50.0, 50.0, "PENALTY: Failure to notify cross-geo counterpart (Mandatory 50/50)."
    
    stakeholders = [dm, eb, champ]
    hq_count = sum(1 for geo in stakeholders if geo == hq)
    
    if hq_count == 3:
        return 100.0, 0.0, "Full Alignment: All stakeholders are in the HQ Geo."
    
    hq_split = round(hq_count * 33.33)
    other_split = 100 - hq_split
    return hq_split, other_split, f"Standard Split: {hq_count}/3 stakeholders in HQ Geo."

# --- 2. PDF CERTIFICATE GENERATOR (Fixed for Unicode) ---
class ROECertificate(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 14)
        self.cell(0, 10, "OFFICIAL ROE RESOLUTION CERTIFICATE", ln=True, align="C")
        self.line(10, 20, 200, 20)
        self.ln(10)

def create_pdf_bytes(data):
    # We use Helvetica (standard font) to ensure no encoding crashes
    pdf = ROECertificate()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    
    # Account Details
    pdf.cell(0, 10, f"Date: {datetime.date.today()}", ln=True)
    pdf.cell(0, 10, f"Account Name: {data['name']}", ln=True)
    pdf.cell(0, 10, f"Lead AE Geo (HQ): {data['hq']}", ln=True)
    pdf.ln(5)
    
    # Stakeholder Grid
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 10, "Stakeholder Mapping:", ln=True)
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 8, f"- Decision Maker: {data['dm']}", ln=True)
    pdf.cell(0, 8, f"- Economic Buyer: {data['eb']}", ln=True)
    pdf.cell(0, 8, f"- Champion: {data['champ']}", ln=True)
    pdf.ln(10)
    
    # The Verdict
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, f"FINAL ALLOCATION: {data['hq_split']}% (HQ) / {data['other_split']}% (Cross-Geo)", ln=True)
    pdf.ln(5)
    pdf.set_font("Helvetica", "I", 11)
    # multi_cell handles long justification text
    pdf.multi_cell(0, 10, txt=f"Justification: {data['reason']}")
    
    return pdf.output()

# --- 3. WEB UI ---
st.set_page_config(page_title="RoE Resolver", page_icon="⚖️")

st.title("⚖️ RoE Dispute Resolver")
st.markdown("Enter deal details to generate a binding commission split certificate.")

with st.form("roe_form"):
    col1, col2 = st.columns(2)
    with col1:
        acc_name = st.text_input("HubSpot Account Name", placeholder="e.g. Deel")
        hq_geo = st.selectbox("Legal HQ Geo (Default AE)", ["AMER", "EMEA", "APAC", "ROW"])
    with col2:
        notified = st.checkbox("Was the other Geo notified immediately?", value=True)
    
    st.divider()
    st.subheader("Stakeholder Locations")
    c1, c2, c3 = st.columns(3)
    dm_loc = c1.selectbox("Decision Maker", ["AMER", "EMEA", "APAC", "ROW"])
    eb_loc = c2.selectbox("Economic Buyer", ["AMER", "EMEA", "APAC", "ROW"])
    ch_loc = c3.selectbox("Champion", ["AMER", "EMEA", "APAC", "ROW"])
    
    submit = st.form_submit_button("Calculate & Generate Certificate")

if submit:
    hq_s, ot_s, reason = calculate_roe_split(hq_geo, dm_loc, eb_loc, ch_loc, notified)
    
    # Display on screen (UI can still use emojis, PDF cannot)
    st.header(f"Result: {hq_s}% / {ot_s}% Split")
    if "PENALTY" in reason:
        st.error(f"⚠️ {reason}")
    else:
        st.success(f"✅ {reason}")
    
    # Prepare data for PDF
    report_data = {
        "name": acc_name, "hq": hq_geo, "dm": dm_loc, 
        "eb": eb_loc, "champ": ch_loc, "hq_split": hq_s, 
        "other_split": ot_s, "reason": reason
    }
    
    try:
        pdf_bytes = create_pdf_bytes(report_data)
        st.download_button(
            label="📄 Download Signed Resolution (PDF)",
            data=pdf_bytes,
            file_name=f"RoE_Resolution_{acc_name}.pdf",
            mime="application/pdf"
        )
    except Exception as e:
        st.error(f"Error generating PDF: {e}")
