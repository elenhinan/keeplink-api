def filter_and_analyze_network(all_device_data):
    import copy
    
    mac_sightings = {}
    port_mac_counts = {}
    
    for device_idx, device in enumerate(all_device_data):
        dev_name = device.get('device_name', 'Unknown')
        dev_type = device.get('device_type', 'switch')
        
        # Build port to vlan mapping for switches
        port_vlan_access = {}
        if dev_type == 'switch':
            vlan_data = device.get('vlan_data', {})
            for vid, vinfo in vlan_data.items():
                for port in vinfo.get('members', []):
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
                
            port_val = str(mac_entry.get('port', '')) if dev_type == 'switch' else str(mac_entry.get('ssid', 'Unknown'))
            key = (dev_name, port_val)
            port_mac_counts[key] = port_mac_counts.get(key, 0) + 1
            
            if mac not in mac_sightings:
                mac_sightings[mac] = []
                
            if dev_type == 'ap':
                sighting_str = f"AP: {dev_name} (SSID: {port_val})"
            else:
                vlans = port_vlan_access.get(port_val, [])
                vlan_str = ", ".join(vlans) if vlans else "Unknown"
                sighting_str = f"Switch: {dev_name} (Port: {port_val}) - VLAN Access: [{vlan_str}]"
                
            mac_sightings[mac].append({
                'device_name': dev_name,
                'port': port_val,
                'sighting_str': sighting_str,
                'device_idx': device_idx,
                'mac_entry': mac_entry
            })
                
    # Determine edge sighting for each MAC (the one with minimum MACs on its port)
    edge_sightings = set()
    for mac, sightings in mac_sightings.items():
        if not sightings:
            continue
        best_sighting = min(sightings, key=lambda s: port_mac_counts[(s['device_name'], s['port'])])
        edge_sightings.add((best_sighting['device_idx'], mac))
        # Mark it in the sightings array for printing
        best_sighting['is_edge'] = True

    # Print the analysis
    print("=" * 120)
    print(f"{'MAC Address':<20} | {'Connection Details'}")
    print("=" * 120)
    for mac, sightings in sorted(mac_sightings.items()):
        # Print the edge connection first, with a bold indicator
        edge_s = next(s for s in sightings if s.get('is_edge', False))
        print(f"{mac:<20} | [EDGE] {edge_s['sighting_str']}")
        
        # Print the uplinks
        for s in sightings:
            if not s.get('is_edge', False):
                print(f"{'':<20} | [Uplink] {s['sighting_str']}")
        print("-" * 120)
        
    # Rebuild all_device_data with only edge MACs
    new_device_data = copy.deepcopy(all_device_data)
    for i, device in enumerate(new_device_data):
        filtered_macs = []
        for entry in device.get('mac_data', []):
            mac = entry.get('mac', '').upper()
            if (i, mac) in edge_sightings:
                filtered_macs.append(entry)
        device['mac_data'] = filtered_macs
        
    return new_device_data
