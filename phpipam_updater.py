import logging
from phpypam import api

class PhpIpamUpdater:
    def __init__(self, url, app_id, username, password):
        self.url = url
        self.app_id = app_id
        self.username = username
        self.password = password
        self.ipam = None

    def connect(self):
        try:
            self.ipam = api(
                url=self.url,
                app_id=self.app_id,
                username=self.username,
                password=self.password,
                ssl_verify=False
            )
            logging.info("Successfully connected to phpIPAM API.")
            return True
        except Exception as e:
            logging.error(f"Failed to connect to phpIPAM API: {e}")
            return False

    def update_from_switch_data(self, switch_data_list):
        """
        Takes a list of switch data dictionaries (from SwitchScraper) and updates phpIPAM.
        """
        if not self.ipam:
            if not self.connect():
                return

        for switch_data in switch_data_list:
            switch_name = switch_data.get('switch_name')
            switch_ip = switch_data.get('switch_ip')
            port_data = switch_data.get('port_data', {})
            vlan_data = switch_data.get('vlan_data', {})
            mac_data = switch_data.get('mac_data', [])

            logging.info(f"Processing {len(mac_data)} MACs from switch {switch_name}...")

            for entry in mac_data:
                mac = entry['mac']
                
                try:
                    # 1. Search for the MAC in phpIPAM
                    search_result = self.ipam.get_entity('addresses', f'search_mac/{mac}')
                    
                    if search_result:
                        ip_id = search_result[0]['id']
                        
                        # Fetch enriched data for this specific MAC's Port and VLAN
                        p_info = port_data.get(entry['port'], {})
                        v_info = vlan_data.get(entry['vlan'], {})
                        
                        # 2. Update the found IP address entry with switch port/VLAN/State info
                        update_payload = {
                            'custom_SwitchName': switch_name, # Separated Switch Name field
                            'custom_SwitchPort': entry['port'],
                            'custom_ConnectedTo': f"{switch_name} (Port {entry['port']})", # Unified Display
                            'custom_VLAN': entry['vlan'],
                        }
                        
                        if p_info:
                            update_payload['custom_PortState'] = p_info.get('state', '')
                            update_payload['custom_PortSpeed'] = p_info.get('actual_speed', '')
                        if v_info:
                            update_payload['custom_VLANName'] = v_info.get('name', '')
                        
                        self.ipam.update_entity('addresses', controller_path=str(ip_id), data=update_payload)
                        logging.debug(f"Successfully updated phpIPAM for MAC {mac}")
                    else:
                        logging.debug(f"MAC {mac} from switch {switch_ip} not found in phpIPAM.")

                except Exception as e:
                    logging.info(f"MAC not found in phpIPAM: {mac}: {e}")

    def update_from_ap_data(self, ap_data_list):
        """
        Takes a list of AP data dictionaries (from OpenWrtScraper) and updates phpIPAM.
        """
        if not self.ipam:
            if not self.connect():
                return

        for ap_data in ap_data_list:
            ap_name = ap_data.get('ap_name')
            mac_data = ap_data.get('mac_data', [])

            logging.info(f"Processing {len(mac_data)} MACs from AP {ap_name}...")

            for entry in mac_data:
                mac = entry['mac']
                ssid = entry['ssid']
                
                try:
                    # 1. Search for the MAC in phpIPAM
                    search_result = self.ipam.get_entity('addresses', f'search_mac/{mac}')
                    
                    if search_result:
                        ip_id = search_result[0]['id']
                        
                        # 2. Update the found IP address entry with AP connection info
                        update_payload = {
                            'custom_ConnectedTo': f"{ap_name} ({ssid})"
                        }
                        
                        self.ipam.update_entity('addresses', controller_path=str(ip_id), data=update_payload)
                        logging.debug(f"Successfully updated phpIPAM for MAC {mac} (AP {ap_name})")
                    else:
                        logging.debug(f"MAC {mac} from AP {ap_name} not found in phpIPAM.")

                except Exception as e:
                    logging.error(f"Error communicating with phpIPAM for MAC {mac}: {e}")