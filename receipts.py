from typing import List

from PIL import Image
import pytesseract

from credit_cards import Transaction


def parse_receipt(image_file: str) -> List[Transaction]:
    """Parse a receipt image and return a list of Transaction objects.

    Parameters
    ----------
    image_file: str
        Path to the receipt image file.

    Returns
    -------
    List[Transaction]
        A list of parsed Transaction instances.
    """
    # Load the image
    img = Image.open(image_file)
    # Perform OCR to get text
    text = pytesseract.image_to_string(img)

    transactions: List[Transaction] = []
    # Simple heuristic: each line may contain a business name followed by a price.
    for line in text.splitlines():
        print(line)
        line = line.strip()
        if not line:
            continue
        # Attempt to extract price (last number in the line)
        parts = line.rsplit(" ", 1)
        if len(parts) != 2:
            continue
        business, price_str = parts
        try:
            price = float(price_str.replace("$", "").replace(",", ""))
        except ValueError:
            continue
        # Create Transaction with placeholder dates
        transaction = Transaction(
            business=business,
            price=price,
            transaction_date="2025-08-01",  # placeholder
            post_date="2025-08-02"  # placeholder
        )
        transactions.append(transaction)
    return transactions
