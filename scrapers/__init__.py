import importlib
import pkgutil
import inspect
from pathlib import Path
from .base import BaseScraper

def get_scraper_registry():
    registry = {}
    package_dir = Path(__file__).resolve().parent
    for _, module_name, _ in pkgutil.iter_modules([str(package_dir)]):
        if module_name.startswith("scraper_"):
            module = importlib.import_module(f".{module_name}", package=__name__)
            for name, obj in inspect.getmembers(module, inspect.isclass):
                if issubclass(obj, BaseScraper) and obj is not BaseScraper:
                    if hasattr(obj, 'typename'):
                        registry[obj.typename] = obj
    return registry

SCRAPERS = get_scraper_registry()