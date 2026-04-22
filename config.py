# ==========================================
# CONFIGURATION
# ==========================================

# List of Keeplink switches to scrape
KEEPLINK_SWITCHES = [
    {
        'name': 'sw-cellar',
        'ip': '10.0.1.10',
        'username': 'admin',
        'password': 'admin',
        'uplink_ports': ['9'] # Ignore MAC addresses seen on these ports
    },
    {
        'name': 'sw-office',
        'ip': '10.0.1.11',
        'username': 'admin',
        'password': 'admin',
        'uplink_ports': ['9'] # Ignore MAC addresses seen on these ports
    }
]

# List of OpenWrt Access Points to scrape
OPENWRT_APS = [
    {
        'name': 'ap-groundfloor',
        'ip': '10.0.1.30',
        'username': 'ipam_scraper',
        'password': 'scraper123'
    },
    {
        'name': 'ap-firstfloor',
        'ip': '10.0.1.30',
        'username': 'ipam_scraper',
        'password': 'scraper123'
    }
]

# phpIPAM API configuration
PHPIPAM_CONFIG = {
    'url': 'http://10.0.0.10:8000',
    'app_id': 'keeplink',
    'username': 'apiuser',
    'password': 'apipassword'
}
