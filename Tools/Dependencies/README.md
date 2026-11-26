# Offline dependency wheel

pySerial 3.5 is the sole third-party runtime dependency. The wheel was downloaded from the URL in pyserial_source.json and verified against its PyPI SHA-256 and size. requirements.txt pins that exact hash. Setup_Environment.ps1 installs it only into the project .venv using --no-index and --require-hashes. The wheel contains its upstream BSD license. It is not firmware and does not modify Arduino libraries.

Sources: [PyPI release](https://pypi.org/project/pyserial/3.5/) and [release metadata](https://pypi.org/pypi/pyserial/3.5/json). Python 3.13.5 and pip 25.1.1 are recorded environment/tooling versions, not wheel dependencies.
