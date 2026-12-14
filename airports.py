"""Shared airport catalogue for search, flight schedules and electronic tickets.

Coordinates are approximate, used only to estimate fictional fares/durations.
"""

AIRPORT_DETAILS = {
    'CGK': {"city": 'Jakarta', "name": 'Soekarno-Hatta International Airport', "country": 'Indonesia',
            "timezone": 'Asia/Jakarta', "latitude": -6.1, "longitude": 106.7},
    'DPS': {"city": 'Bali', "name": 'I Gusti Ngurah Rai International Airport', "country": 'Indonesia',
            "timezone": 'Asia/Makassar', "latitude": -8.7, "longitude": 115.2},
    'SUB': {"city": 'Surabaya', "name": 'Juanda International Airport', "country": 'Indonesia',
            "timezone": 'Asia/Jakarta', "latitude": -7.4, "longitude": 112.8},
    'UPG': {"city": 'Makassar', "name": 'Sultan Hasanuddin International Airport', "country": 'Indonesia',
            "timezone": 'Asia/Makassar', "latitude": -5.1, "longitude": 119.6},
    'KNO': {"city": 'Medan', "name": 'Kualanamu International Airport', "country": 'Indonesia',
            "timezone": 'Asia/Jakarta', "latitude": 3.6, "longitude": 98.9},
    'BPN': {"city": 'Balikpapan', "name": 'Sultan Aji Muhammad Sulaiman Sepinggan Airport', "country": 'Indonesia',
            "timezone": 'Asia/Makassar', "latitude": -1.3, "longitude": 116.9},
    'YIA': {"city": 'Yogyakarta', "name": 'Yogyakarta International Airport', "country": 'Indonesia',
            "timezone": 'Asia/Jakarta', "latitude": -7.9, "longitude": 110.1},
    'BTH': {"city": 'Batam', "name": 'Hang Nadim International Airport', "country": 'Indonesia',
            "timezone": 'Asia/Jakarta', "latitude": 1.1, "longitude": 104.1},
    'SOQ': {"city": 'Sorong / Raja Ampat Gateway', "name": 'Domine Eduard Osok Airport', "country": 'Indonesia',
            "timezone": 'Asia/Jayapura', "latitude": -0.9, "longitude": 131.3},
    'AAP': {"city": 'Samarinda', "name": 'APT Pranoto International Airport', "country": 'Indonesia',
            "timezone": 'Asia/Makassar', "latitude": -0.4, "longitude": 117.2},
    'AMQ': {"city": 'Ambon', "name": 'Pattimura Airport', "country": 'Indonesia',
            "timezone": 'Asia/Jayapura', "latitude": -3.7, "longitude": 128.1},
}

AIRPORTS = {code: details["city"] for code, details in AIRPORT_DETAILS.items()}
AIRPORT_NAMES = {code: details["name"] for code, details in AIRPORT_DETAILS.items()}

# Stable schedule numbers preserve existing domestic booking references.
AIRPORT_SCHEDULE_IDS = dict(zip(AIRPORTS, (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 13)))
