#!/usr/bin/env python3
"""
Convert a BandsInTown CSV export to events.json format.

Usage:
    python3 csv-to-events-json.py <input_csv> <output_json>
"""

import csv
import json
import sys
from pathlib import Path


def convert_csv_to_json(csv_file, json_file):
    """Convert CSV to JSON events format."""
    
    events = []
    
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            # Concatenate date and time into ISO format datetime
            date_str = row.get('Start Date* (yyyy-mm-dd)', '').strip()
            time_str = row.get('Start Time* (HH:MM)', '').strip()
            
            if date_str and time_str:
                datetime_str = f"{date_str}T{time_str}:00"
            else:
                datetime_str = ""
            
            # Create the event object
            event = {
                "datetime": datetime_str,
                "id": row.get('Event Id', '').strip(),
                "venue": {
                    "city": row.get('City*', '').strip(),
                    "country": row.get('Country*', '').strip(),
                    "name": row.get('Venue*', '').strip(),
                    "postal_code": row.get('Postal Code', '').strip(),
                    "region": row.get('Region*', '').strip(),
                    "street_address": row.get('Address', '').strip()
                }
            }
            
            events.append(event)
    
    # Write to JSON file
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(events, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Converted {len(events)} events to JSON")
    print(f"✓ Saved to {json_file}")


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print("Usage: python3 csv-to-events-json.py <input_csv> <output_json>")
        sys.exit(1)
    
    csv_file = sys.argv[1]
    json_file = sys.argv[2]
    
    if not Path(csv_file).exists():
        print(f"Error: CSV file not found: {csv_file}")
        sys.exit(1)
    
    convert_csv_to_json(csv_file, json_file)
