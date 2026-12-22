"""BOM extras for tools/boardgen/bom.py and gen/packages.py. Mouser and DigiKey numbers looked up 2026-12-21 through
the pcbparts Mouser/DigiKey tools (active and in stock at lookup unless the Notes say otherwise).
SC10-21EWA: in stock at Mouser, but no lifecycle status is stated by Mouser or Kingbright (checked 2026-12-22).
Jameco numbers (JAMECO): from jameco.com search results 2026-12-21 (the site blocked direct page reads), so check
each on its page before ordering; Jameco's equivalents are carbon-film / generic where noted."""
TITLE = ('Chilkoot fast clock rev 3 - through-hole BOM (2026-12-21). Panel parts are wired to the terminals, '
         'not on the board. J7 (DC jack) is optional: use J1 or J7 for 12 V.')
R = lambda v, mpn, mou, dk, note='': {'Description': 'Resistor %s 1/4 W 1%% metal film, axial' % v, 'Manufacturer': 'YAGEO',
                                     'MPN': mpn, 'Mouser': mou, 'DigiKey': dk, 'Package': 'Axial DIN0207, 7.62 mm (0.3 in) pitch',
                                     'Notes': note}
TB2 = {'Description': 'Terminal block 2-pos 5.08 mm, screw, PCB', 'Manufacturer': 'Phoenix Contact', 'MPN': '1715721',
       'Mouser': '651-1715721', 'DigiKey': '277-1263-ND', 'Package': 'Terminal block 2-pos 5.08 mm (MKDS 1,5/2-5,08)'}
TB3 = {'Description': 'Terminal block 3-pos 5.08 mm, screw, PCB', 'Manufacturer': 'Phoenix Contact', 'MPN': '1715734',
       'Mouser': '651-1715734', 'DigiKey': '277-1264-ND', 'Package': 'Terminal block 3-pos 5.08 mm (MKDS 1,5/3-5,08)'}
C01 = {'Description': 'Ceramic capacitor 0.1 uF 50 V X7R, radial, 5.08 mm lead spacing', 'Manufacturer': 'KEMET',
       'MPN': 'C322C104K5R5TA', 'Mouser': '80-C322C104K5R5TA', 'DigiKey': '399-4329-ND', 'Package': 'Radial, 5.08 mm lead spacing',
       'Notes': 'Mouser 80-C322C104K5R5TA ships the ammo-pack C322C104K5R5TA7305, same part'}
