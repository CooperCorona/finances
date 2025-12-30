from dataclasses import dataclass, field
from typing import List
import pypdf
import re
import uuid

@dataclass
class Transaction:
    business: str
    price: float
    transaction_date: str
    post_date: str
    id: uuid.UUID = field(default_factory=lambda: uuid.uuid4())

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
    # Extract the transaction data from the CSV format in the PDF
    # The CSV data is in a specific format with a header row and transaction rows
    # The header row is: Date,Amount,Card,Category,Description
    # We'll look for the data after the header row and before the end of the document
    transaction_lines = []
    lines = text.split('\n')
    header_found = False
    for line in lines:
        if not header_found:
            if line.startswith('Date,Amount,Card,Category,Description'):
                header_found = True
                continue
        else:
            if line.strip() == '':
                break
            transaction_lines.append(line)

    # Process the transaction lines
    for line in transaction_lines:
        parts = line.split(',')
        if len(parts) >= 5:
            date = parts[0].strip().strip('"')
            amount = parts[1].strip().strip('"')
            card = parts[2].strip().strip('"')
            category = parts[3].strip().strip('"')
            description = parts[4].strip().strip('"')

            # The date is in MM/DD/YYYY format
            # The amount is in $X.XX format
            try:
                price = float(amount)
                # Use the date as both transaction and post date
                transactions.append(Transaction(
                    business=description,
                    price=price,
                    transaction_date=date,
                    post_date=date
                ))
            except ValueError:
                continue

    total = sum(transaction.price for transaction in transactions)
    return Statement(name, transactions, total, other_credits_amount)

def parse_chase_statement(name, text):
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
                transaction_date=date_str,
                post_date=date_str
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

def parse_statement_list(pdf_file_names):
    return [parse_statement(pdf_file_name) for pdf_file_name in pdf_file_names if parse_statement(pdf_file_name)]
