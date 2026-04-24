def analyze_network(all_device_data):
    mac_sightings = {}
    
    for device in all_device_data:
        dev_name = device.get('device_name', 'Unknown')
        dev_type = device.get('device_type', 'switch')
        
        # Build port to vlan mapping for switches
        port_vlan_access = {}
        if dev_type == 'switch':
            vlan_data = device.get('vlan_data', {})
            for vid, vinfo in vlan_data.items():
                for port in vinfo.get('members', []):
                    # Sometimes port is integer, ensure it's a string
                    port_str = str(port)
                    if port_str not in port_vlan_access:
                        port_vlan_access[port_str] = []
                    
                    is_untagged = port in vinfo.get('untagged', [])
                    is_tagged = port in vinfo.get('tagged', [])
                    is_pvid = port in vinfo.get('pvid', [])
                    
                    access_str = f"{vid}"
                    if is_untagged:
                        access_str += "U"
                    elif is_tagged:
                        access_str += "T"
                    
                    if is_pvid:
                        access_str += "*"
                        
                    port_vlan_access[port_str].append(access_str)
                    
        for mac_entry in device.get('mac_data', []):
            mac = mac_entry.get('mac', '').upper()
            if not mac:
                continue
                
            if mac not in mac_sightings:
                mac_sightings[mac] = []
                
            if dev_type == 'ap':
                ssid = mac_entry.get('ssid', 'Unknown')
                sighting = f"AP: {dev_name} (SSID: {ssid})"
                if sighting not in mac_sightings[mac]:
                    mac_sightings[mac].append(sighting)
            else:
                port = str(mac_entry.get('port', ''))
                vlans = port_vlan_access.get(port, [])
                vlan_str = ", ".join(vlans) if vlans else "Unknown"
                sighting = f"Switch: {dev_name} (Port: {port}) - VLAN Access: [{vlan_str}]"
                if sighting not in mac_sightings[mac]:
                    mac_sightings[mac].append(sighting)
                
    print("=" * 100)
    print(f"{'MAC Address':<20} | {'Connection Details'}")
    print("=" * 100)
    for mac, sightings in sorted(mac_sightings.items()):
        print(f"{mac:<20} | {sightings[0]}")
        for s in sightings[1:]:
            print(f"{'':<20} | {s}")
        print("-" * 100)
