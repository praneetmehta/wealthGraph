import importlib
import inspect
import logging
import os
from typing import Dict

from app.modules.base import BaseAssetModule

logger = logging.getLogger(__name__)


class ModuleRegistry:
    """
    Registry service that scans the `/app/modules` directory and
    automatically registers all available `BaseAssetModule` implementations.
    """

    def __init__(self, modules_dir: str = "app/modules"):
        self.modules_dir = modules_dir
        self._modules: Dict[str, BaseAssetModule] = {}
        self._discovered = False

    def discover_modules(self, *, force: bool = False) -> None:
        """
        Scan the modules directory once and register asset module plugins.
        Safe to call multiple times; rediscovery is skipped unless force=True.
        """
        if self._discovered and not force:
            return

        abs_modules_path = os.path.abspath(self.modules_dir)
        discovered: list[str] = []

        for filename in os.listdir(abs_modules_path):
            if filename.endswith(".py") and not filename.startswith("__"):
                module_name = filename[:-3]
                full_module_path = f"app.modules.{module_name}"

                try:
                    module = importlib.import_module(full_module_path)

                    for name, obj in inspect.getmembers(module):
                        if (
                            inspect.isclass(obj)
                            and issubclass(obj, BaseAssetModule)
                            and obj is not BaseAssetModule
                            and not inspect.isabstract(obj)
                            and obj.__module__ == full_module_path
                        ):
                            instance = obj()
                            self._modules[instance.asset_type] = instance
                            discovered.append(instance.asset_type)

                except Exception:
                    logger.exception("Error loading module %s", full_module_path)

        self._discovered = True
        if discovered:
            logger.info("Registered asset modules: %s", ", ".join(sorted(discovered)))

    def get_all_modules(self) -> Dict[str, BaseAssetModule]:
        """Returns all registered modules, keyed by their asset_type."""
        self.discover_modules()
        return self._modules

    def get_module(self, asset_type: str) -> BaseAssetModule:
        """Returns a specific module by its asset_type."""
        self.discover_modules()
        module = self._modules.get(asset_type)
        if not module:
            raise ValueError(f"No module registered for asset type: {asset_type}")
        return module

    @property
    def registered_types(self) -> list[str]:
        """Returns a list of all registered asset type strings."""
        self.discover_modules()
        return list(self._modules.keys())


# Singleton instance for global access
registry = ModuleRegistry()
