"""A small legacy CRM extract used for UAT (masked) and the PROD cutover.

It deliberately contains bad rows so migration validation and reconciliation have work to do:
- CT-1006 ends before it starts
- SB-2008 has an unknown product code
- SB-2009 has a negative price
- CO-3006 points at an account that does not exist
- SB-2002 uses the retired CRM-LEGACY code (mapped to CRM-PRO)
- CT-1002 and CT-1004 end within 90 days of go-live (2026-03-02) and have no renewal opportunity
"""

LEGACY = {
    "accounts": [
        {"ACCT_ID": "AC-01", "ACCT_NAME": "Brightwater Logistics", "REGION_CD": "US", "OWNER": "Raj Patel", "CSM": "Sam Rivera"},
        {"ACCT_ID": "AC-02", "ACCT_NAME": "Cobalt Software", "REGION_CD": "US", "OWNER": "Ana Souza", "CSM": "Sam Rivera"},
        {"ACCT_ID": "AC-03", "ACCT_NAME": "Kessler Retail GmbH", "REGION_CD": "DE", "OWNER": "Unassigned", "CSM": ""},
        {"ACCT_ID": "AC-04", "ACCT_NAME": "Wattle Foods", "REGION_CD": "AU", "OWNER": "Raj Patel", "CSM": "Sam Rivera"},
        {"ACCT_ID": "AC-05", "ACCT_NAME": "Lumen Media", "REGION_CD": "US", "OWNER": "Ana Souza", "CSM": "Sam Rivera"},
    ],
    "contacts": [
        {"CONTACT_ID": "CO-3001", "ACCT_ID": "AC-01", "FNAME": "Dana", "LNAME": "Ortiz", "EMAIL": "dana@brightwater.example", "PHONE": "+1 555 0101"},
        {"CONTACT_ID": "CO-3002", "ACCT_ID": "AC-02", "FNAME": "Lee", "LNAME": "Park", "EMAIL": "lee@cobalt.example", "PHONE": "+1 555 0102"},
        {"CONTACT_ID": "CO-3003", "ACCT_ID": "AC-03", "FNAME": "Alice", "LNAME": "Weber", "EMAIL": "alice@kessler.example", "PHONE": "+49 30 5550"},
        {"CONTACT_ID": "CO-3004", "ACCT_ID": "AC-04", "FNAME": "Tom", "LNAME": "Byrne", "EMAIL": "tom@wattle.example", "PHONE": "+61 2 5550"},
        {"CONTACT_ID": "CO-3005", "ACCT_ID": "AC-05", "FNAME": "Priya", "LNAME": "Nair", "EMAIL": "priya@lumen.example", "PHONE": "+1 555 0105"},
        {"CONTACT_ID": "CO-3006", "ACCT_ID": "AC-99", "FNAME": "Orphan", "LNAME": "Row", "EMAIL": "orphan@nowhere.example", "PHONE": ""},
    ],
    "contracts": [
        {"CONTRACT_NO": "CT-1001", "ACCT_ID": "AC-01", "START_DT": "2025-07-01", "END_DT": "2027-06-30", "STATUS": "A", "AUTO_RENEW": "N", "TERM_MO": 24},
        {"CONTRACT_NO": "CT-1002", "ACCT_ID": "AC-02", "START_DT": "2025-05-01", "END_DT": "2026-04-30", "STATUS": "A", "AUTO_RENEW": "N", "TERM_MO": 12},
        {"CONTRACT_NO": "CT-1003", "ACCT_ID": "AC-03", "START_DT": "2025-10-01", "END_DT": "2026-09-30", "STATUS": "A", "AUTO_RENEW": "Y", "TERM_MO": 12},
        {"CONTRACT_NO": "CT-1004", "ACCT_ID": "AC-04", "START_DT": "2025-04-15", "END_DT": "2026-04-14", "STATUS": "A", "AUTO_RENEW": "Y", "TERM_MO": 12},
        {"CONTRACT_NO": "CT-1005", "ACCT_ID": "AC-05", "START_DT": "2024-01-01", "END_DT": "2024-12-31", "STATUS": "T", "AUTO_RENEW": "N", "TERM_MO": 12},
        {"CONTRACT_NO": "CT-1006", "ACCT_ID": "AC-05", "START_DT": "2026-01-01", "END_DT": "2025-12-31", "STATUS": "A", "AUTO_RENEW": "N", "TERM_MO": 12},
    ],
    "subscriptions": [
        {"SUB_ID": "SB-2001", "CONTRACT_NO": "CT-1001", "PRODUCT_CODE": "CRM-ENT", "QTY": 200, "ANNUAL_AMT": "216000.00"},
        {"SUB_ID": "SB-2002", "CONTRACT_NO": "CT-1002", "PRODUCT_CODE": "CRM-LEGACY", "QTY": 80, "ANNUAL_AMT": "32000.00"},
        {"SUB_ID": "SB-2003", "CONTRACT_NO": "CT-1002", "PRODUCT_CODE": "SUPPORT-PREM", "QTY": 1, "ANNUAL_AMT": "5000.00"},
        {"SUB_ID": "SB-2004", "CONTRACT_NO": "CT-1003", "PRODUCT_CODE": "CRM-PRO", "QTY": 120, "ANNUAL_AMT": "64800.00"},
        {"SUB_ID": "SB-2005", "CONTRACT_NO": "CT-1003", "PRODUCT_CODE": "ANALYTICS", "QTY": 120, "ANNUAL_AMT": "25920.00"},
        {"SUB_ID": "SB-2006", "CONTRACT_NO": "CT-1004", "PRODUCT_CODE": "CRM-PRO", "QTY": 40, "ANNUAL_AMT": "24000.00"},
        {"SUB_ID": "SB-2007", "CONTRACT_NO": "CT-1005", "PRODUCT_CODE": "CRM-PRO", "QTY": 30, "ANNUAL_AMT": "18000.00"},
        {"SUB_ID": "SB-2008", "CONTRACT_NO": "CT-1001", "PRODUCT_CODE": "FAX-MODULE", "QTY": 10, "ANNUAL_AMT": "1200.00"},
        {"SUB_ID": "SB-2009", "CONTRACT_NO": "CT-1004", "PRODUCT_CODE": "ANALYTICS", "QTY": 40, "ANNUAL_AMT": "-960.00"},
    ],
}
