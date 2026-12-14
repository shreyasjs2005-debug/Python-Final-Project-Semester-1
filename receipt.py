"""SkyAir BINUS receipt content shared by the screen, PDF and text ticket."""
from datetime import datetime, timedelta
from html import escape
from models import AIRPORTS, Flight, money
from airline_details import CONTACT

from airports import AIRPORT_NAMES


class TicketReceipt:
    """Build a receipt from saved booking facts, ending at Hand Luggage."""
    INTRO = ('Your electronic ticket is stored in the local booking system. Keep your booking reference '
             'and a copy of this receipt to find your reservation in My trips.')
    CHECK_IN = ('Demonstration check-in: opens 3 hours before departure and closes 1 hour before departure. '
                'All flight times below are local to the respective airport.')
    REMARKS = ('Use My trips and your booking reference to view the latest reservation status or cancel '
               'your journey. Payment and refunds in this coursework application are simulated.')
    BAGGAGE = ('The included checked-baggage allowance is shown for each flight and applies to every adult '
               'and child. Any additional baggage purchased is shown separately and applies per adult or '
               'child on each flight. Lap infants do not receive a separate checked-baggage allowance.')
    PIECES = ('For piece-based allowances, an Economy bag is limited to 23 kg and a Business bag to 32 kg. '
              'No individual checked bag may exceed 32 kg. Baggage above the booked allowance requires '
              'additional arrangements; the app only offers the extra weights shown in your booking.')
    HAND = ('One bag per adult or child, measuring no more than 56 cm x 36 cm x 23 cm (115 cm in total) '
            'and weighing no more than 7 kg. A small personal item must fit under the seat. Lap infants '
            'share their accompanying adult\'s hand-luggage allowance. Oversized or overweight bags may '
            'need to be checked into the aircraft hold. These are the fictional airline\'s demonstration rules.')

    def __init__(self, booking):
        self.booking = booking
        self.legs = booking.legs()
        self.people = booking.passengers or [{'name':booking.passenger,'kind':'adult',
                         'seat':booking.seat,'return_seat':booking.return_seat,'guardian_index':None}]

    @staticmethod
    def date(value):
        return datetime.fromisoformat(value).strftime('%d %b %Y')

    def seat(self, person, index):
        if person['kind'] == 'infant':
            return "On " + self.people[person['guardian_index']]['name'] + "'s lap"
        return person['return_seat'] if index else person['seat']

    def luggage(self, person, flight):
        return 'No separate allowance' if person['kind'] == 'infant' else flight.product()['baggage']

    def flight_rows(self, leg):
        flight = Flight(**leg['flight'])
        last_check_in = flight.departure_moment() - timedelta(hours=1)
        duration = int((flight.arrival_moment()-flight.departure_moment()).total_seconds()//60)
        return [AIRPORTS[flight.origin]+' ('+flight.origin+')\n'+AIRPORT_NAMES[flight.origin],
                AIRPORTS[flight.destination]+' ('+flight.destination+')\n'+AIRPORT_NAMES[flight.destination],
                flight.number,
                flight.departure+'\n'+self.date(flight.travel_date),
                flight.arrival+'\n'+flight.arrival_moment().strftime('%d %b %Y'),
                last_check_in.strftime('%H:%M\n%d %b %Y')], flight, duration

    def payment_lines(self):
        if not self.booking.payment:
            return ['Form of payment: Simulated payment - bank not recorded']
        payment=self.booking.payment
        return ['Bank: '+payment['bank_name'], 'Form of payment: '+payment['method_name'],
                'Payment status: Simulated paid', 'Transaction: '+payment['transaction_id'],
                'Payment amount: '+money(payment['amount'])]

    def html(self):
        b = self.booking
        e = lambda value: escape(str(value), quote=True)
        people = ''.join('<tr><td>'+e(p['name'])+'</td><td>'+e(p['kind'].title())+'</td><td>'+e('SB-'+b.reference+'-'+str(i+1).zfill(2))+'</td></tr>' for i,p in enumerate(self.people))
        sections = []
        for index,leg in enumerate(self.legs):
            row,f,duration = self.flight_rows(leg)
            route = ''.join('<td>'+e(value).replace('\n','<br>')+'</td>' for value in row)
            seats = ''.join('<tr><td>'+e(p['name'])+'</td><td>'+e(self.seat(p,index))+'</td><td>'+e(self.luggage(p,f))+'</td><td>'+('None' if p['kind']=='infant' else str(b.baggage_kg)+' kg')+'</td></tr>' for p in self.people)
            sections.append('<section class="receipt-flight"><h3>'+('RETURN FLIGHT' if index else 'OUTBOUND FLIGHT')+'</h3><div class="receipt-table-scroll"><table class="receipt-flight-table"><thead><tr>'+''.join('<th>'+v+'</th>' for v in ['From','To','Flight','Departure','Arrival','Last check-in'])+'</tr></thead><tbody><tr>'+route+'</tr></tbody></table></div><dl class="receipt-flight-facts"><div><dt>Class / fare</dt><dd>'+e(f.product()['cabin']+' / '+f.product()['name'])+'</dd></div><div><dt>Operated &amp; marketed by</dt><dd>SkyAir BINUS</dd></div><div><dt>Booking status</dt><dd>'+e(b.status)+'</dd></div><div><dt>Duration</dt><dd>'+str(duration//60)+'h '+str(duration%60)+'m</dd></div><div><dt>Not valid before / after</dt><dd>'+e(self.date(f.travel_date))+'</dd></div><div><dt>Flight total</dt><dd>'+e(money(leg['total']))+'</dd></div></dl><div class="receipt-table-scroll"><table class="receipt-seat-table"><thead><tr><th>Passenger</th><th>Seat</th><th>Included baggage</th><th>Extra baggage</th></tr></thead><tbody>'+seats+'</tbody></table></div></section>')
        return '<article class="receipt-document" aria-label="Electronic ticket receipt"><header class="receipt-header"><img src="/assets/skyair-binus-logo.png" alt="SkyAir BINUS" width="1774" height="887"><div><strong>SKYAIR BINUS</strong><span>Electronic ticket receipt</span></div></header><div class="receipt-meta"><div><p><b>Booking reference:</b> '+e(b.reference)+'</p><p><b>Status:</b> '+e(b.status)+'</p><p><b>Issue date:</b> '+e(self.date(b.created_at))+'</p><p class="receipt-demo">Fictional coursework receipt · Not valid for travel</p></div><div><b>Issuing office</b><p>SkyAir BINUS<br>Local online booking office<br>Jakarta, Indonesia</p><p><b>Customer support</b><br><a href="'+e(CONTACT['phone_link'])+'">'+e(CONTACT['phone'])+'</a><br><a href="mailto:'+e(CONTACT['email'])+'">'+e(CONTACT['email'])+'</a></p></div></div><div class="receipt-table-scroll"><table class="receipt-people"><thead><tr><th>Passenger</th><th>Type</th><th>Receipt ticket ID</th></tr></thead><tbody>'+people+'</tbody></table></div><h2 class="receipt-band">ELECTRONIC TICKET RECEIPT</h2><p>'+e(self.INTRO)+'</p><p>'+e(self.CHECK_IN)+'</p>'+''.join(sections)+'<section class="receipt-payment"><div><h3>PAYMENT DETAILS</h3>'+''.join('<p>'+e(line)+'</p>' for line in self.payment_lines())+'<p><b>Fare calculation:</b> '+e(' + '.join(leg['flight']['number']+' '+money(leg['total']) for leg in self.legs))+'</p><p><b>Cancellation refund:</b> '+e(money(b.refund_amount if b.refund_amount is not None else b.cancellation_refund()))+'</p></div><div><h3>FARE DETAILS</h3><dl>'+''.join('<div><dt>'+label+'</dt><dd>'+e(value)+'</dd></div>' for label,value in [('Base fare',money(b.base_fare)),('Seat selection',money(b.seat_fee)),('Additional baggage',money(b.baggage_fee)),('Separate taxes / carrier fees',money(0)),('Total amount',money(b.total))])+'</dl></div></section><section class="receipt-remarks"><h3>RECEIPT REMARKS</h3><p>'+e(self.REMARKS)+'</p><h4>BAGGAGE POLICY</h4><p>'+e(self.BAGGAGE)+'</p><p>'+e(self.PIECES)+'</p><h4>Hand Luggage</h4><p>'+e(self.HAND)+'</p></section></article>'

    def text(self):
        b = self.booking
        lines=['SKYAIR BINUS - ELECTRONIC TICKET RECEIPT','FICTIONAL DEMONSTRATION - NOT VALID FOR TRAVEL',
               'Booking reference: '+b.reference,'Status: '+b.status,'Issue date: '+self.date(b.created_at),
               'Issuing office: SkyAir BINUS, Local online booking office, Jakarta, Indonesia',
               'Customer support: '+CONTACT['phone']+' | '+CONTACT['email'],'', 'PASSENGERS']
        for i,p in enumerate(self.people):
            lines.append('{}: {} | Ticket ID: SB-{}-{:02d}'.format(p['kind'].title(),p['name'],b.reference,i+1))
        lines.extend(['','ELECTRONIC TICKET RECEIPT',self.INTRO,self.CHECK_IN])
        for index,leg in enumerate(self.legs):
            row,f,duration=self.flight_rows(leg)
            lines.extend(['','RETURN FLIGHT' if index else 'OUTBOUND FLIGHT','Flight: '+f.number,
                          'From: '+row[0].replace('\n',' | '),'To: '+row[1].replace('\n',' | '),
                          'Departure: '+row[3].replace('\n',' | '),'Arrival: '+row[4].replace('\n',' | '),
                          'Last check-in: '+row[5].replace('\n',' | '),
                          'Class / fare: '+f.product()['cabin']+' / '+f.product()['name'],
                          'Operated and marketed by: SkyAir BINUS','Booking status: '+b.status,
                          'Not valid before / after: '+self.date(f.travel_date),
                          'Duration: {}h {}m'.format(duration//60,duration%60)])
            for p in self.people:
                lines.append(p['kind'].title()+': '+p['name']+' | '+self.seat(p,index)+' | '+self.luggage(p,f)+
                             ' | Extra baggage: '+('None' if p['kind']=='infant' else str(b.baggage_kg)+' kg'))
            lines.append('Flight total: '+money(leg['total']))
        lines.extend(['','PAYMENT DETAILS',*self.payment_lines(), 'No money collected - demonstration only',
                      'Cancellation refund: '+money(b.refund_amount if b.refund_amount is not None else b.cancellation_refund()),
                      'FARE DETAILS','Base fare: '+money(b.base_fare),'Seat selection: '+money(b.seat_fee),
                      'Additional baggage: '+money(b.baggage_fee),'Separate taxes / carrier fees: '+money(0),
                      'Total amount: '+money(b.total),'','RECEIPT REMARKS',self.REMARKS,'',
                      'BAGGAGE POLICY',self.BAGGAGE,self.PIECES,'','Hand Luggage',self.HAND])
        return '\n'.join(lines)+'\n'
