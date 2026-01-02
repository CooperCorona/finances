import csv
from datetime import datetime
from dataclasses import dataclass
from typing import List
import logging
import os
import argparse
from dotenv import load_dotenv
from dataclasses import dataclass, field
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.messages import ModelMessagesTypeAdapter
import uuid
import time
import asyncio

# Set up logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

CATEGORIES = [
    "Dining",
    "Grocery",
    "amazon",
    # "amazon-wedding",
    # "amazon-spencer",
    # "amazon-essentials",
    # "amazon-house",
    # "amazon-gadgets",
    # "amazon-fun",
    # "amazon-dog",
    "Flights",
    "Clothes/Gifts",
    "Car insurance",
    "Travel Activites",
    "pet insurance",
    "Dermatologist/skin creams",
    "Dog medicine/vet",
    "substack",
    "Travel costs",
    "entertainment",
    "Clothes",
    "Car registration",
    "Bills",
    "Haircuts/Salon",
    "websites",
]


@dataclass
class Transaction:
    date: datetime
    description: str
    amount: float
    category: str
    id: uuid.UUID = field(default_factory=lambda: uuid.uuid4())


def make_agent(model_name, api_key):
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
            api_key=api_key,
        ),
    )
    return Agent(model)


def parse_chase_statement(csv_file_path: str) -> List[Transaction]:
    """
    Parse a Chase statement CSV file and return a list of transactions.

    Args:
        csv_file_path (str): Path to the CSV file

    Returns:
        List[Transaction]: List of parsed transactions
    """
    transactions = []

    with open(csv_file_path, "r", encoding="utf-8") as file:

        # Create a CSV DictReader to automatically respect the header row
        reader = csv.DictReader(file)

        for row_num, row in enumerate(reader, start=1):
            if len(row) < 5:
                logger.warning(f"Skipping row {row_num}: Insufficient columns")
                continue

            # Extract data from the row using column names
            date_str = row.get("Transaction Date", "")
            description = row.get("Description", "")
            amount_str = row.get("Amount", "")  # Amount is in the Amount column
            category_str = row.get("Category", "")

            # Log the raw data for debugging
            logger.debug(
                f"Processing row {row_num}: Date='{date_str}', Description='{description}', Amount='{amount_str}'"
            )

            # Parse date
            try:
                if not date_str:
                    logger.warning(f"Skipping row {row_num}: Empty date")
                    continue
                date = datetime.strptime(date_str, "%m/%d/%Y")
            except ValueError as e:
                logger.warning(
                    f"Skipping row {row_num}: Invalid date '{date_str}' - {e}"
                )
                continue

            # Parse amount (remove commas and convert to float)
            try:
                if not amount_str:
                    logger.warning(f"Skipping row {row_num}: Empty amount")
                    continue
                amount = float(amount_str.replace(",", ""))
            except ValueError as e:
                logger.warning(
                    f"Skipping row {row_num}: Invalid amount '{amount_str}' - {e}"
                )
                continue

            transactions.append(
                Transaction(
                    date=date,
                    description=description,
                    # Chase uses negative values to represent charges and positive values to represent
                    # payments. We prefer the opposite.
                    amount=-amount,
                    category=category_str,
                )
            )
            logger.debug(
                f"Successfully processed transaction: {description} - ${amount:.2f}"
            )

    return transactions


def parse_capital_one_statement(csv_file_path: str) -> List[Transaction]:
    """
    Parse a Capital One statement CSV file and return a list of transactions.

    Args:
        csv_file_path (str): Path to the CSV file

    Returns:
        List[Transaction]: List of parsed transactions
    """
    transactions = []

    with open(csv_file_path, "r", encoding="utf-8") as file:
        # Create a CSV DictReader to automatically respect the header row
        reader = csv.DictReader(file)

        for row_num, row in enumerate(reader, start=1):
            if len(row) < 5:
                logger.warning(f"Skipping row {row_num}: Insufficient columns")
                continue

            # Extract data from the row using column names
            date_str = row.get("Date", "")
            description = row.get("Description", "")
            amount_str = row.get("Amount", "")  # Amount is in the Amount column
            # Determine category based on description
            category = row.get("Category", "")

            # Log the raw data for debugging
            logger.debug(
                f"Processing row {row_num}: Date='{date_str}', Description='{description}', Amount='{amount_str}'"
            )

            # Parse date
            try:
                if not date_str:
                    logger.warning(f"Skipping row {row_num}: Empty date")
                    continue
                date = datetime.strptime(date_str, "%m/%d/%Y")
            except ValueError as e:
                logger.warning(
                    f"Skipping row {row_num}: Invalid date '{date_str}' - {e}"
                )
                continue

            # Parse amount (remove commas and convert to float)
            try:
                if not amount_str:
                    logger.warning(f"Skipping row {row_num}: Empty amount")
                    continue
                amount = float(amount_str.replace(",", ""))
            except ValueError as e:
                logger.warning(
                    f"Skipping row {row_num}: Invalid amount '{amount_str}' - {e}"
                )
                continue

            transactions.append(
                Transaction(
                    date=date, description=description, amount=amount, category=category
                )
            )
            logger.debug(
                f"Successfully processed transaction: {description} - ${amount:.2f}"
            )

    return transactions


