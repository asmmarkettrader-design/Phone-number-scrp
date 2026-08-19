import os
import re
import time
import random
import streamlit as st
import pandas as pd
from playwright.sync_api import sync_playwright

# ---------------------------------------------------------
# STREAMLIT CLOUD SETUP: Playwright Install
# ---------------------------------------------------------
@st.cache_resource
def install_playwright():
    """Streamlit server par Playwright aur uske browsers install karne ke liye"""
    os.system("playwright install chromium")
    os.system("playwright install-deps chromium")

install_playwright()

# ---------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------

def clean_pakistan_number(raw_phone: str) -> str:
    """Pakistani numbers ko standard +92 format mein convert karta hai"""
    digits = re.sub(r'\D', '', raw_phone)
    if digits.startswith('92'):
        digits = digits[2:]
    elif digits.startswith('0'):
        digits = digits[1:]
        
    if len(digits) == 10:
        return f"+92{digits}"
    return None

def generate_vcf(contacts: list) -> str:
    """Contacts list ko standard vCard format (.vcf) mein convert karta hai"""
    vcf_content = []
    for contact in contacts:
        name = contact.get('Business Name', 'Business Contact')
        phone = contact.get('Phone Number', '')
        email = contact.get('Email', '')
        
        if phone and phone != "Not Found":
            vcf_entry = (
                "BEGIN:VCARD\n"
                "VERSION:3.0\n"
                f"FN:{name}\n"
                f"TEL;TYPE=CELL,VOICE:{phone}\n"
            )
            if email and email != "Not Found":
                vcf_entry += f"EMAIL;TYPE=INTERNET:{email}\n"
            
            vcf_entry += "END:VCARD\n"
            vcf_content.append(vcf_entry)
            
    return "".join(vcf_content)

# ---------------------------------------------------------
# SCRAPING ENGINE (Playwright)
# ---------------------------------------------------------

def scrape_leads(city: str, query_type: str, max_results: int = 15):
    """Google Search se businesses ki details scrape karta hai"""
    search_query = f"{query_type} in {city}"
    extracted_data = []

    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=random.choice(user_agents),
            viewport={"width": 1280, "height": 800}
        )
        page = context.new_page()

        url = f"https://www.google.com/search?q={search_query.replace(' ', '+')}&tbm=lcl"
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            time.sleep(random.uniform(3.0, 5.0)) # Bot detection se bachne ke liye delay

            cards = page.locator('div.VkpGBb, div.uVsjvd').all()

            for card in cards[:max_results]:
                try:
                    name_elem = card.locator('div.qBF1Pd, div.fontHeadlineSmall').first
                    name = name_elem.inner_text() if name_elem.count() > 0 else "Unknown Business"
                    card_text = card.inner_text()
                    
                    # Phone Number Extraction
                    phone_match = re.search(r'(?:\+92|0092|0)?\s?[3]\d{2}[\s-]?\d{7}|(?:\+92|0092|0)?\s?[5]\d{1,2}[\s-]?\d{6,7}', card_text)
                    standard_num = clean_pakistan_number(phone_match.group(0)) if phone_match else "Not Found"
                    
                    # Email Extraction (Regex)
                    email_match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', card_text)
                    email = email_match.group(0) if email_match else "Not Found"
                    
                    # Data list mein add karna (agar phone ya email mein se koi ek cheez ho)
                    if standard_num != "Not Found" or email != "Not Found":
                        extracted_data.append({
                            "City": city,
                            "Business Name": name.strip(),
                            "Phone Number": standard_num,
                            "Email": email
                        })
                except Exception as e:
                    continue
        except Exception as e:
            st.error(f"Scraping error in {city}: {e}")
            
        finally:
            browser.close()
        
    return extracted_data

# ---------------------------------------------------------
# STREAMLIT UI & DASHBOARD
# ---------------------------------------------------------

st.set_page_config(page_title="B2B Lead Scraper Pro", page_icon="🎯", layout="wide")

# -- Sidebar Settings --
with st.sidebar:
    st.header("⚙️ Scraping Settings")
    cities_input = st.text_area("🏙️ Shehar (Comma lagayein)", value="Talagang, Rawalpindi, Lahore")
    business_category = st.text_input("🏢 Business Keyword", value="Hardware Stores")
    max_leads_per_city = st.slider("📊 Max Leads (Har shehar ki)", min_value=5, max_value=50, value=15)
    
    start_btn = st.button("🚀 Start Scraping", use_container_width=True, type="primary")
    
    st.markdown("---")
    st.info("💡 **Tip:** Google listings par emails thori kam hoti hain. Scraper apna best try karega extract karne ki.")

# -- Main Page --
st.title("🎯 B2B Lead Generator Pro")
st.markdown("Google Search se Phone Numbers aur Emails extract karein aur sidha Mobile Contacts ya Email Marketing List mein convert karein.")

if start_btn:
    cities = [c.strip() for c in cities_input.split(",") if c.strip()]
    all_contacts = []

    progress_bar = st.progress(0)
    status_text = st.empty()

    for idx, city in enumerate(cities):
        status_text.info(f"🔄 Data nikal raha hai: **{city}** se...")
        results = scrape_leads(city, business_category, max_leads_per_city)
        all_contacts.extend(results)
        
        time.sleep(random.uniform(2.0, 4.0)) # Server IP block se bachne ke liye delay
        progress_bar.progress((idx + 1) / len(cities))

    status_text.success("✅ Scraping Mukammal (Completed)!")

    if all_contacts:
        df = pd.DataFrame(all_contacts)
        
        # Calculate Metrics
        total_leads = len(df)
        total_phones = len(df[df['Phone Number'] != 'Not Found'])
        total_emails = len(df[df['Email'] != 'Not Found'])
        
        # Display Metrics
        col1, col2, col3 = st.columns(3)
        col1.metric("📌 Kul Leads", total_leads)
        col2.metric("📱 Phone Numbers", total_phones)
        col3.metric("✉️ Emails Found", total_emails)
        
        st.subheader("📋 Live Data Preview")
        st.dataframe(df, use_container_width=True)

        st.markdown("---")
        st.subheader("📥 Data Download Karein")
        
        # Download Buttons Row
        d_col1, d_col2, d_col3 = st.columns(3)
        
        # 1. Pura Data (CSV)
        with d_col1:
            csv_data = df.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="📊 Pura Data (CSV)",
                data=csv_data,
                file_name="all_scraped_leads.csv",
                mime="text/csv",
                use_container_width=True
            )
            
        # 2. VCF Contacts (For Mobile)
        with d_col2:
            vcf_data = generate_vcf(all_contacts)
            st.download_button(
                label="📱 Contacts (.VCF)",
                data=vcf_data,
                file_name="mobile_contacts.vcf",
                mime="text/vcard",
                use_container_width=True
            )
            
        # 3. Email List (Sirf Emails)
        with d_col3:
            emails_only_df = df[df['Email'] != 'Not Found'][['Business Name', 'Email']]
            email_csv = emails_only_df.to_csv(index=False).encode('utf-8')
            
            st.download_button(
                label="✉️ Email List (CSV)",
                data=email_csv,
                file_name="email_marketing_list.csv",
                mime="text/csv",
                use_container_width=True,
                disabled=(total_emails == 0) # Agar email nahi mili toh button disable
            )
    else:
        st.warning("⚠️ Koi data extract nahi hua. Shayad in shehron mein yeh business nahi hai, ya Google ne block kar diya.")
