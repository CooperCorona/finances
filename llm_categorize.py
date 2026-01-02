import json
import os
import argparse
import asyncio
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from dotenv import load_dotenv
from validate import validate_categories, get_businesses_from_statements
from combine_utils import (
    combine_categories,
    deduplicate_entries,
    remove_extra_businesses,
)
import traceback

# Load environment variables
load_dotenv()


def make_agent(model_name):
    model_options = {
        "qwen": "qwen3-30b-a3b-16384",
        "qwen@40k": "qwen3-30b-a3b-40k",
        "qwen:4b": "qwen3:4b",
        "qwen-coder": "qwen3-coder:30b",
    }
    model = OpenAIModel(
        model_options[model_name],
        provider=OpenAIProvider(
            base_url="https://llm.cooperknaak.com/api",
            api_key=os.getenv("OPENAI_API_KEY"),
        ),
    )
    return Agent(model)


def write_businesses(index, missing_businesses):
    """Write missing businesses to artifacts directory"""
    # Create artifacts directory if it doesn't exist
    os.makedirs("artifacts", exist_ok=True)

    # Write missing businesses
    with open(f"artifacts/businesses_{index}.txt", "w") as f:
        json.dump(list(missing_businesses), f, indent=2)


def write_prompt(index, prompt):
    """Write the system and user prompts to artifacts directory"""
    # Create artifacts directory if it doesn't exist
    os.makedirs("artifacts", exist_ok=True)

    # Write prompt
    with open(f"artifacts/prompt_{index}.txt", "w") as f:
        f.write(prompt)


def write_output(index, output_text):
    """Write output to artifacts directory"""
    # Create artifacts directory if it doesn't exist
    os.makedirs("artifacts", exist_ok=True)

    # Write output
    json_output = json.loads(output_text)
    with open(f"artifacts/output_{index}.json", "w") as f:
        json.dump(json_output, f, indent=2)
    return json_output


def write_deduplicated(index, deduplicated_data):
    """Write deduplicated data to artifacts directory"""
    # Create artifacts directory if it doesn't exist
    os.makedirs("artifacts", exist_ok=True)

    # Write deduplicated data
    with open(f"artifacts/deduplicated_{index}.json", "w") as f:
        json.dump(deduplicated_data, f, indent=2)


async def categorize_missing_businesses(
    agent, missing_businesses, existing_categories, index
):
    # Create a prompt for the LLM
    system_prompt = """
    You are a transaction categorizer. Given a list of businesses, derived from entries
    in a credit card statement, determine the type each business is and assign them to
    categories. Example categories include bills, groceries, entertainment, etc. Produce
    10 to 20 categories. Do not nest categories.

    Emit valid json where each category is a key, and the value is an array of all the businesses in that
    category. Assign all businesses to a category. Emit nothing but json.
    """

    # Extract just the category names from existing_categories to reduce context pollution
    category_names = list(existing_categories.keys())
    user_prompt = f"""
    The existing categories are:
    {json.dumps(category_names, indent=2)}

    Please categorize these missing businesses:
    {json.dumps(list(missing_businesses), indent=2)}
    """
    prompt = f"{system_prompt}\n\n{user_prompt}"

    # Write the prompt immediately before making the request
    write_prompt(index, prompt)

    # Call the agent with the system prompt and data using streaming
    try:
        accum = ""
        async with agent.run_stream(prompt) as response:
            async for text in response.stream():
                # Pydantic streams the entire output up to now each time. We need to manually
                # track the new text.
                new_text = text[len(accum) :]
                # Yield the new text instead of printing it
                yield new_text
                # Since the text is pre-accumulated, we can assign directly.
                accum = text
    except Exception as e:
        raise e


async def agent_loop_missing_businesses(
    agent, missing_businesses, existing_categories, verbose
):
    # Iterative processing - for now just one iteration
    index = 1
    try:
        # Write missing businesses immediately after retrieval
        write_businesses(index, missing_businesses)
        result = ""
        async for chunk in categorize_missing_businesses(
            agent, missing_businesses, existing_categories, index
        ):
            if verbose:
                print(chunk, end="")
            result += chunk
            # Don't print chunks here - let main handle printing the final result

        categorized_businesses = write_output(index, result)

        # Combine the new categories with existing ones
        combined_categories = combine_categories(
            existing_categories,
            categorized_businesses,
        )

        # Deduplicate entries in the combined output
        with open(f"artifacts/combined_output_{index}.json", "w") as f:
            json.dump(combined_categories, f, indent=2)

        deduplicated_categories = deduplicate_entries(combined_categories)
        write_deduplicated(index, deduplicated_categories)
        return deduplicated_categories

    except Exception as e:
        print(f"Error: {e}")
        traceback.print_exc()


async def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Categorize missing businesses using LLM"
    )
    parser.add_argument(
        "--categories",
        "-c",
        default="categories.json",
        help="Path to categories JSON file (default: categories.json)",
    )
    parser.add_argument(
        "--dry-run",
        "-d",
        action="store_true",
        help="Test for missing businesses without running the agent to categorize them",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Prints verbose logs",
    )
    args = parser.parse_args()

    # Clear artifacts directory unless it's a dry run
    if not args.dry_run:
        if os.path.exists("artifacts"):
            for filename in os.listdir("artifacts"):
                file_path = os.path.join("artifacts", filename)
                if os.path.isfile(file_path):
                    os.remove(file_path)
        else:
            os.makedirs("artifacts", exist_ok=True)

    # Load existing categories
    with open(args.categories, "r") as f:
        businesses = json.load(f)

    # Get businesses from credit card statements
    statement_businesses = get_businesses_from_statements()

    # Validate categories and get missing businesses
    print("Running validation to get missing businesses...")
    results = validate_categories(businesses, statement_businesses)
    missing_businesses = set(results["missing_businesses"])

    agent = make_agent("qwen@40k")

    extra_businesses = set(results["extra_businesses"])
    if len(extra_businesses) == 0:
        print("No extra businesses found.")
    else:
        print(f"Found {len(extra_businesses)} extra businesses:")
        print(f"{extra_businesses}")
        # Remove extra businesses from existing categories
        businesses = remove_extra_businesses(businesses, extra_businesses)
        with open("artifacts/removed_categories.json", "w") as f:
            json.dump(businesses, f, indent=2)

    if len(missing_businesses) == 0:
        print("All businesses accounted for.")
    else:
        print(f"Found {len(missing_businesses)} missing businesses to categorize")
        print(f"{missing_businesses}")
        if args.dry_run:
            print("Dry run mode - skipping actual categorization")
        else:
            businesses = await agent_loop_missing_businesses(
                agent, missing_businesses, businesses, args.verbose
            )


if __name__ == "__main__":
    asyncio.run(main())