def filter_business(business):
    prefixes = [
        "Nintendo",
        "AMAZON",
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


async def identify_categories(agent: Agent, transactions: List[Transaction]) -> str:
    @agent.system_prompt
    def sp():
        return f"""
        You are a transaction categorizer. Given a list of businesses, derived from entries
        in a credit card statement, determine the type each business is and assign them to
        categories. Example categories include bills, groceries, entertainment, etc. Produce
        10 to 20 categories. Do not nest categories.

        Emit valid json where each category is a key, and the value is an array of all the businesses in that
        category. Assign all businesses to a category. Emit nothing but json.
        """

    transactions_data = "\n".join(
        set([filter_business(t.description) for t in transactions])
    )
    prompt = f"Produce categories for these businesses:\n{transactions_data}"
    with open(".last_prompt.txt", "w") as f:
        f.write(sp())
        f.write("\n\n")
        f.write(prompt)
    print(f"Estimated context length: {len(prompt) // 4}")
    # Call the agent with the system prompt and data
    start_time = time.time()
    accum = ""
    try:
        # result = await agent.run(prompt)
        accum = ""
        async with agent.run_stream(prompt) as response:
            async for text in response.stream():
                # Pydantic streams the entire output up to now each time. We need to manually
                # track the new text.
                new_text = text[len(accum) :]
                print(new_text, end="")
                # Since the text is pre-accumulated, we can assign directly.
                accum = text
        print(f"Estimated output tokens: {len(accum) // 4}")
        return accum
    except Exception as e:
        raise e
    finally:
        elapsed_time = time.time() - start_time
        print(f"Time elapsed: {elapsed_time:.2f} seconds")

    print(f"Estimated output tokens: {len(accum) // 4}")
    # return result.output


def describe_transactions(transactions: List[Transaction]) -> str:
    s = ""
    for transaction in transactions:
        s += f"ID={transaction.id}, Business={transaction.description}\n"
    return s


async def main():
    load_dotenv()
    parser = argparse.ArgumentParser(
        prog="finances",
        description="Ingest credit card statements and amazon invoices to categorize purchases",
    )
    parser.add_argument(
        "--model",
        "-m",
        choices=["qwen", "qwen:4b", "qwen-coder", "qwen@40k"],
        default="qwen@40k",
    )
    args = parser.parse_args()
    agent = make_agent(args.model, os.getenv("OPENAI_API_KEY"))

    # This would be the path to your CSV file
    all_transactions = []
    chase_transactions = parse_chase_statement(
        "statements/2025_YTD/Chase3840_Activity20250101_20251230_20251230.CSV"
    )
    all_transactions += chase_transactions
    # for transaction in chase_transactions:
    #     print(
    #         f"{transaction.date.strftime('%Y-%m-%d')} - {transaction.description} - ${transaction.amount:.2f} - {transaction.category}"
    #     )

    # Process Capital One statements
    capital_one_files = [
        f
        for f in os.listdir("statements/2025_YTD")
        if "Capital-One" in f and f.endswith(".csv")
    ]
    for file in capital_one_files:
        logger.info(f"\nProcessing {file}")
        capital_one_transactions = parse_capital_one_statement(
            f"statements/2025_YTD/{file}"
        )
        all_transactions += capital_one_transactions
        # for transaction in capital_one_transactions:
        #     print(
        #         f"{transaction.date.strftime('%Y-%m-%d')} - {transaction.description} - ${transaction.amount:.2f} - {transaction.category}"
        #     )
    result = await identify_categories(agent, all_transactions)
    print(result)
    # result = await categorize_transactions(agent, all_transactions, CATEGORIES)
    # print(result)


# Example usage
if __name__ == "__main__":
    asyncio.run(main())
