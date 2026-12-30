"""
Lists shown on the October 2026 conference report (templates/conference/report.html).

These are the starting texts. Staff can change any of them on the page itself
with "Edit Page"; saved edits are stored as ContentBlocks under each key.
"""

COUNTRIES = [
    'Nigeria', 'Ghana', 'Tanzania', 'DR Congo', 'Cameroon', 'Benin Republic', 'Canada',
]

TALKS = [
    {
        'key': 'report.talk_johnvents',
        'title': 'From farm to enterprise',
        'speaker': 'Mr. John Adedamola Alamu',
        'organisation': 'Johnvents Group',
        'summary': 'Connecting research with enterprise, organised farmer groups, finance, processing, '
                   'quality inputs and dependable markets.',
    },
    {
        'key': 'report.talk_africarice',
        'title': 'Rice innovation and coordinated advisory services',
        'speaker': 'Dr. Ali Ibrahim',
        'organisation': 'AfricaRice',
        'summary': 'RiceAdvice Lite and the value of integrating complementary crop-specific advisory '
                   'services through established farmer networks.',
    },
    {
        'key': 'report.talk_ikani',
        'title': 'Scaling digital tools through public–private partnerships',
        'speaker': 'Prof. Emmanuel Ikani',
        'organisation': '',
        'summary': 'Strengthening research–extension partnerships, practical farmer education, precision '
                   'agriculture and continuity of digital services.',
    },
    {
        'key': 'report.talk_psaltry',
        'title': 'Profitability over productivity',
        'speaker': 'Mrs. Yemisi Iranloye',
        'organisation': 'Psaltry International Limited',
        'summary': 'Using AKILIMO’s return-on-investment calculator, farmer records, production costs and '
                   'market information to support informed farm business decisions.',
    },
    {
        'key': 'report.talk_sanni',
        'title': 'Post-harvest management and value addition',
        'speaker': 'Prof. Lateef O. Sanni',
        'organisation': '',
        'summary': 'Preserving the value of production through timely harvesting, storage, processing and '
                   'practical technologies such as solar dryers and hermetic storage.',
    },
    {
        'key': 'report.talk_ocp',
        'title': 'From soil health to farmer wealth',
        'speaker': 'Dr. Donald Madukwe',
        'organisation': 'OCP Africa',
        'summary': 'Improving soil health and profitability through the 4R nutrient stewardship principles: '
                   'Right Source, Right Rate, Right Time and Right Place.',
    },
    {
        'key': 'report.talk_zowasel',
        'title': 'Building input–output markets and agronomy',
        'speaker': 'Mr. Samson Oguntoye',
        'organisation': 'Zowasel',
        'summary': 'Connecting market access, agronomy, finance and traceability through farmer groups, '
                   'cooperatives and coordinated value-chain services.',
    },
]

MARKETPLACE_AREAS = [
    {'key': 'report.area_advisory', 'icon': 'bi-phone', 'name': 'Digital advisory and farmer services'},
    {'key': 'report.area_inputs', 'icon': 'bi-truck', 'name': 'Inputs and last-mile access'},
    {'key': 'report.area_markets', 'icon': 'bi-shop', 'name': 'Markets and off-take'},
    {'key': 'report.area_finance', 'icon': 'bi-cash-coin', 'name': 'Value chain financing and embedded services'},
    {'key': 'report.area_extension', 'icon': 'bi-diagram-3', 'name': 'Extension, delivery networks and scaling'},
    {'key': 'report.area_data', 'icon': 'bi-cpu',
     'name': 'Data, technology, AI and monitoring, evaluation, learning and impact assessment'},
    {'key': 'report.area_value', 'icon': 'bi-boxes', 'name': 'Value addition, agribusiness and commercialisation'},
]
