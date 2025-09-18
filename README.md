# Turkish T.C. ID Verification App (Hardened & Axis-Compatible)

A Streamlit application for legally verifying Turkish T.C. ID numbers using Turkey's official NVI KPSPublic SOAP service with Axis-compatible semantics. **Now with English interface!**

## Features

- ✅ **Axis Compatibility**: Full compatibility with Java Axis stubs
- ✅ **Endpoint Override**: Support for custom endpoint URLs
- ✅ **Enhanced Security**: Input sanitization and PII protection
- ✅ **Turkish Uppercase**: Proper Turkish character mapping
- ✅ **TCKN Validation**: Local checksum validation before SOAP calls
- ✅ **Transport Resilience**: Retry logic and timeout handling
- ✅ **Rate Limiting**: Button debounce to prevent spam
- ✅ **Legal Compliance**: Required consent gate and legal notices

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
streamlit run app.py
```

The app will be available at `http://localhost:8501`

## Docker Usage

```bash
docker build -t tckn-verifier .
docker run -p 8501:8501 tckn-verifier
```

## Testing

```bash
pytest tests/test_utils.py
```

## Legal Notice

⚠️ **IMPORTANT**: This tool verifies a TCKN you provide. It does not discover or guess TCKNs.
- Use only with a lawful basis and the data subject's consent.
- No data persistence.
- This application is for verification purposes only, not for finding/discovering personal information.

## Technical Details

- **SOAP Endpoints**: 
  - Citizens: `https://tckimlik.nvi.gov.tr/Service/KPSPublic.asmx?WSDL`
  - Foreigners: `https://tckimlik.nvi.gov.tr/Service/KPSPublicYabanciDogrula.asmx?WSDL`
- **SOAP Actions**: Properly configured for Axis compatibility
- **Transport**: 6s timeout with retry logic (3 attempts, 0.4s backoff)
- **Validation**: Local TCKN checksum validation before network calls

## Architecture

The app is modular with testable helper functions:
- `tr_upper()`: Turkish uppercase conversion
- `tckn_checksum_ok()`: TCKN validation algorithm
- `get_client()`: SOAP client factory with endpoint override
- `verify_tckn_citizen()`: Citizen verification
- `verify_yabanci()`: Foreigner verification
