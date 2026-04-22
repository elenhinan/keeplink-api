import requests
from bs4 import BeautifulSoup
import urllib3
import logging
import hashlib

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class SwitchScraper:
    def __init__(self, ip, username, password, name=None, uplink_ports=None):
        self.ip = ip
        self.name = name or ip
        self.base_url = f'http://{self.ip}'
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.uplink_ports = uplink_ports or []

    def login(self):
        """
        Configures the session with the required authentication cookie and headers.
        """
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
            'Referer': f'{self.base_url}/menu.cgi'
        })

        login_str = self.username + self.password
        md5_hash = hashlib.md5(login_str.encode('utf-8')).hexdigest()
        self.session.cookies.set('admin', md5_hash)
        
        logging.debug(f"Session configured with authentication cookie for {self.ip}")
        return True

    def scrape_port_status(self):
        """Scrapes the port status table from /port.cgi."""
        port_url = f'{self.base_url}/port.cgi'
        port_data = {}
        try:
            response = self.session.get(port_url, verify=False, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            
            tables = soup.find_all('table', border="1")
            if len(tables) >= 3:
                table = tables[2]
                rows = table.find_all('tr')
                for row in rows[2:]:
                    cols = row.find_all('td')
                    if len(cols) >= 6:
                        port_str = cols[0].text.strip()
                        port_num = port_str.replace('Port ', '')
                        state = cols[1].text.strip()
                        config_speed = cols[2].text.strip()
                        actual_speed = cols[3].text.strip()
                        
                        port_data[port_num] = {
                            'state': state,
                            'config_speed': config_speed,
                            'actual_speed': actual_speed
                        }
                logging.info(f"[{self.ip}] Scraped status for {len(port_data)} ports.")
            else:
                logging.warning(f"[{self.ip}] Port status table not found.")
        except Exception as e:
            logging.error(f"[{self.ip}] Error scraping port status: {e}")
        return port_data

    def scrape_vlan_table(self):
        """Scrapes the VLAN configuration from /vlan.cgi?page=static."""
        vlan_url = f'{self.base_url}/vlan.cgi?page=static'
        vlan_data = {}
        try:
            response = self.session.get(vlan_url, verify=False, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            
            target_table = None
            for table in soup.find_all('table'):
                headers = [th.text.strip() for th in table.find_all('th')]
                if 'Member Ports' in headers:
                    target_table = table
                    break
                    
            if target_table:
                rows = target_table.find_all('tr')
                for row in rows[1:]:
                    cols = row.find_all('td')
                    if len(cols) >= 5:
                        vlan_link = cols[0].find('a')
                        if vlan_link:
                            vlan_id = vlan_link.text.strip()
                            vlan_name = cols[1].text.strip()
                            vlan_data[vlan_id] = {'name': vlan_name}
                logging.info(f"[{self.ip}] Scraped {len(vlan_data)} VLAN configurations.")
            else:
                logging.warning(f"[{self.ip}] VLAN static table not found.")
        except Exception as e:
            logging.error(f"[{self.ip}] Error scraping VLAN table: {e}")
        return vlan_data

    def scrape_mac_table(self):
        """Scrapes the MAC address table. Handles multiple pages if available."""
        mac_table_url = f'{self.base_url}/mac.cgi?page=fwd_tbl'
        mac_data = []
        try:
            response = self.session.get(mac_table_url, verify=False, timeout=10)
            response.raise_for_status()
            
            while True:
                soup = BeautifulSoup(response.text, 'html.parser')
                table = soup.find('table')
                if not table:
                    logging.warning(f"[{self.ip}] MAC table not found on the page.")
                    break

                rows = table.find_all('tr')
                for row in rows[1:]:
                    cols = row.find_all('td')
                    if len(cols) >= 5:
                        mac = cols[1].text.strip()
                        vlan = cols[2].text.strip()
                        port = cols[4].text.strip()
                        
                        if port in self.uplink_ports:
                            continue
                            
                        mac_data.append({
                            'port': port,
                            'mac': mac,
                            'vlan': vlan
                        })
                
                next_button = soup.find('input', id='next')
                if next_button and not next_button.has_attr('disabled'):
                    payload = {'cmd': 'nextpage'}
                    response = self.session.post(mac_table_url, data=payload, verify=False, timeout=10)
                    response.raise_for_status()
                else:
                    break
            logging.info(f"[{self.ip}] Scraped a total of {len(mac_data)} MAC addresses.")
        except Exception as e:
            logging.error(f"[{self.ip}] Error scraping MAC table: {e}")
        return mac_data

    def scrape_all(self):
        """Runs all scraping tasks and returns a combined dictionary."""
        if not self.login():
            return None
            
        return {
            'switch_name': self.name,
            'switch_ip': self.ip,
            'port_data': self.scrape_port_status(),
            'vlan_data': self.scrape_vlan_table(),
            'mac_data': self.scrape_mac_table()
        }