EXTRA = {
    ('CD40192BE', ''): {'Description': 'CMOS BCD up/down counter (CD40192B)', 'Manufacturer': 'Texas Instruments', 'MPN': 'CD40192BE',
                        'Mouser': '595-CD40192BE', 'DigiKey': '296-3509-5-ND', 'Package': 'DIP-16 (PDIP), in a 16-pin socket',
                        'Notes': 'stock was low at lookup (DigiKey 663, Mouser 291)'},
    ('CD4511BE', ''): {'Description': 'CMOS BCD to 7-segment latch/decoder/driver', 'Manufacturer': 'Texas Instruments', 'MPN': 'CD4511BE',
                       'Mouser': '595-CD4511BE', 'DigiKey': '296-2072-ND', 'Package': 'DIP-16 (PDIP), in a 16-pin socket'},
    ('CD4081BE', ''): {'Description': 'CMOS quad 2-input AND', 'Manufacturer': 'Texas Instruments', 'MPN': 'CD4081BE',
                       'Mouser': '595-CD4081BE', 'DigiKey': '296-2066-ND', 'Package': 'DIP-14 (PDIP), in a 14-pin socket'},
    ('CD40106BE', ''): {'Description': 'CMOS hex Schmitt-trigger inverter', 'Manufacturer': 'Texas Instruments', 'MPN': 'CD40106BE',
                        'Mouser': '595-CD40106BE', 'DigiKey': '296-3503-5-ND', 'Package': 'DIP-14 (PDIP), in a 14-pin socket'},
    ('NE555P', ''): {'Description': '555 timer (bipolar)', 'Manufacturer': 'Texas Instruments', 'MPN': 'NE555P',
                     'Mouser': '595-NE555P', 'DigiKey': '296-NE555P-ND', 'Package': 'DIP-8 (PDIP), in an 8-pin socket'},
    ('SC10-21EWA', ''): {'Description': '1.0 in single-digit 7-segment display, RED (high-efficiency red), common cathode, right-hand DP',
                         'Manufacturer': 'Kingbright', 'MPN': 'SC10-21EWA', 'Mouser': '604-SC10-21EWA', 'DigiKey': '',
                         'Package': 'THT 10-pin, rows 30.4 mm, 2.54 mm pitch, body 24 x 34 x 10.5 mm',
                         'Notes': 'DigiKey had no exact match at lookup; order from Mouser. DP corner to the bottom (silk "DP")'},
    ('1N4148', ''): {'Description': 'Small-signal diode 100 V 200 mA', 'Manufacturer': 'onsemi', 'MPN': '1N4148',
                     'Mouser': '512-1N4148', 'DigiKey': '1N4148FS-ND', 'Package': 'DO-35 axial, 7.62 mm pitch'},
    ('red 5mm', ''): {'Description': 'LED 5 mm (T-1 3/4), RED diffused, colon dots', 'Manufacturer': 'Kingbright', 'MPN': 'WP7113ID',
                      'Mouser': '604-WP7113ID', 'DigiKey': '754-1264-ND', 'Package': '5 mm round THT, 2.54 mm pitch'},
    ('1k', ''): R('1k', 'MFR-25FBF52-1K', '603-MFR-25FBF52-1K', '1.00KXBK-ND'),
    ('1.5k', ''): R('1.5k', 'MFR-25FBF52-1K5', '603-MFR-25FBF52-1K5', '1.50KXBK-ND'),
    ('10k', ''): R('10k', 'MFR-25FBF52-10K', '603-MFR-25FBF52-10K', '10.0KXBK-ND'),
    ('62k', ''): R('62k', 'MFR-25FBF52-62K', '603-MFR-25FBF52-62K', '13-MFR-25FBF52-62K-ND'),
    ('100k', ''): R('100k', 'MFR-25FBF52-100K', '603-MFR-25FBF52-100K', '100KXBK-ND', 'DigiKey showed 0 in stock at lookup'),
    ('1M', ''): R('1M', 'MFR-25FBF52-1M', '603-MFR-25FBF52-1M', '1.00MXBK-ND'),
    ('0.1u film', ''): {'Description': 'Film capacitor 0.1 uF 63 V polyester (FAST timing)', 'Manufacturer': 'WIMA',
                        'MPN': 'MKS2C031001A00KSSD', 'Mouser': '505-MKS2.1/63/10', 'DigiKey': '1928-MKS2C031001A00KSSD-ND',
                        'Package': 'Radial box 7.2 x 2.5 mm, 5.0 mm pitch'},
    ('0.1u', ''): C01,
    ('0.01u', ''): {'Description': 'Ceramic capacitor 0.01 uF 50 V X7R, radial, 5.08 mm lead spacing', 'Manufacturer': 'KEMET',
                    'MPN': 'C322C103K5R5TA', 'Mouser': '80-C322C103K5R', 'DigiKey': '399-4326-ND', 'Package': 'Radial, 5.08 mm lead spacing'},
    ('1n', ''): {'Description': 'Ceramic capacitor 1 nF (1000 pF) 50 V C0G, radial, 5.08 mm lead spacing', 'Manufacturer': 'KEMET',
                 'MPN': 'C322C102J5G5TA', 'Mouser': '80-C322C102J5G', 'DigiKey': '399-9790-ND', 'Package': 'Radial, 5.08 mm lead spacing'},
    ('100u', ''): {'Description': 'Aluminium electrolytic 100 uF 50 V, 20 %, 105 C (slow timing)', 'Manufacturer': 'Nichicon',
                   'MPN': 'UVZ1H101MPD', 'Mouser': '647-UVZ1H101MPD', 'DigiKey': '493-1341-ND',
                   'Package': 'Radial can 8 x 11.5 mm, 3.5 mm pitch (polarised)'},
    ('10u', ''): {'Description': 'Aluminium electrolytic 10 uF 25 V, 20 %, 85 C (Start of Day RC)', 'Manufacturer': 'KEMET',
                  'MPN': 'ESK106M025AC3AA', 'Mouser': '80-ESK106M025AC3AA', 'DigiKey': '399-ESK106M025AC3AA-ND',
                  'Package': 'Radial can 5 mm dia, 2.0 mm pitch (polarised)'},
    ('12V DC jack', ''): {'Description': 'DC power jack for 2.1 x 5.5 mm plugs (2.0 mm centre pin), right angle, centre positive, 8 A',
                          'Manufacturer': 'Same Sky (CUI)', 'MPN': 'PJ-063AH', 'Mouser': '490-PJ-063AH', 'DigiKey': 'CP-063AH-ND',
                          'Package': 'THT right-angle barrel jack, 10 x 13 x 9 mm', 'Notes': 'J1 or J7 supplies 12 V'},
    ('12V IN', ''): TB2, ('RUN/STOP', ''): TB2, ('START', ''): TB2,
    ('MINUTE', 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal'): TB2,
    ('FAST', ''): TB3, ('RATE', ''): TB3,
    ('100k RATE', ''): {'Description': 'Panel potentiometer 100k linear (rate)', 'Notes': 'panel; wire to J6'},
    ('RUN/STOP toggle', ''): {'Description': 'SPST toggle', 'Notes': 'panel; wire to J2'},
    ('START OF DAY', ''): {'Description': 'Push button, normally open', 'Notes': 'panel; wire to J3'},
    ('MINUTE', ''): {'Description': 'Push button, normally open', 'Notes': 'panel; wire to J4'},
    ('FAST momentary', ''): {'Description': 'SPDT momentary (on)-on toggle or push switch', 'Notes': 'panel; wire to J5 NC/COM/NO'},
}
# not footprints of their own: sockets go under the ICs; the adapter is off-board
SOCKETS = [  # (pins, refs, MPN, Mouser, DigiKey, Jameco)
    (16, ['U2', 'U3', 'U4', 'U5', 'U6', 'U7', 'U8', 'U9'], '1-2199298-4', '571-1-2199298-4', 'A120349-ND', '112222'),
    (14, ['U10', 'U11'], '1-2199298-3', '571-1-2199298-3', 'A120348-ND', '112214'),
    (8, ['U1'], '1-2199298-2', '571-1-2199298-2', 'A120347-ND', '112206'),
]
ADAPTER = {'Description': 'Wall adapter 12 V DC 1 A (12 W), regulated, 2.1 x 5.5 mm plug, centre positive (US plug)',
           'Manufacturer': 'Triad Magnetics', 'MPN': 'WSU120-1000', 'Mouser': '553-WSU120-1000', 'DigiKey': '237-1455-ND',
           'Jameco': '252824 (ReliaPro HK-AR-120A100-US, equivalent)',
           'Notes': 'optional, for J7; any regulated 12 V 1 A centre-positive 2.1 mm adapter'}
JAMECO = {  # value -> Jameco number (equivalent part where Jameco has no exact match)
    'CD4511BE': '13493', 'CD4081BE': '13354', 'CD40106BE': '893179 (or 74C14 44257)', 'NE555P': '27422', '1N4148': '36038',
    'red 5mm': '333973 (generic 5 mm red diffused)', '1k': '690865 (carbon film 5%)', '1.5k': '690902 (carbon film 5%)',
    '10k': '691104 (carbon film 5%)', '62k': '691294 (carbon film 5%)', '100k': '691340 (carbon film 5%)',
    '1M': '691585 (carbon film 5%)', '100u': '29962', '10u': '1946367', '0.1u': '2357287', '0.01u': '15229 (disc)',
    '1n': '15190 (disc)', '0.1u film': '26956 (0.1 uF 100 V Mylar)', '12V DC jack': '137673 (DC-470-2P-R, check footprint fit)',
    '12V IN': '2120647 (On Shore, check 5.08 mm pin fit)', 'RUN/STOP': '2120647', 'START': '2120647', 'MINUTE': '2120647',
    'FAST': '152355', 'RATE': '152355',
    # not stocked: CD40192BE, SC10-21EWA
}
