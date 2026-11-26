\# Adaptive LoRa using Reinforcement Learning



An intelligent LoRa communication system that uses reinforcement learning to adapt wireless transmission parameters according to changing link conditions. The project combines embedded systems, wireless communication, machine learning and real-time monitoring.



\## Features



\- Adaptive LoRa transmission parameter selection

\- Q-learning-based decision-making

\- Contextual bandit implementation

\- RSSI, SNR and packet delivery monitoring

\- Dynamic transmission power and configuration control

\- Real-time receiver dashboard

\- Persistent learning architecture

\- Automatic recovery and safety supervision

\- Baseline comparison and simulation framework

\- Indoor and outdoor experimentation framework



\## Hardware Requirements



\- 2 × ESP32 development boards

\- 2 × SX1278 LoRa modules

\- Compatible 433 MHz antennas

\- Jumper wires

\- USB data cables



\## Technology Stack



\- Python 3.13+

\- C/C++ and Arduino

\- ESP32

\- LoRa (SX1278)

\- Reinforcement Learning

\- Q-learning

\- Contextual Bandits

\- SQLite

\- PySerial



\## System Architecture



Transmitter → LoRa Wireless Link → Receiver → Python Controller → RL Decision Engine → Safety Supervisor → Adaptive Configuration



The reinforcement learning controller evaluates communication conditions and selects suitable transmission configurations subject to the available firmware profiles and safety constraints.



\## Project Structure



```text

Application/       Core application and learning algorithms

Configuration/     System configuration and schemas

Data/              Data processing artifacts

Documentation/     Architecture and operational guides

Firmware/          ESP32 transmitter and receiver source

Learned\_Models/    Trained Q-learning and bandit models

Tools/             Hardware and diagnostic utilities

Tests/             Software validation framework

FinalTests/        Final implementation tests

```



\## Installation



Install Python 3.13 and run the following commands from the project directory using PowerShell:



```powershell

$python = py -3.13 -c "import sys; print(sys.executable)"

powershell -NoProfile -ExecutionPolicy Bypass -File .\\Setup\_Environment.ps1 -Python "$python"

```



\## Running the Application



Launch the disconnected dashboard:



```powershell

.\\Start\_Final\_Project.bat

```



Dashboard URL: http://127.0.0.1:8770/



Launch DEMO8 in read-only monitoring mode:



```powershell

.\\Start\_Adaptive\_LoRa\_DEMO8.bat --read-only

```



Configure the appropriate receiver COM port before connecting hardware.



Hardware transmission and adaptive control require compatible firmware, appropriate commissioning, locally generated credentials and operator approval. Follow applicable radio-frequency regulations.



\## Documentation



\- \[Project Manual](PROJECT\_MANUAL.md)

\- \[Hardware Setup](Documentation/Hardware\_Setup.md)

\- \[System Architecture](Documentation/System\_Architecture.md)

\- \[Learning Algorithm](Documentation/Learning\_Algorithm.md)

\- \[Reward Design](Documentation/Reward\_Design.md)

\- \[DEMO8 Operation](Documentation/DEMO8\_OPERATION.md)

\- \[Hardware Recovery Guide](HARDWARE\_RECOVERY\_GUIDE.md)



\## Release Notes



This repository is a source-code distribution of an academic research and development project. Private pairing keys, historical runtime databases, compiled firmware builds and extensive experimental archives are excluded.



Some historical demonstrations, flashing utilities and reproduction workflows require additional research artifacts that are not included in this distribution.



The cleaned distribution has not been independently runtime-tested.

