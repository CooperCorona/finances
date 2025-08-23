from dataclasses import dataclass
from typing import List
import pypdf
import re

@dataclass
class Transaction:
    business: str
    price: float
    start_date: str
    end_date: str

    def __post_init__(self):
        if isinstance(self.price, str):
            self.price = float(self.price.replace(',', ''))

@dataclass
class Statement:
    name:str
    transactions: List[Transaction]
    total: float
    debits:float

def parse_capital_one_statement(name, text):
    other_credits_pattern = r"Other Credits\s*-\s*\$(\d+\.\d+)"
    # Other credits represents the statement credits
    other_credits_match = re.search(other_credits_pattern, text)
    other_credits_amount = float(other_credits_match.group(1)) if other_credits_match else 0.0
    transactions = []
    transaction_block_pattern = r'(TIMOTHY C KNAAK|LIZ KNAAK) #\d{4}: Transactions(.+?)(TIMOTHY C KNAAK|LIZ KNAAK) #\d{4}: Total Transactions'
    transaction_block_matches = re.findall(transaction_block_pattern, text, re.DOTALL)
    transaction_blocks = [tb[1] for tb in transaction_block_matches]

    transaction_pattern = re.compile(r'''
        (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)   # Month
        \s*                                                 # Optional whitespace
        (\d+)                                               # Day
        \s*                                                 # Optional whitespace
        (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)   # Month
        \s*                                                 # Optional whitespace
        (\d+)                                               # Day
        \s*                                                 # Optional whitespace
        (.+?)                                               # Business name
        \s*                                                 # Optional whitespace
        \$                                                  # Dollar sign
        ([\d,.]+)                                           # Price
    ''', re.VERBOSE)

    for transaction_block in transaction_blocks:
        matches = transaction_pattern.findall(transaction_block)

        for match in matches:
            start_month = match[0]
            start_day = match[1]
            end_month = match[2]
            end_day = match[3]
            business_name = match[4].strip()
            price_str = match[5].replace(',', '')

            try:
                price = float(price_str)
                transactions.append(Transaction(
                    business=business_name,
                    price=price,
                    start_date=f"{start_month} {start_day}",
                    end_date=f"{end_month} {end_day}"
                ))
            except ValueError:
                continue

    total = sum(transaction.price for transaction in transactions)
    return Statement(name, transactions, total, other_credits_amount)

def parse_chase_statement(name, text):
    print(text)
    pattern = re.compile(r'''
        (\d{2}/\d{2})               # Date in MM/DD format
        \s+                         # One or more whitespace characters
        (.*?)                       # Business name (non-greedy)
        \s+                         # One or more whitespace characters
        (-?\d{1,3}(?:,\d{1,3})*\.\d+) # Amount in XX.XX format. Optionally includes statement credits.
    ''', re.VERBOSE)
    matches = pattern.findall(text, re.MULTILINE)
    transactions = []
    total_debits = 0
    for match in matches:
        date_str = match[0]
        business_name = match[1].strip()
        # remove commas so string parsing to float works.
        price_str = match[2].replace(',', '')

        try:
            price = float(price_str)
            transaction = Transaction(
                business=business_name,
                price=price,
                start_date=date_str,
                end_date=date_str
            )
            # Exclude the payment for the last statement
            if business_name == 'AUTOMATIC PAYMENT - THANK YOU':
                continue
            # Include statement credits and returns in debits.
            if price < 0:
                total_debits -= price
            else:
                transactions.append(transaction)
        except ValueError:
            print(f'value error for {match}')
            continue

    total = sum(transaction.price for transaction in transactions)
    return Statement(name, transactions, total, total_debits)

def parse_statement(pdf_file_name):
    with open(pdf_file_name, 'rb') as file:
        reader = pypdf.PdfReader(file)
        text = ""
        for page in reader.pages:
            text += page.extract_text()
    if 'Prime Visa' in text:
        return parse_chase_statement(pdf_file_name, text)
    elif 'capitalone.com' in text:
        return parse_capital_one_statement(pdf_file_name, text)
    else:
        print(f'Invalid statement: {pdf_file_name}')