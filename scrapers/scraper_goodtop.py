import requests
import logging
import base64
from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_v1_5
from .base import BaseScraper

class GoodtopScraper(BaseScraper):
    typename = "goodtop"

    def __init__(self, ip, username, password, name=None, uplink_ports=None):
        super().__init__(ip, username, password, name, uplink_ports)

    def login(self):
        try:
            import time
            timestamp = int(time.time() * 1000)
            
            # 0. Set required headers and cookies exactly as captured
            self.session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
                'Accept': 'application/json, text/javascript, */*; q=0.01',
                'X-Requested-With': 'XMLHttpRequest',
                'Referer': f"{self.base_url}/login.html?reason=logout"
            })
            self.session.cookies.set('cookie_language', 'defLang_en')

            # 1. Fetch the RSA modulus needed for encryption
            info_url = f"{self.base_url}/cgi/get.cgi?cmd=home_login&dummy={timestamp}"
            resp_raw = self.session.get(info_url, timeout=10)
            try:
                resp = resp_raw.json()
            except Exception as e:
                logging.error(f"[{self.ip}] Failed to parse JSON from home_login. Status Code: {resp_raw.status_code}, Response text: {resp_raw.text}")
                return False
            
            modulus_hex = resp.get('data', {}).get('modulus')
            if not modulus_hex:
                logging.error(f"[{self.ip}] Failed to get RSA modulus. Status Code: {resp_raw.status_code}, Response: {resp}")
                return False
                
            # 2. Encrypt the password using the public key and encode it in Base64
            n = int(modulus_hex, 16)
            e = int('10001', 16) # Standard RSA exponent (65537)
            pub_key = RSA.construct((n, e))
            cipher = PKCS1_v1_5.new(pub_key)
            
            encrypted_pwd = cipher.encrypt(self.password.encode('utf-8'))
            b64_pwd = base64.b64encode(encrypted_pwd).decode('utf-8')
            
            # 3. Perform login with the weird encrypted payload format
            import urllib.parse
            login_url = f"{self.base_url}/cgi/set.cgi?cmd=home_loginAuth&dummy={timestamp}"
            
            encoded_username = urllib.parse.quote(self.username)
            encoded_password = urllib.parse.quote(b64_pwd)
            weird_key = f"_ds=1&username={encoded_username}&password={encoded_password}&_de=1"
            
            payload = {
                weird_key: {}
            }
            
            resp_login = self.session.post(login_url, json=payload, timeout=10)
            
            # 4. Confirm login status from the POST response
            try:
                status_resp = resp_login.json()
            except Exception as e:
                logging.error(f"[{self.ip}] Failed to parse JSON from loginAuth POST. Status Code: {resp_login.status_code}, Response text: {resp_login.text}")
                return False

            if status_resp.get('status') == 'ok':
                logging.debug(f"[{self.ip}] Successfully logged in.")
                return True
            else:
                logging.error(f"[{self.ip}] Login failed: {status_resp}")
                return False
                
        except Exception as e:
            logging.error(f"[{self.ip}] Error during login: {e}")
            return False

    def scrape_port_status(self):
        port_data = {}
        try:
            import time
            timestamp = int(time.time() * 1000)
            port_url = f"{self.base_url}/cgi/get.cgi?cmd=panel_info&dummy={timestamp}"
            resp = self.session.get(port_url, timeout=10).json()
            
            ports = resp.get('data', {}).get('ports', [])
            for i, port in enumerate(ports):
                port_num = f"TE{i+1}"
                linkup = port.get('linkup', False)
                state = "Up" if linkup else "Down"
                
                actual_speed = ""
                if linkup:
                    speed = port.get('speed', '')
                    duplex = "Full" if port.get('dupFull', False) else "Half"
                    actual_speed = f"{speed}M/{duplex}"
                
                port_data[port_num] = {
                    'state': state,
                    'actual_speed': actual_speed
                }
                
            logging.info(f"[{self.ip}] Scraped status for {len(port_data)} ports.")
        except Exception as e:
            logging.error(f"[{self.ip}] Error scraping port status: {e}")
            
        return port_data

    def scrape_vlan_table(self):
        vlan_data = {}
        try:
            import time
            timestamp = int(time.time() * 1000)
            vlan_url = f"{self.base_url}/cgi/get.cgi?cmd=vlan_conf&dummy={timestamp}"
            resp = self.session.get(vlan_url, timeout=10).json()
            
            vlans = resp.get('data', {}).get('vlans', [])
            for vlan in vlans:
                vlan_id = str(vlan.get('val', ''))
                vlan_name = vlan.get('name', '')
                if not vlan_id:
                    continue
                
                vlan_info = {
                    'name': vlan_name,
                    'members': [],
                    'tagged': [],
                    'untagged': [],
                    'pvid': []
                }
                
                # Fetch port details for this specific VLAN
                timestamp = int(time.time() * 1000)
                detail_url = f"{self.base_url}/cgi/get.cgi?cmd=vlan_conf&vlan={vlan_id}&dummy={timestamp}"
                detail_resp = self.session.get(detail_url, timeout=10).json()
                ports = detail_resp.get('data', {}).get('ports', [])
                
                for i, port in enumerate(ports):
                    port_num = f"TE{i+1}"
                    membership = port.get('membership', 0)
                    is_pvid = port.get('pvid', False)
                    
                    if membership == 1: # Untagged
                        vlan_info['members'].append(port_num)
                        vlan_info['untagged'].append(port_num)
                    elif membership == 2: # Tagged
                        vlan_info['members'].append(port_num)
                        vlan_info['tagged'].append(port_num)
                    elif membership == 3: # Hybrid or Both (Often seen as default/all member)
                        vlan_info['members'].append(port_num)
                        vlan_info['untagged'].append(port_num) # Assume untagged for membership 3 unless specified
                        
                    if is_pvid:
                        vlan_info['pvid'].append(port_num)
                        
                vlan_data[vlan_id] = vlan_info
                    
            logging.info(f"[{self.ip}] Scraped {len(vlan_data)} VLAN configurations.")
        except Exception as e:
            logging.error(f"[{self.ip}] Error scraping VLAN table: {e}")
            
        return vlan_data

    def scrape_mac_table(self):
        mac_data = []
        try:
            mac_url = f"{self.base_url}/cgi/get.cgi?cmd=mac_miscStatus"
            resp = self.session.get(mac_url, timeout=10).json()
            
            mac_list = resp.get('data', {}).get('entries', [])
            
            for entry in mac_list:
                port = str(entry.get('port', ''))
                if "lblCpuPort" in port:
                    port = "CPU"
                mac = entry.get('macAddr', '')
                vlan = str(entry.get('vlan', ''))
                
                if port in self.uplink_ports:
                    continue
                    
                mac_data.append({
                    'port': port,
                    'mac': mac,
                    'vlan': vlan
                })
                
            logging.info(f"[{self.ip}] Scraped a total of {len(mac_data)} MAC addresses.")
        except Exception as e:
            logging.error(f"[{self.ip}] Error scraping MAC table: {e}")
            
        return mac_data

    def scrape_all(self):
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