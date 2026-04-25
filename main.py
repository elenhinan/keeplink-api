import logging
from scrapers import SCRAPERS
from phpipam_updater import PhpIpamUpdater

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

try:
    from config import DEVICES, PHPIPAM_CONFIG
except ImportError:
    logging.error("Failed to import configuration from config.py. Please ensure the file exists and is mounted correctly.")
    exit(1)

# ==========================================
# MAIN EXECUTION
# ==========================================

def main():
    all_device_data = []
    
    # 1. Scrape Phase
    logging.info("--- Starting Scraping Phase ---")
    for dev_conf in DEVICES:
        ip = dev_conf['ip']
        name = dev_conf.get('name', ip)
        dev_type = dev_conf.get('type', 'keeplink')
        
        logging.info(f"Connecting to device {name} ({ip})...")
        
        if dev_type in SCRAPERS:
            scraper_class = SCRAPERS[dev_type]
            scraper = scraper_class(ip, dev_conf['username'], dev_conf['password'], name, dev_conf.get('uplink_ports'))
            data = scraper.scrape_all()
        else:
            logging.error(f"Unknown device type '{dev_type}' for device {name}. Skipping.")
            continue
        
        if data:
            all_device_data.append(data)
            
    from analyzer import filter_and_analyze_network
    edge_device_data = filter_and_analyze_network(all_device_data)
            
    # 2. Update Phase
    exit() # Temporary exit for testing
    logging.info("--- Starting IPAM Update Phase ---")
    if edge_device_data:
        updater = PhpIpamUpdater(**PHPIPAM_CONFIG)
        updater.update_from_device_data(edge_device_data)
        logging.info("Finished updating phpIPAM.")
    else:
        logging.warning("No data was scraped from any device.")

if __name__ == '__main__':
    main()