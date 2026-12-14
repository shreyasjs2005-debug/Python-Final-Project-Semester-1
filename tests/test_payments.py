"""Fictional bank/method selections, saved transactions and support contacts."""
import json
import unittest
from datetime import date,timedelta
import test_api as base_api
from airline_details import CONTACT
from booking_system import AirlineBookingSystem
from payments import BANKS,METHODS
from storage import StorageError


class PaymentTests(unittest.TestCase):
    setUp=base_api.ApiTests.setUp
    stop=base_api.ApiTests.stop
    request=base_api.ApiTests.request
    book=base_api.ApiTests.book

    def test_config_has_four_banks_three_methods_and_support_contacts(self):
        _,config,_=self.request('GET','/api/config')
        self.assertEqual(len(config['payment_banks']),4)
        self.assertEqual(config['payment_banks']['binus_finance'],'BINUS Finance')
        self.assertEqual(config['payment_banks']['ev_bank'],'EV Bank')
        self.assertEqual(set(config['payment_methods']),{'debit_card','credit_card','net_banking'})
        self.assertEqual(config['contact'],CONTACT)
        self.assertEqual(CONTACT['email'],'shreyas.jingade@binus.ac.id')
        self.assertEqual(CONTACT['phone'],'+62 88211672036')

    def test_all_twelve_bank_and_method_combinations(self):
        offset=1
        for bank in BANKS:
            for method in METHODS:
                with self.subTest(bank=bank,method=method):
                    day=(date.today()+timedelta(days=offset)).isoformat();offset+=1
                    b=self.book(flight_id='AB101-'+day,payment={'bank':bank,'method':method},total=1)
                    payment=b['payment']
                    self.assertEqual(payment['bank_name'],BANKS[bank])
                    self.assertEqual(payment['method_name'],METHODS[method])
                    self.assertEqual(payment['amount'],b['total'])
                    self.assertNotEqual(payment['amount'],1)
                    self.assertEqual(payment['status'],'SIMULATED_PAID')
                    self.assertRegex(payment['transaction_id'],r'^SBPAY-[A-F0-9]{12}$')

    def test_invalid_payment_cannot_reserve_any_seat(self):
        payments=[None,{},[],{'bank':'unknown','method':'debit_card'},
                  {'bank':'ev_bank','method':'wire'}, {'bank':[],'method':'credit_card'},
                  {'bank':'ev_bank','method':'credit_card','card_number':'DEMO'},
                  {'bank':'ev_bank','method':'net_banking','amount':1,'status':'PAID'}]
        for payment in payments:
            self.assertEqual(self.request('POST','/api/bookings',{**self.fields,'payment':payment})[0],400)
        self.assertFalse(self.system.bookings)
        self.assertFalse(self.system.occupied_seats(self.fields['flight_id']))

    def test_group_payment_survives_reload_and_appears_on_receipts(self):
        payload={'flight_id':self.fields['flight_id'],'fare_family':'eco_comfort','baggage_kg':0,
                 'passengers':[{'name':'Demo Adult','kind':'adult','seat':'3C'},
                               {'name':'Demo Child','kind':'child','seat':'3D'}],
                 'payment':{'bank':'binus_finance','method':'net_banking'}}
        status,data,_=self.request('POST','/api/bookings',payload)
        self.assertEqual(status,201,data);b=data['booking'];ref=b['reference']
        loaded=AirlineBookingSystem(self.root/'data.json',self.root/'tickets')
        self.assertEqual(loaded.find(ref).payment,b['payment'])
        self.assertEqual(b['payment']['amount'],1_700_000)
        _,receipt,_=self.request('GET','/api/bookings/'+ref+'/receipt')
        _,pdf,_=self.request('GET','/api/bookings/'+ref+'/ticket.pdf')
        for text in ['BINUS Finance','Net banking',b['payment']['transaction_id'],CONTACT['phone'],CONTACT['email']]:
            self.assertIn(text,receipt['html'])
            self.assertIn(text,loaded.ticket_text(ref))
            self.assertIn(text.encode(),pdf)
        self.assertTrue(loaded.ticket_text(ref).rstrip().endswith("These are the fictional airline's demonstration rules."))
        self.request('POST','/api/bookings/'+ref+'/cancel',{})
        self.assertEqual(self.system.find(ref).payment,b['payment'])
        self.assertFalse(self.system.occupied_seats(self.fields['flight_id']))

    def test_tampered_saved_payment_is_rejected(self):
        self.book(payment={'bank':'ev_bank','method':'credit_card'})
        path=self.root/'data.json';data=json.loads(path.read_text())
        data['bookings'][0]['payment']['amount']=1;path.write_text(json.dumps(data))
        with self.assertRaises(StorageError):
            AirlineBookingSystem(path,self.root/'tickets')

    def test_older_bookings_without_bank_still_load(self):
        b=self.book();path=self.root/'data.json';data=json.loads(path.read_text())
        data['bookings'][0].pop('payment');path.write_text(json.dumps(data))
        loaded=AirlineBookingSystem(path,self.root/'tickets')
        self.assertIsNone(loaded.find(b['reference']).payment)
        self.assertIn('bank not recorded',loaded.ticket_text(b['reference']))

if __name__=='__main__':
    unittest.main()
