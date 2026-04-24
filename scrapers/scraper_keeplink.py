import requests
from bs4 import BeautifulSoup
import urllib3
import logging
import hashlib
from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class KeeplinkScraper(BaseScraper):
    typename = "keeplink"

    def __init__(self, ip, username, password, name=None, uplink_ports=None):
        super().__init__(ip, username, password, name, uplink_ports)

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
        """Scrapes the VLAN configuration from /vlan.cgi?page=static and PVIDs from /vlan.cgi?page=port_based."""
        vlan_url = f'{self.base_url}/vlan.cgi?page=static'
        pvid_url = f'{self.base_url}/vlan.cgi?page=port_based'
        vlan_data = {}
        
        def parse_ports(port_str):
            if port_str == '-' or not port_str: return []
            ports = []
            for part in port_str.split(','):
                part = part.strip()
                if not part: continue
                if '-' in part:
                    start, end = map(int, part.split('-'))
                    ports.extend([str(p) for p in range(start, end + 1)])
                else:
                    ports.append(part)
            return ports

        try:
            # 1. Fetch static VLAN definitions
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
                            members_str = cols[2].text.strip()
                            tagged_str = cols[3].text.strip()
                            untagged_str = cols[4].text.strip()
                            
                            vlan_data[vlan_id] = {
                                'name': vlan_name,
                                'members': parse_ports(members_str),
                                'tagged': parse_ports(tagged_str),
                                'untagged': parse_ports(untagged_str),
                                'pvid': []
                            }
            else:
                logging.warning(f"[{self.ip}] VLAN static table not found.")

            # 2. Fetch PVIDs for each port
            response_pvid = self.session.get(pvid_url, verify=False, timeout=10)
            response_pvid.raise_for_status()
            soup_pvid = BeautifulSoup(response_pvid.text, 'html.parser')
            
            pvid_table = None
            for table in soup_pvid.find_all('table'):
                headers = [th.text.strip() for th in table.find_all('th')]
                if 'PVID' in headers:
                    # Find the table that actually lists Port 1, Port 2... (skipping the edit form)
                    for row in table.find_all('tr')[1:]:
                        cols = row.find_all('td')
                        if len(cols) >= 2 and cols[0].text.strip() == 'Port 1':
                            pvid_table = table
                            break
                if pvid_table:
                    break

            if pvid_table:
                for row in pvid_table.find_all('tr')[1:]:
                    cols = row.find_all('td')
                    if len(cols) >= 2:
                        port_str = cols[0].text.strip().replace('Port ', '')
                        pvid = cols[1].text.strip()
                        
                        if port_str.isdigit() and pvid.isdigit():
                            if pvid in vlan_data:
                                vlan_data[pvid]['pvid'].append(port_str)
                            else:
                                # Create a placeholder if a PVID points to an undefined VLAN
                                vlan_data[pvid] = {
                                    'name': f'VLAN {pvid}',
                                    'members': [],
                                    'tagged': [],
                                    'untagged': [],
                                    'pvid': [port_str]
                                }

            logging.info(f"[{self.ip}] Scraped {len(vlan_data)} VLAN configurations with PVIDs.")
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
            'device_name': self.name,
            'device_ip': self.ip,
            'device_type': 'switch',
            'port_data': self.scrape_port_status(),
            'vlan_data': self.scrape_vlan_table(),
            'mac_data': self.scrape_mac_table()
        }