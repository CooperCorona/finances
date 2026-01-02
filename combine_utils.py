import json
import sys


def combine_categories_file(existing_file, new_file, output_file):
    # Read the existing categories.json file
    with open(existing_file, "r") as f:
        existing_categories = json.load(f)

    # Read the new_categories.json file
    with open(new_file, "r") as f:
        new_categories = json.load(f)

    # Combine categories in memory
    combined_categories = combine_categories(existing_categories, new_categories)

    # Write the combined categories to a new file
    with open(output_file, "w") as f:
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

    return combined_categories


def combine_categories(existing_categories, new_categories):
    """
    Combine two category dictionaries, merging entries and removing duplicates.

    Args:
        existing_categories (dict): Dictionary with category keys and business lists
        new_categories (dict): Dictionary with category keys and business lists

    Returns:
        dict: Combined dictionary with merged categories
    """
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

    return combined_categories


def remove_extra_businesses(existing_categories, extra_businesses):
    """
    Remove any businesses from extra_businesses that appear in the lists
    for keys in existing_categories.

    Args:
        existing_categories (dict): Dictionary with category keys and business lists
        extra_businesses (list): List of businesses to filter

    Returns:
        list: Filtered list of businesses with duplicates removed
    """
    for category in existing_categories:
        existing_categories[category] = [
            b for b in existing_categories[category] if b not in extra_businesses
        ]

    return existing_categories


def deduplicate_entries(existing_categories):
    seen_businesses = set()
    for category in existing_categories:
        businesses = existing_categories[category]
        existing_categories[category] = list(set(businesses) - seen_businesses)
        seen_businesses.update(businesses)
    return existing_categories
