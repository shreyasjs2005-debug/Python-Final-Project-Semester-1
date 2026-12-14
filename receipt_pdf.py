"""A small PDF receipt renderer using only the Python standard library.

The receipt itself uses text, lines, tables and the supplied JPEG logo. The
helper writes ordinary PDF objects; it needs no installed PDF package to run.
"""
from pathlib import Path
import textwrap
from receipt import TicketReceipt
from models import money
from airline_details import CONTACT

FONT_WIDTHS = {32: 278, 33: 278, 34: 355, 35: 556, 36: 556, 37: 889, 38: 667, 39: 191, 40: 333, 41: 333, 42: 389, 43: 584, 44: 278, 45: 333, 46: 278, 47: 278, 48: 556, 49: 556, 50: 556, 51: 556, 52: 556, 53: 556, 54: 556, 55: 556, 56: 556, 57: 556, 58: 278, 59: 278, 60: 584, 61: 584, 62: 584, 63: 556, 64: 1015, 65: 667, 66: 667, 67: 722, 68: 722, 69: 667, 70: 611, 71: 778, 72: 722, 73: 278, 74: 500, 75: 667, 76: 556, 77: 833, 78: 722, 79: 778, 80: 667, 81: 778, 82: 722, 83: 667, 84: 611, 85: 722, 86: 667, 87: 944, 88: 667, 89: 667, 90: 611, 91: 278, 92: 278, 93: 278, 94: 469, 95: 556, 96: 333, 97: 556, 98: 556, 99: 500, 100: 556, 101: 556, 102: 278, 103: 556, 104: 556, 105: 222, 106: 222, 107: 500, 108: 222, 109: 833, 110: 556, 111: 556, 112: 556, 113: 556, 114: 333, 115: 500, 116: 278, 117: 556, 118: 500, 119: 722, 120: 500, 121: 500, 122: 500, 123: 334, 124: 260, 125: 334, 126: 584, 127: 761, 128: 761, 129: 761, 130: 761, 131: 761, 132: 761, 133: 761, 134: 761, 135: 761, 136: 761, 137: 761, 138: 761, 139: 761, 140: 761, 141: 761, 142: 761, 143: 761, 144: 761, 145: 761, 146: 761, 147: 761, 148: 761, 149: 761, 150: 761, 151: 761, 152: 761, 153: 761, 154: 761, 155: 761, 156: 761, 157: 761, 158: 761, 159: 761, 160: 278, 161: 333, 162: 556, 163: 556, 164: 556, 165: 556, 166: 260, 167: 556, 168: 333, 169: 737, 170: 370, 171: 556, 172: 584, 173: 333, 174: 737, 175: 333, 176: 400, 177: 584, 178: 333, 179: 333, 180: 333, 181: 556, 182: 537, 183: 278, 184: 333, 185: 333, 186: 365, 187: 556, 188: 834, 189: 834, 190: 834, 191: 611, 192: 667, 193: 667, 194: 667, 195: 667, 196: 667, 197: 667, 198: 1000, 199: 722, 200: 667, 201: 667, 202: 667, 203: 667, 204: 278, 205: 278, 206: 278, 207: 278, 208: 722, 209: 722, 210: 778, 211: 778, 212: 778, 213: 778, 214: 778, 215: 584, 216: 778, 217: 722, 218: 722, 219: 722, 220: 722, 221: 667, 222: 667, 223: 611, 224: 556, 225: 556, 226: 556, 227: 556, 228: 556, 229: 556, 230: 889, 231: 500, 232: 556, 233: 556, 234: 556, 235: 556, 236: 278, 237: 278, 238: 278, 239: 278, 240: 556, 241: 556, 242: 556, 243: 556, 244: 556, 245: 556, 246: 556, 247: 584, 248: 611, 249: 556, 250: 556, 251: 556, 252: 556, 253: 500, 254: 556, 255: 500}


