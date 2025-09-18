"""
Turkish T.C. ID Verification App (Hardened & Axis-Compatible)
============================================================

A Streamlit application for legally verifying Turkish T.C. ID numbers using 
Turkey's official NVI KPSPublic SOAP service with Axis-compatible semantics.

INSTALLATION:
    pip install -r requirements.txt
    streamlit run app.py

LEGAL NOTICE:
    This tool verifies a TCKN you provide. It does not discover or guess TCKNs.
    Use only with a lawful basis and the data subject's consent.
    No data persistence.

Author: AI Assistant
Version: 2.0 (Hardened) - English Interface
"""

import streamlit as st
import zeep
from zeep.transports import Transport
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import requests
import re
from typing import Tuple, Optional
import logging
import time

# Configure logging (no PII in logs)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="Turkish T.C. ID Verification",
    page_icon="🇹🇷",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Constants
CITIZEN_WSDL_URL = "https://tckimlik.nvi.gov.tr/Service/KPSPublic.asmx?WSDL"
FOREIGNER_WSDL_URL = "https://tckimlik.nvi.gov.tr/Service/KPSPublicYabanciDogrula.asmx?WSDL"
CITIZEN_SOAP_ACTION = "http://tckimlik.nvi.gov.tr/WS/TCKimlikNoDogrula"
FOREIGNER_SOAP_ACTION = "http://tckimlik.nvi.gov.tr/WS/YabanciKimlikNoDogrula"

# Enhanced Turkish character mapping for uppercase conversion
TURKISH_UPPERCASE_MAP = {
    'i': 'İ', 'ı': 'I', 'ğ': 'Ğ', 'ü': 'Ü', 
    'ş': 'Ş', 'ö': 'Ö', 'ç': 'Ç', 'â': 'Â', 
    'î': 'Î', 'û': 'Û'
}

def tr_upper(text: str) -> str:
    """
    Convert Turkish text to uppercase with proper character mapping.
    Sanitizes input and handles invisible whitespace.
    
    Args:
        text: Input text to convert
        
    Returns:
        Text converted to Turkish uppercase
    """
    if not text:
        return text
    
    # Sanitize input - strip and reject invisible whitespace
    text = text.strip()
    if not text:
        return text
    
    # Apply Turkish-specific character mappings first
    for lowercase, uppercase in TURKISH_UPPERCASE_MAP.items():
        text = text.replace(lowercase, uppercase)
    
    # Convert to uppercase
    text = text.upper()
    
    return text

