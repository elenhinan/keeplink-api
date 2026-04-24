import requests
import urllib3
import logging
from openwrt.ubus import Ubus
from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class OpenWrtScraper(BaseScraper):
    typename = "openwrt"

    def __init__(self, ip, username, password, name=None, uplink_ports=None):
        super().__init__(ip, username, password, name, uplink_ports)
        
        # Initialize the openwrt-ubus-rpc library
        self.ubus = Ubus(
            host=f"{self.base_url}/ubus",
            username=self.username,
            password=self.password,
            session=self.session,
            verify=False,
            timeout=10
        )

    def login(self):
        try:
            # Try modern UBUS login via openwrt-ubus-rpc
            session_id = self.ubus.connect()
            if session_id:
                # Test if this token actually has permission to read wireless status
                try:
                    self.ubus.api_call("call", "network.wireless", "status")
                    logging.debug(f"[{self.ip}] Successfully logged into OpenWrt UBUS with full permissions.")
                    return True
                except Exception:
                    logging.error(f"[{self.ip}] UBUS login succeeded but access is restricted.")
                    return False
                    
            logging.error(f"[{self.ip}] Failed to authenticate with OpenWrt.")
            return False
        except TypeError as e:
            if "NoneType" in str(e):
                logging.error(f"[{self.ip}] Connection to OpenWrt UBUS failed (router unreachable or ubus not available).")
            else:
                logging.error(f"[{self.ip}] TypeError during OpenWrt login: {e}")
            return False
        except Exception as e:
            logging.error(f"[{self.ip}] Error during OpenWrt login: {e}")
            return False

    def scrape_clients(self):
        mac_data = []
        try:
            # Get wireless status to map hostapd to SSID
            status = self.ubus.api_call("call", "network.wireless", "status")
            
            # UBUS network.wireless status returns a dict of radios
            ifaces = {}
            if status:
                for radio, r_info in status.items():
                    for iface in r_info.get('interfaces', []):
                        ifname = iface.get('ifname')
                        ssid = iface.get('config', {}).get('ssid')
                        if ifname and ssid:
                            ifaces[ifname] = ssid
                            
            # Get clients from hostapd
            hostapd_objs = self.ubus.api_call("list", "hostapd.*")
            
            if isinstance(hostapd_objs, list):
                # sometimes result is a list of strings, sometimes list of [string, dict]
                for obj in hostapd_objs:
                    obj_name = obj if isinstance(obj, str) else obj[0]
                    if obj_name.startswith("hostapd."):
                        ifname = obj_name.split(".")[1]
                        ssid = ifaces.get(ifname, 'Unknown')
                        
                        clients = self.ubus.api_call("call", obj_name, "get_clients")
                        if clients and 'clients' in clients:
                            for mac, stats in clients['clients'].items():
                                mac_data.append({
                                    'mac': mac.upper(),
                                    'ssid': ssid
                                })
            elif isinstance(hostapd_objs, dict):
                # when returning a dict mapping path to methods
                for obj_name in hostapd_objs.keys():
                    if obj_name.startswith("hostapd."):
                        ifname = obj_name.split(".")[1]
                        ssid = ifaces.get(ifname, 'Unknown')
                        
                        clients = self.ubus.api_call("call", obj_name, "get_clients")
                        if clients and 'clients' in clients:
                            for mac, stats in clients['clients'].items():
                                mac_data.append({
                                    'mac': mac.upper(),
                                    'ssid': ssid
                                })
        except Exception as e:
            logging.error(f"[{self.ip}] Error scraping via UBUS: {e}")
            
        logging.info(f"[{self.ip}] Scraped {len(mac_data)} wireless clients.")
        return mac_data

    def scrape_all(self):
        """Runs all scraping tasks and returns a combined dictionary."""
        if not self.login():
            return None
            
        return {
            'device_name': self.name,
            'device_ip': self.ip,
            'device_type': 'ap',
            'port_data': {},
            'vlan_data': {},
            'mac_data': self.scrape_clients()
        }