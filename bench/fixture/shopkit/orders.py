from dataclasses import dataclass


@dataclass
class Order:
    order_id: str
    customer: str
    amount: float
