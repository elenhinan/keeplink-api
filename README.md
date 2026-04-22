# Keeplink API / IPAM Updater

This project provides an automated solution for tracking connected devices across a network composed of Keeplink switches and OpenWrt Access Points. It periodically scrapes the MAC addresses of connected clients and updates a central phpIPAM instance, keeping your IP Address Management (IPAM) database up-to-date with live devices.

## How It Works

The system operates by polling network infrastructure to discover active clients:

1. **Keeplink Switches**: Logs into the web management interface of Keeplink switches and scrapes the MAC address tables, ignoring predefined uplink ports to prevent duplicate or upstream MACs from being tracked locally. *(Note: These switches are frequently sold on AliExpress under brands such as **Keeplink, Horaco, and Sodola**. Common hardware configurations feature 2.5Gb/s RJ45 ports and 10Gb/s SFP+ ports, such as: 8x RJ45 + 1x SFP+, 4x RJ45 + 2x SFP+, or 5x RJ45 + 1x SFP+).*
2. **OpenWrt APs**: Authenticates against OpenWrt access points using the native UBUS RPC API to fetch a list of connected wireless clients directly from the `hostapd` service.
3. **phpIPAM Integration**: Gathers all discovered MAC addresses, correlates them with your IP subnets, and updates the corresponding device entries in a phpIPAM database via its REST API.

## Installation

### Option 1: Native Python
1. Clone or download the repository to your local machine or server.
2. Install the required Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### Option 2: Docker & Docker Compose
This project includes a `Dockerfile` and a `docker-compose.yml` for easy containerized deployment. This is especially useful if you want to run the scraper alongside your existing phpIPAM container stack. 
```bash
docker-compose up -d
```
The included Compose file will build the image and run the scraper based on your local `config.py` settings.

## Configuration

All configuration is managed in the `config.py` file. Open it and update the following sections:

- `KEEPLINK_SWITCHES`: List your switches, including their IPs, login credentials, and the uplink ports (e.g., ports connected to other switches/routers) that should be ignored during scraping.
- `OPENWRT_APS`: List your OpenWrt access points and their UBUS login credentials.
- `PHPIPAM_CONFIG`: Set the URL, App ID, and API credentials for your phpIPAM instance.

## OpenWrt Access Point Setup

To securely gather wireless clients from OpenWrt, the script uses the UBUS JSON-RPC API. It is highly recommended to use a dedicated, least-privilege user (`ipam_scraper`) rather than the `root` account.

### Required OpenWrt Packages

Ensure your OpenWrt access points have the necessary RPC packages installed. You can install them by logging into the router via SSH and running:
```bash
opkg update
opkg install rpcd uhttpd-mod-ubus
```

### Configuring the Scraper User

A utility script is included to automatically create the `ipam_scraper` user and assign the precise read-only permissions required to view wireless clients, without granting full system access.

Run the following command from your machine for each OpenWrt AP:
```bash
python install_openwrt_acl.py <ROUTER_IP>
```

The script will prompt you for:
1. The router's SSH password (to connect and apply the configuration).
2. A new password to assign to the `ipam_scraper` UBUS user.

Once completed, make sure you update your `config.py` with this new password for your OpenWrt AP entries.

## Usage

Once configured, you can execute the main script to perform a full scraping and updating cycle:

```bash
python main.py
```

*Note: For continuous tracking, it is recommended to run this script periodically via a cron job (Linux) or Scheduled Task (Windows).*