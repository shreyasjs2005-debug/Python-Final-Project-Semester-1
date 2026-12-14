"""Receipt boundary, safe HTML and downloadable PDF integration."""
import unittest
import test_api as base_api
from receipt import TicketReceipt


class ReceiptTests(unittest.TestCase):
    setUp = base_api.ApiTests.setUp
    stop = base_api.ApiTests.stop
    request = base_api.ApiTests.request
    book = base_api.ApiTests.book

    def test_text_receipt_stops_after_hand_luggage(self):
        booking=self.book()
        text=self.system.ticket_text(booking['reference'])
        self.assertTrue(text.rstrip().endswith(TicketReceipt.HAND))
        self.assertIn('PAYMENT DETAILS',text)
        self.assertIn('FARE DETAILS',text)
        self.assertIn('RECEIPT REMARKS',text)
        self.assertIn('Hand Luggage',text)
        self.assertNotIn('LEGAL AND PASSENGER NOTICES',text)
        self.assertNotIn('SriLankan',text)

    def test_receipt_uses_saved_names_and_escapes_html(self):
        booking=self.book(passenger='<img src=x onerror="alert(1)">')
        status,receipt,_=self.request('GET','/api/bookings/'+booking['reference']+'/receipt')
        self.assertEqual(status,200)
        self.assertIn('&lt;img src=x',receipt['html'])
        self.assertNotIn('<img src=x',receipt['html'])
        self.assertTrue(receipt['html'].endswith('</p></section></article>'))
        self.assertIn(booking['reference'],receipt['html'])

    def test_pdf_download_and_export_are_real_pdf_files(self):
        booking=self.book()
        status,pdf,headers=self.request('GET','/api/bookings/'+booking['reference']+'/ticket.pdf')
        self.assertEqual(status,200)
        self.assertEqual(headers['Content-Type'],'application/pdf')
        self.assertIn('.pdf',headers['Content-Disposition'])
        self.assertTrue(pdf.startswith(b'%PDF-1.4'))
        self.assertTrue(pdf.rstrip().endswith(b'%%EOF'))
        self.assertIn(b'/Type /Pages',pdf)
        self.assertIn(b'Hand Luggage',pdf)
        self.assertIn(booking['reference'].encode(),pdf)
        self.assertEqual((self.root/'tickets'/(booking['reference']+'.pdf')).read_bytes(),pdf)

    def test_cancelled_pdf_and_receipt_use_current_status(self):
        booking=self.book();ref=booking['reference']
        self.request('POST','/api/bookings/'+ref+'/cancel',{})
        _,pdf,_=self.request('GET','/api/bookings/'+ref+'/ticket.pdf')
        _,receipt,_=self.request('GET','/api/bookings/'+ref+'/receipt')
        self.assertIn(b'CANCELLED',pdf)
        self.assertIn('CANCELLED',receipt['html'])

    def test_long_family_receipt_keeps_all_people_and_final_section(self):
        people=[{'name':'Demonstration Passenger '+chr(65+i)+' With A Long Surname', 'kind':'adult',
                 'seat':str(3+i//6)+'ABCDEF'[i%6]} for i in range(9)]
        status,data,_=self.request('POST','/api/bookings',{'flight_id':self.fields['flight_id'],
            'fare_family':'eco_comfort','baggage_kg':0,'passengers':people})
        self.assertEqual(status,201,data)
        ref=data['booking']['reference']
        pdf=self.system.ticket_pdf(ref)
        self.assertIn(b'Hand Luggage',pdf)
        for person in people:
            self.assertIn(person['name'],self.system.ticket_text(ref))
        self.assertEqual(len(self.system.occupied_seats(self.fields['flight_id'])),9)

if __name__=='__main__':
    unittest.main()
