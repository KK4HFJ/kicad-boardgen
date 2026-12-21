"""BOM extras for tools/boardgen/bom.py. Mouser numbers looked up 2026-12-21 through the pcbparts Mouser tool
(active, in stock unless noted). Blank Mouser = not found in the lookup, buy any part matching the description.
DigiKey numbers were not looked up (shared daily quota)."""
TITLE = 'Chilkoot fast clock rev 2 - through-hole BOM (2026-12-21). Panel parts are wired to the terminals, not on the board.'
R = lambda v, mpn, mou: {'Description': 'Resistor %s 1/4 W 1%% metal film' % v, 'Manufacturer': 'YAGEO', 'MPN': mpn, 'Mouser': mou}
TB2 = {'Description': 'Terminal block 2-pos 5.08 mm', 'Manufacturer': 'Phoenix Contact', 'MPN': 'MKDS 1,5/2-5,08 (1715721)', 'Mouser': '651-1715721'}
TB3 = {'Description': 'Terminal block 3-pos 5.08 mm', 'Manufacturer': 'Phoenix Contact', 'MPN': 'MKDS 1,5/3-5,08 (1715734)', 'Mouser': '651-1715734'}
EXTRA = {
    ('CD40192BE', ''): {'Description': 'BCD up/down counter, DIP-16 (in a 16-pin socket: TE 1-2199298-4, Mouser 571-1-2199298-4)', 'Manufacturer': 'Texas Instruments', 'MPN': 'CD40192BE', 'Mouser': '595-CD40192BE', 'Notes': 'Mouser stock was 291 on lookup'},
    ('CD4511BE', ''): {'Description': 'BCD to 7-segment latch/decoder/driver, DIP-16 (16-pin socket: 571-1-2199298-4)', 'Manufacturer': 'Texas Instruments', 'MPN': 'CD4511BE', 'Mouser': '595-CD4511BE'},
    ('CD4081BE', ''): {'Description': 'Quad 2-input AND, DIP-14 (14-pin socket: TE 1-2199298-3, Mouser 571-1-2199298-3)', 'Manufacturer': 'Texas Instruments', 'MPN': 'CD4081BE', 'Mouser': '595-CD4081BE'},
    ('CD40106BE', ''): {'Description': 'Hex Schmitt inverter, DIP-14 (14-pin socket: 571-1-2199298-3)', 'Manufacturer': 'Texas Instruments', 'MPN': 'CD40106BE', 'Mouser': '595-CD40106BE'},
    ('NE555P', ''): {'Description': '555 timer, DIP-8 (8-pin socket: TE 1-2199298-2, Mouser 571-1-2199298-2)', 'Manufacturer': 'Texas Instruments', 'MPN': 'NE555P', 'Mouser': '595-NE555P'},
    ('SC10-21EWA', ''): {'Description': '1.0 in 7-segment display, red, common cathode', 'Manufacturer': 'Kingbright', 'MPN': 'SC10-21EWA', 'Mouser': '604-SC10-21EWA'},
    ('1N4148', ''): {'Description': 'Small-signal diode DO-35', 'Manufacturer': 'onsemi', 'MPN': '1N4148', 'Mouser': '512-1N4148'},
    ('red 5mm', ''): {'Description': 'LED 5 mm red diffused (colon)', 'Manufacturer': 'Kingbright', 'MPN': 'WP7113ID', 'Mouser': '604-WP7113ID'},
    ('1k', ''): R('1k', 'MFR-25FBF52-1K', '603-MFR-25FBF52-1K'),
    ('1.5k', ''): R('1.5k', 'MFR-25FBF52-1K5', '603-MFR-25FBF52-1K5'),
    ('10k', ''): R('10k', 'MFR-25FBF52-10K', '603-MFR-25FBF52-10K'),
    ('62k', ''): R('62k', 'MFR-25FBF52-62K', '603-MFR-25FBF52-62K'),
    ('100k', ''): R('100k', 'MFR-25FBF52-100K', '603-MFR-25FBF52-100K'),
    ('1M', ''): R('1M', 'MFR-25FBF52-1M', '603-MFR-25FBF52-1M'),
    ('0.1u film', ''): {'Description': 'Film capacitor 0.1 uF 63 V, 5 mm pitch (FAST timing)', 'Manufacturer': 'WIMA', 'MPN': 'MKS2C031001A00KSSD', 'Mouser': '505-MKS2.1/63/10'},
    ('0.1u', ''): {'Description': 'Ceramic capacitor 0.1 uF 50 V X7R, 5.0 mm lead spacing (pad pitch 5.00 mm)', 'Notes': 'not looked up: any 5 mm-pitch 0.1 uF 50 V'},
    ('0.01u', ''): {'Description': 'Ceramic capacitor 0.01 uF 50 V, 5.0 mm lead spacing', 'Notes': 'not looked up'},
    ('1n', ''): {'Description': 'Ceramic capacitor 1 nF 50 V C0G, 5.0 mm lead spacing', 'Notes': 'not looked up'},
    ('100u', ''): {'Description': 'Electrolytic 100 uF 25 V or more, 8 mm dia, 3.5 mm pitch (slow timing: low leakage)', 'Notes': 'not looked up'},
    ('10u', ''): {'Description': 'Electrolytic 10 uF 25 V or more, 5 mm dia, 2.0 mm pitch', 'Notes': 'Nichicon UVR1E100MDD is end of life; any 5 x 11 mm 10 uF'},
    ('12V IN', ''): TB2, ('RUN/STOP', ''): TB2, ('START', ''): TB2, ('MINUTE', 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal'): TB2,
    ('FAST', ''): TB3, ('RATE', ''): TB3,
    ('100k RATE', ''): {'Description': 'Panel potentiometer 100k linear (rate)', 'Notes': 'panel; wire to J6'},
    ('RUN/STOP toggle', ''): {'Description': 'SPST toggle', 'Notes': 'panel; wire to J2'},
    ('START OF DAY', ''): {'Description': 'Push button, normally open', 'Notes': 'panel; wire to J3'},
    ('MINUTE', ''): {'Description': 'Push button, normally open', 'Notes': 'panel; wire to J4'},
    ('FAST momentary', ''): {'Description': 'SPDT momentary (on)-on toggle or push switch', 'Notes': 'panel; wire to J5 NC/COM/NO'},
}
