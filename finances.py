import os
from typing import Union

import argparse
from dotenv import load_dotenv
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.messages import ModelMessagesTypeAdapter
from credit_cards import parse_statement_list, Transaction, Statement
from categorize import categorize_transactions
from receipts import parse_receipt
import asyncio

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
        default="qwen",
    )
    parser.add_argument(
        "--directory",
        "-d",
        type=str,
        help="Directory containing credit card statement files to process",
    )
    args = parser.parse_args()
    statement_files = []
    for credit_card_statement_file in os.listdir(args.directory):
        file_path = os.path.join(args.directory, credit_card_statement_file)
        if os.path.isfile(file_path):
            statement_files.append(file_path)
    statements = parse_statement_list(statement_files)

    agent = make_agent(args.model, os.getenv("OPENAI_API_KEY"))
    # Tested with 75 @ 40k and it worked. 111 seems to time out the model.
    categorized_results = await categorize_transactions(agent, statements, CATEGORIES)
    print("Categorized results:")
    print(categorized_results)


if __name__ == "__main__":
    # asyncio.run(main())
    # Parse a sample receipt image for demonstration/testing
    receipt_transactions = parse_receipt("statements/2025_08/receipts/IMG_2305.jpeg")
    print("Parsed receipt transactions:", receipt_transactions)