def tckn_checksum_ok(tckn: str) -> Tuple[bool, str]:
    """
    Validate Turkish T.C. ID number using checksum algorithm.
    Sanitizes input and performs comprehensive validation.
    
    Args:
        tckn: T.C. ID number as string
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not tckn:
        return False, "T.C. ID number cannot be empty"
    
    # Sanitize input
    tckn = tckn.strip()
    if not tckn:
        return False, "T.C. ID number cannot be empty"
    
    # Check if all characters are digits
    if not tckn.isdigit():
        return False, "T.C. ID number must contain only digits"
    
    # Check length
    if len(tckn) != 11:
        return False, "T.C. ID number must be 11 digits"
    
    # Check first digit (cannot be 0)
    if tckn[0] == '0':
        return False, "T.C. ID number first digit cannot be 0"
    
    # Check last digit (must be even)
    if int(tckn[10]) % 2 != 0:
        return False, "T.C. ID number last digit must be even"
    
    # Convert to integers for calculations
    digits = [int(d) for d in tckn]
    
    # Calculate d10: ((sum of odd positions) * 7 - (sum of even positions)) mod 10
    odd_sum = sum(digits[i] for i in range(0, 9, 2))  # positions 1,3,5,7,9 (0-indexed)
    even_sum = sum(digits[i] for i in range(1, 9, 2))  # positions 2,4,6,8 (0-indexed)
    d10 = (odd_sum * 7 - even_sum) % 10
    
    # Calculate d11: (sum of first 10 digits) mod 10
    d11 = sum(digits[:10]) % 10
    
    # Validate checksum
    if digits[9] != d10:
        return False, f"T.C. ID number checksum error: expected d10={d10}, found={digits[9]}"
    
    if digits[10] != d11:
        return False, f"T.C. ID number checksum error: expected d11={d11}, found={digits[10]}"
    
    return True, ""

def get_client(wsdl_url: str, endpoint_override: Optional[str] = None) -> zeep.Client:
    """
    Create a SOAP client with retry and timeout configuration.
    Supports endpoint override for Axis compatibility.
    
    Args:
        wsdl_url: WSDL endpoint URL
        endpoint_override: Optional endpoint override URL
        
    Returns:
        Configured zeep SOAP client
    """
    # Configure retry strategy with improved settings
    retry_strategy = Retry(
        total=3,
        backoff_factor=0.4,
        status_forcelist=[500, 502, 503, 504],
    )
    
    # Create HTTP adapter with retry
    adapter = HTTPAdapter(max_retries=retry_strategy)
    
    # Create transport with 6s timeout
    transport = Transport(timeout=6)
    transport.session.mount("http://", adapter)
    transport.session.mount("https://", adapter)
    
    # Create zeep client
    client = zeep.Client(wsdl_url, transport=transport)
    
    # Apply endpoint override if provided (Axis compatibility)
    if endpoint_override:
        client.service._binding_options["address"] = endpoint_override
        # Update Host header to maintain compatibility
        transport.session.headers.update({"Host": "tckimlik.nvi.gov.tr"})
    
    return client

def verify_tckn_citizen(tckn: str, ad: str, soyad: str, dogum_yili: int, 
                       endpoint_override: Optional[str] = None) -> Tuple[bool, str, Optional[Exception]]:
    """
    Verify Turkish citizen using NVI KPSPublic service with Axis compatibility.
    
    Args:
        tckn: T.C. ID number
        ad: First name
        soyad: Last name
        dogum_yili: Birth year
        endpoint_override: Optional endpoint override URL
        
    Returns:
        Tuple of (is_verified, message, exception_if_any)
    """
    try:
        client = get_client(CITIZEN_WSDL_URL, endpoint_override)
        
        # Sanitize and convert names to Turkish uppercase
        ad_upper = tr_upper(ad.strip())
        soyad_upper = tr_upper(soyad.strip())
        
        # Call SOAP service with proper type casting
        result = client.service.TCKimlikNoDogrula(
            TCKimlikNo=int(tckn),
            Ad=ad_upper,
            Soyad=soyad_upper,
            DogumYili=int(dogum_yili)
        )
        
        if result:
            return True, "✅ Verified successfully.", None
        else:
            return False, "❌ Information could not be verified.", None
            
    except Exception as e:
        logger.error("Citizen verification error occurred")
        return False, "Network or service error occurred.", e

def verify_yabanci(kimlik_no: str, ad: str, soyad: str, 
                   dogum_gun: int, dogum_ay: int, dogum_yil: int,
                   endpoint_override: Optional[str] = None) -> Tuple[bool, str, Optional[Exception]]:
    """
    Verify foreigner using NVI KPSPublicYabanciDogrula service with Axis compatibility.
    
    Args:
        kimlik_no: Foreign ID number
        ad: First name
        soyad: Last name
        dogum_gun: Birth day
        dogum_ay: Birth month
        dogum_yil: Birth year
        endpoint_override: Optional endpoint override URL
        
    Returns:
        Tuple of (is_verified, message, exception_if_any)
    """
    try:
        client = get_client(FOREIGNER_WSDL_URL, endpoint_override)
        
        # Sanitize and convert names to Turkish uppercase
        ad_upper = tr_upper(ad.strip())
        soyad_upper = tr_upper(soyad.strip())
        
        # Call SOAP service with proper type casting
        result = client.service.YabanciKimlikNoDogrula(
            KimlikNo=int(kimlik_no),
            Ad=ad_upper,
            Soyad=soyad_upper,
            DogumGun=int(dogum_gun),
            DogumAy=int(dogum_ay),
            DogumYil=int(dogum_yil)
        )
        
        if result:
            return True, "✅ Verified successfully.", None
        else:
            return False, "❌ Information could not be verified.", None
            
    except Exception as e:
        logger.error("Foreigner verification error occurred")
        return False, "Network or service error occurred.", e

def main():
    """Main application function."""
    
    # Initialize session state for button debounce
    if 'last_click_ts' not in st.session_state:
        st.session_state.last_click_ts = 0
    
    # Header
    st.title("🇹🇷 Turkish T.C. ID Verification")
    st.markdown("""
    This application is designed to legally verify Turkish T.C. ID numbers using 
    Turkey's official NVI KPSPublic SOAP service.
    """)
    
    # Sidebar for endpoint override
    with st.sidebar:
        st.subheader("🔧 Advanced Settings")
        endpoint_override = st.text_input(
            "Endpoint Override (Optional)",
            placeholder="https://example.com/Service.asmx",
            help="Endpoint override URL for Axis compatibility"
        )
        
        if endpoint_override:
            st.info(f"Endpoint override active: {endpoint_override}")
    
    # Legal notice
    with st.expander("📋 Legal & Privacy Notice", expanded=True):
        st.markdown("""
        **IMPORTANT LEGAL WARNING:**
        
        - This tool verifies the TCKN you provide. It does not discover or guess TCKNs.
        - Use only with lawful basis and data subject's consent.
        - No data persistence.
        - This application is for verification purposes only, not for finding/discovering personal information
        - Responsible use in compliance with Turkish law is required
        - Must act in accordance with personal data protection laws
        - This service should only be used to verify existing information
        - Unauthorized access or misuse is prohibited
        
        By using this application, you agree to the above terms.
        """)
        
        consent = st.checkbox(
            "I have read and accept the above legal terms",
            value=False,
            key="consent"
        )
    
    if not consent:
        st.warning("⚠️ You must accept the legal terms to continue.")
        st.stop()
    
    # Verification mode selection
    st.subheader("Verification Type")
    verification_mode = st.radio(
        "Select verification type:",
        ["Turkish Citizen", "Foreign ID Number"],
        key="verification_mode"
    )
    
    st.divider()
    
    if verification_mode == "Turkish Citizen":
        st.subheader("Turkish Citizen Verification")
        
        col1, col2 = st.columns(2)
        
        with col1:
            tckn = st.text_input(
                "T.C. ID Number",
                placeholder="11-digit T.C. ID Number",
                max_chars=11,
                key="tckn"
            )
            
            ad = st.text_input(
                "First Name",
                placeholder="Your first name",
                key="ad"
            )
        
        with col2:
            soyad = st.text_input(
                "Last Name",
                placeholder="Your last name",
                key="soyad"
            )
            
            dogum_yili = st.number_input(
                "Birth Year",
                min_value=1900,
                max_value=2024,
                value=1990,
                key="dogum_yili"
            )
        
        # Validate inputs with debounce
        current_time = time.time()
        button_disabled = not consent or (current_time - st.session_state.last_click_ts < 2)
        
        if st.button("🔍 Verify", key="verify_citizen", disabled=button_disabled):
            if not consent:
                st.warning("⚠️ Please accept the legal terms first.")
            elif current_time - st.session_state.last_click_ts < 2:
                st.warning("⚠️ Please wait 2 seconds.")
            else:
                st.session_state.last_click_ts = current_time
                
                if not all([tckn, ad, soyad]):
                    st.error("❌ Please fill in all fields.")
                else:
                    # Validate TCKN format and checksum
                    is_valid_tckn, tckn_error = tckn_checksum_ok(tckn)
                    if not is_valid_tckn:
                        st.error(f"❌ {tckn_error}")
                    else:
                        # Show loading
                        with st.spinner("Verifying..."):
                            is_verified, message, exception = verify_tckn_citizen(
                                tckn, ad, soyad, dogum_yili, endpoint_override
                            )
                            
                            if is_verified:
                                st.success(message)
                            else:
                                st.error(message)
                                
                                # Show advanced error details if available
                                if exception:
                                    with st.expander("🔧 Advanced Error Details"):
                                        st.exception(exception)
    
    else:  # Foreigner verification
        st.subheader("Foreign ID Number Verification")
        
        col1, col2 = st.columns(2)
        
        with col1:
            kimlik_no = st.text_input(
                "ID Number",
                placeholder="ID number",
                key="kimlik_no"
            )
            
            ad = st.text_input(
                "First Name",
                placeholder="Your first name",
                key="ad_foreigner"
            )
        
        with col2:
            soyad = st.text_input(
                "Last Name",
                placeholder="Your last name",
                key="soyad_foreigner"
            )
            
            col_day, col_month, col_year = st.columns(3)
            with col_day:
                dogum_gun = st.number_input("Day", min_value=1, max_value=31, value=1, key="dogum_gun")
            with col_month:
                dogum_ay = st.number_input("Month", min_value=1, max_value=12, value=1, key="dogum_ay")
            with col_year:
                dogum_yil = st.number_input("Year", min_value=1900, max_value=2024, value=1990, key="dogum_yil")
        
        # Validate inputs with debounce
        current_time = time.time()
        button_disabled = not consent or (current_time - st.session_state.last_click_ts < 2)
        
        if st.button("🔍 Verify (Foreign)", key="verify_foreigner", disabled=button_disabled):
            if not consent:
                st.warning("⚠️ Please accept the legal terms first.")
            elif current_time - st.session_state.last_click_ts < 2:
                st.warning("⚠️ Please wait 2 seconds.")
            else:
                st.session_state.last_click_ts = current_time
                
                if not all([kimlik_no, ad, soyad]):
                    st.error("❌ Please fill in all fields.")
                elif not kimlik_no.strip().isdigit():
                    st.error("❌ ID Number must contain only digits.")
                elif len(kimlik_no.strip()) != 11:
                    st.error("❌ ID Number must be 11 digits.")
                else:
                    # Show loading
                    with st.spinner("Verifying..."):
                        is_verified, message, exception = verify_yabanci(
                            kimlik_no, ad, soyad, dogum_gun, dogum_ay, dogum_yil, endpoint_override
                        )
                        
                        if is_verified:
                            st.success(message)
                        else:
                            st.error(message)
                            
                            # Show advanced error details if available
                            if exception:
                                with st.expander("🔧 Advanced Error Details"):
                                    st.exception(exception)
    
    # Footer
    st.divider()
    st.markdown("""
    <div style='text-align: center; color: #666; font-size: 0.8em;'>
        This application is developed using the Republic of Turkey NVI KPSPublic SOAP service.<br>
        For verification purposes only. Legal usage responsibility belongs to the user.
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main()
