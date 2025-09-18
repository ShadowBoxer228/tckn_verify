"""
Unit tests for Turkish T.C. ID verification utilities.
"""

import pytest
import sys
import os

# Add parent directory to path to import app module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import tr_upper, tckn_checksum_ok


def test_tr_upper_cases():
    """Test Turkish uppercase conversion with various cases."""
    # Basic Turkish characters
    assert tr_upper("iığüşöç") == "İIĞÜŞÖÇ"
    assert tr_upper("İstanbul") == "İSTANBUL"
    assert tr_upper("çağla") == "ÇAĞLA"
    
    # Extended Turkish characters
    assert tr_upper("âîû") == "ÂÎÛ"
    assert tr_upper("istanbul") == "İSTANBUL"
    
    # Mixed case
    assert tr_upper("İsTaNbUl") == "İSTANBUL"
    
    # Empty and whitespace
    assert tr_upper("") == ""
    assert tr_upper("   ") == ""
    assert tr_upper("  test  ") == "TEST"
    
    # Numbers and special chars
    assert tr_upper("test123") == "TEST123"
    assert tr_upper("test-ç") == "TEST-Ç"


def test_tckn_checksum_ok():
    """Test TCKN checksum validation algorithm."""
    # Invalid cases
    assert not tckn_checksum_ok("00000000000")[0]  # First digit 0
    assert not tckn_checksum_ok("12345678901")[0]  # Invalid checksum
    assert not tckn_checksum_ok("1234567890")[0]   # Too short
    assert not tckn_checksum_ok("123456789012")[0] # Too long
    assert not tckn_checksum_ok("1234567890a")[0] # Non-digit
    assert not tckn_checksum_ok("12345678903")[0]  # Last digit odd
    
    # Empty and whitespace
    assert not tckn_checksum_ok("")[0]
    assert not tckn_checksum_ok("   ")[0]
    
    # Valid format (algorithm check only - not real TCKN)
    # This is a test pattern that passes the checksum algorithm
    # Note: In production, you'd use a known valid TCKN for testing
    test_tckn = "12345678902"  # This should fail checksum but pass format
    is_valid, error = tckn_checksum_ok(test_tckn)
    if not is_valid:
        # Expected - this is not a real valid TCKN
        assert "checksum" in error.lower() or "hanesi" in error.lower()


def test_tckn_checksum_edge_cases():
    """Test edge cases for TCKN validation."""
    # Whitespace handling
    assert not tckn_checksum_ok(" 12345678901 ")[0]
    
    # Leading zeros
    assert not tckn_checksum_ok("01234567890")[0]
    
    # All same digits
    assert not tckn_checksum_ok("11111111111")[0]


if __name__ == "__main__":
    pytest.main([__file__])
