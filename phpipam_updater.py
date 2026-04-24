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

    def update_from_device_data(self, device_data_list):
        """
        Takes a list of device data dictionaries (from Scrapers) and updates phpIPAM.
        """
        if not self.ipam:
            if not self.connect():
                return

        for device_data in device_data_list:
            device_name = device_data.get('device_name')
            device_ip = device_data.get('device_ip')
            device_type = device_data.get('device_type', 'switch')
            
            port_data = device_data.get('port_data', {})
            vlan_data = device_data.get('vlan_data', {})
            mac_data = device_data.get('mac_data', [])

            logging.info(f"Processing {len(mac_data)} MACs from {device_type} {device_name}...")

            for entry in mac_data:
                mac = entry['mac']
                
                try:
                    # 1. Search for the MAC in phpIPAM
                    search_result = self.ipam.get_entity('addresses', f'search_mac/{mac}')
                    
                    if search_result:
                        ip_id = search_result[0]['id']
                        
                        if device_type == 'switch':
                            # Fetch enriched data for this specific MAC's Port and VLAN
                            p_info = port_data.get(entry.get('port'), {})
                            v_info = vlan_data.get(entry.get('vlan'), {})
                            
                            # 2. Update the found IP address entry with switch port/VLAN/State info
                            update_payload = {
                                'custom_SwitchName': device_name, # Separated Switch Name field
                                'custom_SwitchPort': entry.get('port'),
                                'custom_ConnectedTo': f"{device_name} (Port {entry.get('port')})", # Unified Display
                                'custom_VLAN': entry.get('vlan'),
                            }
                            
                            if p_info:
                                update_payload['custom_PortState'] = p_info.get('state', '')
                                update_payload['custom_PortSpeed'] = p_info.get('actual_speed', '')
                            if v_info:
                                update_payload['custom_VLANName'] = v_info.get('name', '')
                        else: # ap
                            ssid = entry.get('ssid', 'Unknown')
                            update_payload = {
                                'custom_ConnectedTo': f"{device_name} ({ssid})"
                            }
                        
                        self.ipam.update_entity('addresses', controller_path=str(ip_id), data=update_payload)
                        logging.debug(f"Successfully updated phpIPAM for MAC {mac} ({device_type})")
                    else:
                        logging.debug(f"MAC {mac} from {device_type} {device_name} not found in phpIPAM.")

                except Exception as e:
                    logging.info(f"MAC not found in phpIPAM: {mac}: {e}")