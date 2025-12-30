import csv
from datetime import datetime
from dataclasses import dataclass
from typing import List
import logging
import os
import argparse
from dotenv import load_dotenv
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.messages import ModelMessagesTypeAdapter
from categorize import categorize_transactions

# Set up logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@dataclass
class Transaction:
    date: datetime
    description: str
    amount: float
    category: str


def make_agent(model_name, api_key):
    model_options = {
        "qwen": "qwen3-30b-a3b-16384",
        "qwen@40k": "qwen3-14b-40k",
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

            # Determine category based on description
            category = categorize_transaction(description)

            transactions.append(
                Transaction(
                    date=date,
                    description=description,
                    # Chase uses negative values to represent charges and positive values to represent
                    # payments. We prefer the opposite.
                    amount=-amount,
                    category=category,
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


def categorize_transaction(description: str) -> str:
    """
    Categorize a transaction based on its description.

    Args:
        description (str): Transaction description

    Returns:
        str: Category for the transaction
    """
    description_lower = description.lower()

    # Common categories and keywords
    if any(keyword in description_lower for keyword in ["amazon", "amzn", "prime"]):
        return "Shopping"
    elif any(keyword in description_lower for keyword in ["uber", "lyft"]):
        return "Travel"
    elif any(keyword in description_lower for keyword in ["tesla", "supercharger"]):
        return "Automotive"
    elif any(
        keyword in description_lower
        for keyword in ["grocery", "whole foods", "wholefoods"]
    ):
        return "Groceries"
    elif any(keyword in description_lower for keyword in ["netflix", "streaming"]):
        return "Entertainment"
    elif any(
        keyword in description_lower for keyword in ["health", "paws", "insurance"]
    ):
        return "Health & Insurance"
    elif any(keyword in description_lower for keyword in ["gas", "chevron", "caseys"]):
        return "Gas"
    elif any(keyword in description_lower for keyword in ["coffee", "scooters"]):
        return "Food & Drink"
    elif any(
        keyword in description_lower
        for keyword in ["target", "costco", "cvs", "walmart"]
    ):
        return "Shopping"
    elif any(keyword in description_lower for keyword in ["nintendo"]):
        return "Entertainment"
    elif any(keyword in description_lower for keyword in ["paypal"]):
        return "Financial"
    elif any(
        keyword in description_lower for keyword in ["statement credit", "adjustment"]
    ):
        return "Adjustment"
    else:
        return "Other"


# Example usage
if __name__ == "__main__":
    load_dotenv()
    parser = argparse.ArgumentParser(
        prog="finances",
        description="Ingest credit card statements and amazon invoices to categorize purchases",
    )
    parser.add_argument(
        "--model",
        "-m",
        choices=["qwen", "qwen:4b", "qwen-coder", "qwen@40k"],
        default="qwen",
    )
    args = parser.parse_args()
    agent = make_agent(args.model, os.getenv("OPENAI_API_KEY"))

    # This would be the path to your CSV file
    chase_transactions = parse_chase_statement(
        "statements/2025_YTD/Chase3840_Activity20250101_20251230_20251230.CSV"
    )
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
        # for transaction in capital_one_transactions:
        #     print(
        #         f"{transaction.date.strftime('%Y-%m-%d')} - {transaction.description} - ${transaction.amount:.2f} - {transaction.category}"
        #     )
