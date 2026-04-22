import logging
import subprocess
import platform
from switch_scraper import SwitchScraper
from openwrt_scraper import OpenWrtScraper
from phpipam_updater import PhpIpamUpdater

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def ping_host(ip):
    """
    Returns True if host responds to a ping request.
    """
    # Windows uses -n, Linux/macOS uses -c for count
    param = '-n' if platform.system().lower() == 'windows' else '-c'
    # Use -w 1000 (ms) on Windows or -W 1 (s) on Linux to set timeout
    timeout_param = '-w' if platform.system().lower() == 'windows' else '-W'
    timeout_val = '1000' if platform.system().lower() == 'windows' else '1'
    
    command = ['ping', param, '1', timeout_param, timeout_val, ip]
    
    try:
        return subprocess.call(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
    except Exception:
        return False

try:
    from config import KEEPLINK_SWITCHES, OPENWRT_APS, PHPIPAM_CONFIG
except ImportError:
    logging.error("Failed to import configuration from config.py. Please ensure the file exists and is mounted correctly.")
    exit(1)

# ==========================================
# MAIN EXECUTION
# ==========================================

def main():
    all_switches_data = []
    all_ap_data = []
    
    # 1. Scrape Phase
    logging.info("--- Starting Scraping Phase (Switches) ---")
    for sw_conf in KEEPLINK_SWITCHES:
        break
        ip = sw_conf['ip']
        name = sw_conf.get('name', ip)
        
        logging.info(f"Checking if switch {name} ({ip}) is reachable...")
        if not ping_host(ip):
            logging.warning(f"Switch {name} ({ip}) is unreachable. Skipping.")
            continue
            
        logging.info(f"Connecting to switch {name} ({ip})...")
        scraper = SwitchScraper(ip, sw_conf['username'], sw_conf['password'], name, sw_conf.get('uplink_ports'))
        data = scraper.scrape_all()
        
        if data:
            all_switches_data.append(data)

    logging.info("--- Starting Scraping Phase (APs) ---")
    for ap_conf in OPENWRT_APS:
        ip = ap_conf['ip']
        name = ap_conf.get('name', ip)
        
        logging.info(f"Checking if AP {name} ({ip}) is reachable...")
        if not ping_host(ip):
            logging.warning(f"AP {name} ({ip}) is unreachable. Skipping.")
            continue
            
        logging.info(f"Connecting to AP {name} ({ip})...")
        scraper = OpenWrtScraper(ip, ap_conf['username'], ap_conf['password'], name)
        data = scraper.scrape_all()
        
        if data:
            all_ap_data.append(data)
            
    # 2. Update Phase
    logging.info("--- Starting IPAM Update Phase ---")
    if all_switches_data or all_ap_data:
        updater = PhpIpamUpdater(**PHPIPAM_CONFIG)
        if all_switches_data:
            updater.update_from_switch_data(all_switches_data)
        if all_ap_data:
            updater.update_from_ap_data(all_ap_data)
        logging.info("Finished updating phpIPAM.")
    else:
        logging.warning("No data was scraped from any device.")

if __name__ == '__main__':
    main()