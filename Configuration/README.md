# Configuration

Version 0.1.0, Phase 1. settings.json is the implemented, strictly validated runtime configuration; it uses the Python standard library and requires MOCK mode. The port is null, baud is 115200, target PDR is 0.9, nominal historical interval is 2 seconds, maximum anchor age is 10 seconds and maximum inferred gap is 4096. Data/Sessions is the only runtime storage location. See Application/Utilities/settings.py for all bounds.

All 72 tuples are available through Application/Configuration_Control/catalog.py and the unchanged Data/Derived/configuration_catalog.csv. The 18-core plus six-contrast labels are provisional design annotations, not a finalized or authorized RL mask. No learning settings or autonomous-control mode is implemented. Installed-library LDRO issues remain unresolved and are flagged without patching Arduino files.
