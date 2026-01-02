import json
import os
import argparse
import asyncio
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from dotenv import load_dotenv
from validate import validate_categories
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
    with open(f"artifacts/output_{index}.json", "w") as f:
        json.dump(json.loads(output_text), f, indent=2)


async def categorize_missing_businesses(agent, missing_businesses, existing_categories, index):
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


async def agent_loop_missing_businesses(agent, missing_businesses, existing_categories):
    # Iterative processing - for now just one iteration
    index = 1
    try:
        # Write missing businesses immediately after retrieval
        write_businesses(index, missing_businesses)
        result = ""
        async for chunk in categorize_missing_businesses(
            agent, missing_businesses, existing_categories, index
        ):
            print(chunk, end="")
            result += chunk
            # Don't print chunks here - let main handle printing the final result

        write_output(index, result)

        print("Results saved to new_categories.json")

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
    parser.add_argument("--output", "-o", help="Output file for structured results")
    args = parser.parse_args()

    # Load existing categories
    with open(args.categories, "r") as f:
        existing_categories = json.load(f)

    # Validate categories and get missing businesses
    print("Running validation to get missing businesses...")
    results = validate_categories(args.categories)
    missing_businesses = set(results["missing_businesses"])

    if not missing_businesses:
        print("No missing businesses found. All businesses are already categorized.")
        return

    agent = make_agent("qwen@40k")
    if len(missing_businesses) == 0:
        print("All businesses accounted for.")
    else:
        print(f"Found {len(missing_businesses)} missing businesses to categorize")
        await agent_loop_missing_businesses(agent, missing_businesses, existing_categories)
    
    extra_businesses = set(results["extra_businesses"])
    if len(extra_businesses) == 0:
        print("No extra businesses found.")
    else:
        print(f"Found {len(extra_businesses)} extra businesses:")
        print(f"{extra_businesses}")


if __name__ == "__main__":
    asyncio.run(main())
