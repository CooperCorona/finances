import os
from typing import Union

import argparse
from dotenv import load_dotenv
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from dataclasses import dataclass
from pydantic_core import to_jsonable_python
from pydantic_ai.messages import ModelMessagesTypeAdapter
import pypdf
import re
from credit_cards import parse_statement, Transaction, Statement

def make_agent(model_name, api_key):
    model_options = {
        "qwen": "qwen3-30b-a3b-16384",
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


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(
        prog='finances',
        description='Ingest credit card statements and amazon invoices to categorize purchases',
    )
    parser.add_argument(
        '--model',
        '-m',
        choices=['qwen', 'qwen:4b', 'qwen-coder'],
        default='qwen',
    )
    parser.add_argument(
        '--credit-card',
        '-c',
        action='append',
        type=str,
        help='Credit card statement file(s) to process',
    )
    args = parser.parse_args()
    for credit_card_statement_file in args.credit_card:
        statement = parse_statement(credit_card_statement_file)
        print(f'{credit_card_statement_file}:')
        for t in statement.transactions:
            print(f'  {t}')
        print(f'Total: {statement.total:.2f} (minus {statement.debits:.2f})')

if __name__ == '__main__':
    main()