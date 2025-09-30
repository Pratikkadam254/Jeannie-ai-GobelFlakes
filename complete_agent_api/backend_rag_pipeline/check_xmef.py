#!/usr/bin/env python3
"""Check for .xmef files in the database."""

from database import db

def check_xmef_files():
    """Check if there are any .xmef files in the database."""
    print("Checking for .xmef files in database...")
    
    try:
        # Query for .xmef files
        response = db.client.table('master_documents').select('*').filter('raw_data->>name', 'like', '%.xmef').execute()
        
        print(f"Found {len(response.data)} .xmef files in database:")
        
        for doc in response.data:
            name = doc.get("raw_data", {}).get("name", "unknown")
            vectorized = doc.get("vectorized")
            print(f"- {name} (vectorized: {vectorized})")
            
        if len(response.data) == 0:
            print("✅ No .xmef files found in database")
        else:
            print(f"📋 Total .xmef files: {len(response.data)}")
            
    except Exception as e:
        print(f"❌ Error checking .xmef files: {e}")

if __name__ == "__main__":
    check_xmef_files()

