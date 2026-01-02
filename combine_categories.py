import json
import sys

def combine_categories(existing_file, new_file, output_file):
    # Read the existing categories.json file
    with open(existing_file, 'r') as f:
        existing_categories = json.load(f)

    # Read the new_categories.json file
    with open(new_file, 'r') as f:
        new_categories = json.load(f)

    # Create a combined dictionary
    combined_categories = {}

    # Get all unique keys from both dictionaries
    all_keys = set(existing_categories.keys()) | set(new_categories.keys())

    for key in all_keys:
        # Get entries from both dictionaries
        existing_entries = existing_categories.get(key, [])
        new_entries = new_categories.get(key, [])

        # Combine entries (append new entries to existing ones)
        combined_entries = existing_entries + new_entries

        # Remove duplicates while preserving order
        seen = set()
        unique_entries = []
        for entry in combined_entries:
            if entry not in seen:
                seen.add(entry)
                unique_entries.append(entry)

        combined_categories[key] = unique_entries

    # Write the combined categories to a new file
    with open(output_file, 'w') as f:
        json.dump(combined_categories, f, indent=4)

    print(f"Combined categories saved to {output_file}")
    print(f"Total categories: {len(combined_categories)}")

    # Print summary of changes
    print("\nSummary:")
    for key in sorted(combined_categories.keys()):
        existing_count = len(existing_categories.get(key, []))
        new_count = len(new_categories.get(key, []))
        combined_count = len(combined_categories[key])
        print(f"  {key}: {existing_count} + {new_count} = {combined_count} entries")

if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python combine_categories.py <existing_categories_file> <new_categories_file> <output_file>")
        sys.exit(1)

    existing_file = sys.argv[1]
    new_file = sys.argv[2]
    output_file = sys.argv[3]

    combine_categories(existing_file, new_file, output_file)