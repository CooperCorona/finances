import json
import os
import csv
from datetime import datetime
from typing import List, Set
import argparse
import sys

def get_businesses_from_statements() -> Set[str]:
    """Extract all businesses from credit card statements"""
    businesses = set()

    # Look for statement files in the YTD directory
    statements_dir = "statements/2025_YTD"
    if not os.path.exists(statements_dir):
        print(f"Warning: {statements_dir} does not exist")
        return businesses

    # Process all CSV files in the statements directory
    for filename in os.listdir(statements_dir):
        if filename.endswith('.CSV') or filename.endswith('.csv'):
            file_path = os.path.join(statements_dir, filename)
            try:
                with open(file_path, 'r', encoding='utf-8') as file:
                    reader = csv.DictReader(file)
                    for row in reader:
                        description = row.get('Description', '') or row.get('description', '')
                        if description:
                            businesses.add(description)
            except Exception as e:
                print(f"Error reading {filename}: {e}")

    return businesses

def filter_business(business: str) -> str:
    """Filter business name to normalize it"""
    # Trim whitespace and convert to title case for consistent comparison
    business = business.strip()

    prefixes = [
        "Nintendo",
        "Amazon",
        "COSTCO",
        "Lyft",
        "Uber",
        "Target",
        "Walmart",
        "Prime Video",
        "Whole Foods",
    ]
    for prefix in prefixes:
        if business.lower().startswith(prefix.lower()):
            return prefix
    if business.startswith("WHOLEFDS"):
        return "Whole Foods"
    if business.startswith("SQSP"):
        return "Squarespace"
    return business

def validate_categories(categories_file: str):
    """
    Validate categories and return duplicate businesses found.

    Returns:
        dict: Dictionary containing missing businesses, extra businesses,
              and duplicate businesses found during validation
    """
    # Read the categories.json file
    with open(categories_file, 'r') as f:
        categories = json.load(f)

    # Create a dictionary to track all entries (case-insensitive)
    all_entries = {}
    all_category_entries = set()
    duplicates = []

    # Iterate through each category and its entries
    for category, entries in categories.items():
        for entry in entries:
            all_category_entries.add(entry)
            if entry in all_entries:
                # If we've seen this entry before, it's a duplicate
                duplicates.append({
                    "entry": entry,
                    "category": category,
                    "previous_category": all_entries[entry]
                })
            else:
                # Otherwise, add it to our tracking dictionary
                all_entries[entry] = category

    # Get businesses from credit card statements
    statement_businesses = get_businesses_from_statements()

    # Filter businesses to match the category format
    filtered_businesses = {filter_business(entry) for entry in statement_businesses}

    # Check for businesses in statements that aren't in categories (case-insensitive comparison)
    # Convert all category entries to lowercase for comparison
    category_entries_lower = {filter_business(entry).lower() for entry in all_category_entries}

    # Find missing businesses (case-insensitive)
    missing_businesses = set()
    for business in filtered_businesses:
        if business.lower() not in category_entries_lower:
            missing_businesses.add(business)

    # Check for businesses in categories that aren't in statements (case-insensitive comparison)
    # Find extra businesses (case-insensitive)
    extra_businesses = set()
    for business in all_category_entries:
        # Filter the category business name before comparison
        filtered_category_business = filter_business(business)
        if filtered_category_business.lower() not in {b.lower() for b in filtered_businesses}:
            extra_businesses.add(business)

    # Return structured data with duplicate businesses
    return {
        "missing_businesses": sorted(missing_businesses),
        "extra_businesses": sorted(extra_businesses),
        "all_category_entries": all_category_entries,
        "duplicates": duplicates
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate categories in a JSON file")
    parser.add_argument("--categories", "-c", default="categories.json", help="Path to categories JSON file (default: categories.json)")
    parser.add_argument("--output", "-o", help="Output file for structured results")
    args = parser.parse_args()

    results = validate_categories(args.categories)

    if args.output:
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"Results saved to {args.output}")
    else:
        # Print the missing businesses for direct use
        if results["missing_businesses"]:
            print("Businesses found in statements but not in categories:")
            for business in results["missing_businesses"]:
                print(f"  - {business}")
            print()
        else:
            print("All businesses from statements are accounted for in categories")
            print()