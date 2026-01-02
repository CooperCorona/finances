import json
import os
import argparse
import asyncio
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from dotenv import load_dotenv
from validate import validate_categories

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

def write_prompt_to_file(system_prompt, user_prompt):
    """Write the system and user prompts to .last_prompt.txt"""
    with open('.last_prompt.txt', 'w') as f:
        f.write(system_prompt)
        f.write("\n\n")
        f.write(user_prompt)

async def categorize_missing_businesses(missing_businesses, existing_categories):
    agent = make_agent("qwen@40k")

    # Create a prompt for the LLM
    system_prompt = """
    You are a transaction categorizer. Given a list of businesses, derived from entries
    in a credit card statement, determine the type each business is and assign them to
    categories. Example categories include bills, groceries, entertainment, etc. Produce
    10 to 20 categories. Do not nest categories.

    Emit valid json where each category is a key, and the value is an array of all the businesses in that
    category. Assign all businesses to a category. Emit nothing but json.
    """

    user_prompt = f"""
    The existing categories are:
    {json.dumps(existing_categories, indent=2)}

    Please categorize these missing businesses:
    {json.dumps(list(missing_businesses), indent=2)}
    """

    write_prompt_to_file(system_prompt, user_prompt)

    # Call the agent with the system prompt and data using streaming
    try:
        accum = ""
        async with agent.run_stream(user_prompt) as response:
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

async def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Categorize missing businesses using LLM")
    parser.add_argument("--categories", "-c", default="categories.json", help="Path to categories JSON file (default: categories.json)")
    parser.add_argument("--output", "-o", help="Output file for structured results")
    args = parser.parse_args()

    # Load existing categories
    with open(args.categories, 'r') as f:
        existing_categories = json.load(f)


    # Validate categories and get missing businesses
    print("Running validation to get missing businesses...")
    results = validate_categories(args.categories)
    missing_businesses = set(results['missing_businesses'])

    if not missing_businesses:
        print("No missing businesses found. All businesses are already categorized.")
        return

    print(f"Found {len(missing_businesses)} missing businesses to categorize")

    # Categorize missing businesses
    try:
        result = ""
        async for chunk in categorize_missing_businesses(missing_businesses, existing_categories):
            print(chunk, end="")
            result += chunk
            # Don't print chunks here - let main handle printing the final result

        # Save to new_categories.json
        with open(args.output, 'w') as f:
            json.dump(json.loads(result), f, indent=4)

        print("Results saved to new_categories.json")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())