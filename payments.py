"""Fictional banks and locally simulated payments. No bank connection is used."""
from dataclasses import asdict, dataclass
from uuid import uuid4
import re

BANKS = {
    'binus_finance': 'BINUS Finance',
    'ev_bank': 'EV Bank',
    'skyvista_bank': 'SkyVista Bank',
    'nusantara_trust': 'Nusantara Trust Bank',
}
METHODS = {'debit_card':'Debit card', 'credit_card':'Credit card', 'net_banking':'Net banking'}


@dataclass
class Payment:
    bank_id: str
    bank_name: str
    method: str
    method_name: str
    status: str
    transaction_id: str
    amount: int
    currency: str = 'IDR'

    @classmethod
    def simulate(cls, selection, amount):
        """Validate a bank/method selection and create a fictional payment record."""
        if not isinstance(selection,dict) or set(selection) != {'bank','method'}:
            raise ValueError('Choose a demo bank and payment method. Do not submit real payment details.')
        bank,method=selection['bank'],selection['method']
        if not isinstance(bank,str) or bank not in BANKS:
            raise ValueError('Choose one of the four fictional banks.')
        if not isinstance(method,str) or method not in METHODS:
            raise ValueError('Choose debit card, credit card or net banking.')
        return cls(bank,BANKS[bank],method,METHODS[method],'SIMULATED_PAID',
                   'SBPAY-'+uuid4().hex[:12].upper(),amount)

    @classmethod
    def from_saved(cls, value, booking_total):
        try:
            payment=cls(**value)
        except (TypeError,ValueError) as error:
            raise ValueError('Invalid saved payment.') from error
        if (not isinstance(payment.bank_id,str) or payment.bank_id not in BANKS
                or payment.bank_name != BANKS[payment.bank_id]
                or not isinstance(payment.method,str) or payment.method not in METHODS
                or payment.method_name != METHODS[payment.method]
                or payment.status != 'SIMULATED_PAID' or payment.currency != 'IDR'
                or type(payment.amount) is not int or payment.amount != booking_total
                or not isinstance(payment.transaction_id,str)
                or not re.fullmatch(r'SBPAY-[A-F0-9]{12}',payment.transaction_id)):
            raise ValueError('Saved payment does not match this booking.')
        return payment

    def to_dict(self):
        return asdict(self)
