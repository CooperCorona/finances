import time
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from dataclasses import dataclass
from pydantic_core import to_jsonable_python
from pydantic_ai.messages import ModelMessagesTypeAdapter

from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from dataclasses import dataclass
from pydantic_core import to_jsonable_python
from pydantic_ai.messages import ModelMessagesTypeAdapter
from typing import List, Optional
from pydantic import BaseModel

from credit_cards import Statement, Transaction


class CategoryResult(BaseModel):
    category: str
    transaction_descriptions: List[str]


class CategorizationResult(BaseModel):
    categories: List[CategoryResult]


def describe_transactions(statements: List[Statement]) -> str:
    s = ""
    for statement in statements:
        for transaction in statement.transactions:
            s += f"ID={transaction.id}, Business={transaction.business}\n"
    return s


async def categorize_transactions(
    agent: Agent, statements: List[Statement], categories: List[str]
) -> str:
    @agent.system_prompt
    def sp():
        return f"""
    You are a transaction categorizer. Given a list of statements with transactions,
    categorize each transaction based on the provided categories: {', '.join(categories)}.
    Each transaction should be categorized into exactly one of the provided categories.

    Return a JSON object with a list of categories, where each category contains
    the category name and a list of transaction that belong to that category.
    Each transaction should include its ID and Business.
    """

    # Prepare the input data for the agent
    statements_data = describe_transactions(statements)
    prompt = f"Please categorize these transactions:\n{statements_data}"
    # save the last prompt just in case
    with open(".last_prompt.txt", "w") as f:
        f.write(sp())
        f.write("\n\n")
        f.write(prompt)
    print(f"Estimated context length: {len(prompt) // 4}")
    # Call the agent with the system prompt and data
    start_time = time.time()
    try:
        result = await agent.run(prompt)
    except Exception as e:
        raise e
    finally:
        elapsed_time = time.time() - start_time
        print(f"Time elapsed: {elapsed_time:.2f} seconds")

    print(f"Estimated output tokens: {len(result.output) // 4}")
    return result.output
