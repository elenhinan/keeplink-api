from abc import ABC, abstractmethod
import requests

class BaseScraper(ABC):
    typename = "base"

    def __init__(self, ip, username, password, name=None, uplink_ports=None):
        self.ip = ip
        self.name = name or ip
        self.base_url = f'http://{self.ip}'
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.uplink_ports = uplink_ports or []

    @abstractmethod
    def login(self):
        """Authenticates with the device."""
        pass

    @abstractmethod
    def scrape_all(self):
        """Runs all scraping tasks and returns a combined dictionary."""
        pass