class PdfDocument:
    WIDTH, HEIGHT = 595.28, 841.89
    MARGIN = 30
    BLUE = (0.08, 0.24, 0.51)

    def __init__(self):
        self.pages = [[]]
        self.y = 28

    @staticmethod
    def clean(value):
        return str(value).replace('–','-').replace('—','-').replace('’',"'").replace('×','x').encode('cp1252','replace').decode('cp1252')

    def command(self, value):
        self.pages[-1].append(value)

    def ensure(self, height):
        if self.y + height > self.HEIGHT - 30:
            self.pages.append([])
            self.y = 24
            self.text(30,self.y,'SKYAIR BINUS - ELECTRONIC TICKET RECEIPT (continued)',8,True,self.BLUE)
            self.y += 20
            self.line(30,self.y,self.WIDTH-30,self.y)
            self.y += 13

    def text(self,x,y,value,size=9,bold=False,color=(.12,.14,.18)):
        safe=self.clean(value).replace('\\','\\\\').replace('(','\\(').replace(')','\\)')
        self.command('{} {} {} rg BT /{} {} Tf 1 0 0 1 {:.2f} {:.2f} Tm ({}) Tj ET'.format(*color,'F2' if bold else 'F1',size,x,self.HEIGHT-y-size,safe))

    def line(self,x1,y1,x2,y2):
        self.command('.16 .28 .48 RG .6 w {:.2f} {:.2f} m {:.2f} {:.2f} l S'.format(x1,self.HEIGHT-y1,x2,self.HEIGHT-y2))

    def rect(self,x,y,w,h,color):
        self.command('{} {} {} rg {:.2f} {:.2f} {:.2f} {:.2f} re f'.format(*color,x,self.HEIGHT-y-h,w,h))

    def measure(self,text,size,bold=False):
        return sum(FONT_WIDTHS.get(ord(c),600) for c in self.clean(text))*size/1000*(1.055 if bold else 1)

    def wrap(self,value,width,size=9,bold=False):
        result=[]
        for paragraph in self.clean(value).split('\n'):
            current=''
            for word in paragraph.split():
                if current and self.measure(current+' '+word,size,bold)>width:
                    result.append(current);current=''
                while self.measure(word,size,bold)>width:
                    end=1
                    while end<len(word) and self.measure(word[:end+1],size,bold)<=width: end+=1
                    if current: result.append(current);current=''
                    result.append(word[:end]);word=word[end:]
                current=(current+' '+word).strip()
            result.append(current)
        return result

    def paragraph(self,text,size=9,bold=False):
        lines=self.wrap(text,self.WIDTH-60,size,bold)
        for line in lines:
            self.ensure(size+4)
            self.text(30,self.y,line,size,bold)
            self.y+=size+4
        self.y+=7

    def heading(self,text,band=False):
        self.ensure(42)
        if band:
            self.rect(30,self.y,self.WIDTH-60,23,self.BLUE)
            self.text(38,self.y+4,text,12,True,(1,1,1));self.y+=31
        else:
            self.text(30,self.y,text,10,True,self.BLUE);self.y+=21

    def table(self,headers,rows,widths,size=8):
        def draw_row(values,heading=False):
            lines=[self.wrap(value,width-12,size,heading) for value,width in zip(values,widths)]
            height=max(len(cell) for cell in lines)*(size+3)+14
            self.ensure(height)
            self.rect(30,self.y,sum(widths),height,self.BLUE if heading else (.963,.97,.98))
            x=30
            for width,cell in zip(widths,lines):
                for j,line in enumerate(cell):
                    self.text(x+6,self.y+6+j*(size+3),line,size,heading,(1,1,1) if heading else (.12,.14,.18))
                x+=width
            self.y+=height
        # Keep each row intact. Repeat column labels after a page break.
        header_height=max(len(self.wrap(v,w-12,size,True)) for v,w in zip(headers,widths))*(size+3)+14
        first_height=max(len(self.wrap(v,w-12,size)) for v,w in zip(rows[0],widths))*(size+3)+14 if rows else 0
        self.ensure(header_height+first_height)
        draw_row(headers,True)
        for row in rows:
            needed=max(len(self.wrap(v,w-12,size)) for v,w in zip(row,widths))*(size+3)+14
            if self.y+needed>self.HEIGHT-30:
                self.ensure(needed+header_height)
                draw_row(headers,True)
            draw_row(row)
        self.y+=12

    def to_bytes(self):
        logo=Path(__file__).parent/'static/assets/skyair-binus-logo-print.jpg'
        objects=[b'', b'', b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
                 b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>']
        image=logo.read_bytes()
        objects.append(b'<< /Type /XObject /Subtype /Image /Width 1774 /Height 887 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length '+str(len(image)).encode()+b' >>\nstream\n'+image+b'\nendstream')
        page_ids=[]
        for commands in self.pages:
            content='\n'.join(commands).encode('cp1252')
            content_id=len(objects)+1
            objects.append(b'<< /Length '+str(len(content)).encode()+b' >>\nstream\n'+content+b'\nendstream')
            page_id=len(objects)+1;page_ids.append(page_id)
            objects.append(('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> /XObject << /Logo 5 0 R >> >> /Contents %d 0 R >>'%(self.WIDTH,self.HEIGHT,content_id)).encode())
        objects[0]=b'<< /Type /Catalog /Pages 2 0 R >>'
        objects[1]=('<< /Type /Pages /Count %d /Kids [%s] >>'%(len(page_ids),' '.join(str(i)+' 0 R' for i in page_ids))).encode()
        result=bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n');offsets=[0]
        for i,obj in enumerate(objects,1):
            offsets.append(len(result));result.extend(str(i).encode()+b' 0 obj\n'+obj+b'\nendobj\n')
        start=len(result);result.extend(('xref\n0 %d\n0000000000 65535 f \n'%len(offsets)).encode())
        for offset in offsets[1:]: result.extend(('%010d 00000 n \n'%offset).encode())
        result.extend(('trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n'%(len(offsets),start)).encode())
        return bytes(result)


class ReceiptPdf:
    def __init__(self, booking):
        self.receipt=TicketReceipt(booking)

    def render(self):
        receipt=self.receipt;b=receipt.booking;doc=PdfDocument();width=doc.WIDTH-60
        doc.command('q 150 0 0 75 30 {:.2f} cm /Logo Do Q'.format(doc.HEIGHT-100))
        doc.text(205,36,'SKYAIR BINUS',21,True,doc.BLUE)
        doc.text(205,65,'Electronic ticket receipt',12,False,doc.BLUE)
        doc.y=111
        doc.table(['BOOKING DETAILS','ISSUING OFFICE'],[[
            'Booking reference: '+b.reference+'\nStatus: '+b.status+'\nIssue date: '+receipt.date(b.created_at)+'\nFictional demonstration - not valid for travel',
            'SkyAir BINUS\nLocal online booking office\nJakarta, Indonesia\nCustomer support: '+CONTACT['phone']+'\n'+CONTACT['email']]], [width*.55,width*.45],9)
        doc.table(['Passenger','Type','Receipt ticket ID'],[[p['name'],p['kind'].title(),'SB-'+b.reference+'-'+str(i+1).zfill(2)] for i,p in enumerate(receipt.people)],[width*.46,width*.18,width*.36],9)
        doc.heading('ELECTRONIC TICKET RECEIPT',True)
        doc.paragraph(receipt.INTRO);doc.paragraph(receipt.CHECK_IN)
        for index,leg in enumerate(receipt.legs):
            row,flight,duration=receipt.flight_rows(leg)
            doc.ensure(160)
            doc.heading('RETURN FLIGHT' if index else 'OUTBOUND FLIGHT')
            doc.table(['From','To','Flight','Departure','Arrival','Last check-in'],[row],[width*.25,width*.25,width*.085,width*.14,width*.14,width*.135],8)
            doc.paragraph('Class / fare: '+flight.product()['cabin']+' / '+flight.product()['name']+'\nOperated and marketed by: SkyAir BINUS | Booking status: '+b.status+'\nNot valid before / after: '+receipt.date(flight.travel_date)+' | Duration: {}h {}m'.format(duration//60,duration%60),8)
            doc.table(['Passenger','Seat','Included baggage','Extra'],[[p['name'],receipt.seat(p,index),receipt.luggage(p,flight),'None' if p['kind']=='infant' else str(b.baggage_kg)+' kg'] for p in receipt.people],[width*.28,width*.32,width*.25,width*.15],8)
            doc.paragraph('Flight total: '+money(leg['total']),9,True)
        refund=b.refund_amount if b.refund_amount is not None else b.cancellation_refund()
        doc.table(['PAYMENT DETAILS','FARE DETAILS'],[[
            '\n'.join(receipt.payment_lines())+'\nNo money collected - demonstration only\nFare calculation: '+' + '.join(leg['flight']['number']+' '+money(leg['total']) for leg in receipt.legs)+'\nCancellation refund: '+money(refund),
            'Base fare: '+money(b.base_fare)+'\nSeat selection: '+money(b.seat_fee)+'\nAdditional baggage: '+money(b.baggage_fee)+'\nSeparate taxes / carrier fees: '+money(0)+'\nTotal amount: '+money(b.total)]],[width*.5,width*.5],9)
        doc.heading('RECEIPT REMARKS');doc.paragraph(receipt.REMARKS)
        doc.heading('BAGGAGE POLICY');doc.paragraph(receipt.BAGGAGE);doc.paragraph(receipt.PIECES)
        doc.heading('Hand Luggage');doc.paragraph(receipt.HAND)
        return doc.to_bytes()
