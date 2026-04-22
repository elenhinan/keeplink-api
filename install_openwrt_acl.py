import argparse
import sys
import getpass
import shlex
import paramiko

def main():
    parser = argparse.ArgumentParser(description="Install OpenWrt UBUS ACL and create 'ipam_scraper' user.")
    parser.add_argument("ip", help="IP address of the OpenWrt router")
    parser.add_argument("-u", "--ssh-user", default="root", help="SSH username (default: root)")
    
    args = parser.parse_args()
    
    ip = args.ip
    ssh_user = args.ssh_user
    scraper_user = "ipam_scraper"
    
    print(f"--- Connecting to {ip} as '{ssh_user}' ---")
    ssh_password = getpass.getpass(f"Enter SSH password for {ssh_user}@{ip}: ")

    print(f"\n--- Setting up new UBUS user '{scraper_user}' ---")
    password = getpass.getpass(f"Enter the new password for the UBUS user '{scraper_user}': ")
    confirm_password = getpass.getpass("Confirm password: ")
    
    if password != confirm_password:
        print("Passwords do not match!")
        sys.exit(1)
        
    remote_path = "/usr/share/rpcd/acl.d/custom_scraper.json"
    
    # Establish SSH connection
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    try:
        ssh.connect(ip, username=ssh_user, password=ssh_password, timeout=10)
    except Exception as e:
        print(f"Failed to connect to {ip} via SSH: {e}")
        sys.exit(1)
        
    # Write the ACL JSON directly over SSH
    print(f"\nWriting ACL file directly to {remote_path}...")
    
    acl_json = """{
  "scraper_role": {
    "read": {
      "ubus": {
        "network.wireless": ["status"],
        "hostapd.*": ["get_clients"]
      }
    }
  }
}"""
    
    write_cmd = f"cat << 'EOF' > {remote_path}\n{acl_json}\nEOF\n"
    stdin, stdout, stderr = ssh.exec_command(write_cmd)
    exit_status = stdout.channel.recv_exit_status()
    
    if exit_status != 0:
        error_msg = stderr.read().decode().strip()
        print(f"Failed to write ACL file. Error:\n{error_msg}")
        ssh.close()
        sys.exit(1)
        
    print(f"Configuring rpcd login for '{scraper_user}' on the router...")
    
    # We generate the hash on the router itself using uhttpd -m
    safe_password = shlex.quote(password)
    
    ssh_commands = f"""
    HASH=$(uhttpd -m {safe_password})
    uci -q delete rpcd.{scraper_user}
    uci set rpcd.{scraper_user}=login
    uci set rpcd.{scraper_user}.username='{scraper_user}'
    uci set rpcd.{scraper_user}.password="$HASH"
    uci add_list rpcd.{scraper_user}.read='scraper_role'
    uci commit rpcd
    /etc/init.d/rpcd restart
    /etc/init.d/uhttpd restart
    """
    
    stdin, stdout, stderr = ssh.exec_command(ssh_commands)
    exit_status = stdout.channel.recv_exit_status()
    
    if exit_status != 0:
        error_msg = stderr.read().decode().strip()
        print(f"Failed to configure the router. Error:\n{error_msg}")
        ssh.close()
        sys.exit(1)
        
    ssh.close()
    print(f"\nSuccessfully created user '{scraper_user}', installed ACL, and restarted services!")

if __name__ == "__main__":
    main()