# CircuitVault Agent — Installation Guide

**Version:** 0.5.0  
**Parent application:** CircuitVault  
**Target platform:** Linux-based computers and single-board computers  
**Communication protocol:** SSH

## 1. Introduction

The CircuitVault Agent is a lightweight Python-based hardware monitoring utility that enables CircuitVault to collect hardware and system information from remote devices.

The agent collects measurements and returns structured JSON data to the CircuitVault desktop application through Secure Shell (SSH).

Supported measurements include:

- CPU utilization and frequency
- Memory and swap utilization
- Disk usage and I/O statistics
- Network traffic statistics
- Hardware temperature
- System uptime
- Operating system information
- NVIDIA GPU statistics, where supported

The availability of individual measurements depends on the hardware, operating system, permissions and installed drivers.

## 2. Supported Platforms

The agent is intended for use with:

- Raspberry Pi devices
- Linux desktop computers
- Linux servers
- Compatible single-board computers
- Linux virtual machines
- Compatible embedded Linux systems

Microcontrollers without a supported Python environment, such as standard Arduino and ESP32 boards, require a separate telemetry implementation.

Not all platforms have been individually verified.

## 3. System Requirements

### 3.1 Host computer

- CircuitVault v0.5.0 or later
- Windows, Linux or macOS with a compatible CircuitVault installation
- OpenSSH Client
- Network connectivity to the remote device
- Authorized SSH access

### 3.2 Remote device

- Compatible Linux operating system
- Python 3
- psutil
- OpenSSH Server
- Network connectivity
- Standard user account

### 3.3 Optional dependencies

- NVIDIA drivers
- nvidia-ml-py
- Supported hardware temperature interfaces

## 4. Installation

### 4.1 Obtain the agent

Obtain the agent directory or archive from the corresponding CircuitVault distribution or development repository.

The archive should contain the agent script and its installation documentation.

### 4.2 Transfer the agent

Open a terminal or PowerShell on the host computer.

Navigate to the directory containing the agent archive.

Transfer the archive using SCP:

```bash
scp agent.zip USERNAME@HOST:~/
```

Replace the following placeholders:

| Placeholder | Description |
|---|---|
| `agent.zip` | Actual agent archive filename |
| `USERNAME` | Authorized remote device username |
| `HOST` | Remote device hostname or IP address |
| `~/` | Remote user's home directory |

Alternatively, transfer the extracted agent directory:

```bash
scp -r agent USERNAME@HOST:~/
```

### 4.3 Connect to the remote device

Establish an SSH connection:

```bash
ssh USERNAME@HOST
```

Verify the remote host fingerprint through a trusted source when connecting for the first time.

### 4.4 Install dependencies

For Debian, Ubuntu and Raspberry Pi OS:

```bash
sudo apt update
sudo apt install python3 python3-psutil unzip
```

For Fedora-based distributions:

```bash
sudo dnf install python3 python3-psutil unzip
```

For Arch Linux:

```bash
sudo pacman -S python python-psutil unzip
```

Administrative permission may be required to install system packages.

Alternatively, users can install Python dependencies inside a virtual environment:

```bash
python3 -m venv ~/.venvs/circuitvault-agent
source ~/.venvs/circuitvault-agent/bin/activate
python -m pip install psutil
```

Some distributions require an additional package to enable Python virtual environments.

### 4.5 Extract the agent

If an archive was transferred, create an installation directory:

```bash
mkdir -p ~/circuitvault-agent
```

Extract the archive:

```bash
unzip ~/agent.zip -d ~/circuitvault-agent
```

Navigate to the installation directory:

```bash
cd ~/circuitvault-agent
```

Verify the extracted files:

```bash
ls -la
```

Locate the agent script:

```bash
find ~/circuitvault-agent -name circuitvault_agent.py
```

If the extracted directory was transferred directly, use its actual location instead.

## 5. Optional NVIDIA GPU Support

NVIDIA GPU monitoring requires compatible hardware and installed NVIDIA drivers.

When using a Python virtual environment, install the optional dependency:

```bash
python -m pip install nvidia-ml-py
```

Verify NVIDIA driver availability:

```bash
nvidia-smi
```

This dependency is not required for CPU, memory, disk or network monitoring.

## 6. Verify the Installation

### 6.1 Verify Python

```bash
python3 --version
```

### 6.2 Verify psutil

```bash
python3 -c "import psutil; print(psutil.__version__)"
```

### 6.3 Execute the agent

Navigate to the directory containing the agent script:

```bash
python3 circuitvault_agent.py
```

The agent should return structured hardware telemetry in JSON format.

If a virtual environment was used, execute the agent using that environment's Python interpreter.

### 6.4 Verify remote execution

From the host computer, execute:

```bash
ssh USERNAME@HOST "python3 /ABSOLUTE/PATH/circuitvault_agent.py"
```

Replace `/ABSOLUTE/PATH/` with the actual installation directory.

Successful execution should return hardware telemetry to the host terminal.

## 7. Configure CircuitVault

1. Launch the CircuitVault desktop application.
2. Navigate to the Hardware Monitoring page.
3. Select remote monitoring.
4. Enter the remote device hostname or IP address.
5. Enter the authorized SSH username.
6. Enter the absolute path to the agent script.
7. Configure the sampling interval.
8. Start the monitoring session.

CircuitVault should retrieve, process and display the remote hardware measurements.

If using a virtual environment, ensure the remote execution configuration uses the corresponding Python interpreter. If the current application does not support interpreter selection, use the documented system Python installation method.

## 8. Agent Operation

The CircuitVault Agent operates on demand.

When a remote monitoring session is active, CircuitVault requests hardware measurements through SSH.

The general communication process is:

```text
CircuitVault Desktop Application
            |
            | SSH Request
            v
Remote Hardware Monitoring Agent
            |
            | Hardware Data Collection
            v
Structured JSON Response
            |
            v
CircuitVault Monitoring Service
            |
            +-- Real-Time Visualization
            +-- Historical Data Storage
            +-- Threshold Evaluation
            +-- CSV Export
```

The agent does not require a continuously running background service or a dedicated web server.

## 9. Security Considerations

Users should follow standard remote administration security practices:

- Monitor only devices they own or are authorized to access.
- Verify SSH host fingerprints.
- Prefer authorized SSH key authentication.
- Protect private SSH keys.
- Never store passwords in source code.
- Keep operating systems and dependencies updated.
- Avoid exposing unnecessary services to the public internet.
- Execute the agent using a standard user account.
- Follow organizational network and security policies.

The agent does not normally require administrative privileges during execution.

## 10. Troubleshooting

| Problem | Possible solution |
|---|---|
| SSH connection refused | Verify that the SSH server is installed and running. |
| Connection timeout | Verify network connectivity and authorized firewall settings. |
| Hostname resolution failure | Use the remote device's current IP address. |
| Permission denied | Verify the username and authorized SSH credentials. |
| Python command not found | Install a compatible Python version. |
| psutil module not found | Install psutil for the interpreter executing the agent. |
| Agent script not found | Verify the absolute installation path. |
| Invalid JSON response | Execute the agent manually and inspect its output. |
| Temperature unavailable | Verify hardware and operating system support. |
| GPU statistics unavailable | Verify NVIDIA hardware, drivers and dependencies. |
| Repeated authentication prompts | Configure authorized SSH key authentication. |

### 10.1 Check network information

```bash
hostname -I
```

### 10.2 Check SSH service status

On Debian-based distributions:

```bash
systemctl status ssh
```

On distributions using the `sshd` service name:

```bash
systemctl status sshd
```

### 10.3 Determine the agent's absolute path

```bash
realpath circuitvault_agent.py
```

## 11. Compatibility with Other Applications

The CircuitVault Agent is designed to operate independently of other software installed on the remote device.

It may operate alongside:

- Robotics applications
- ROS 2 environments
- Embedded Linux applications
- Development environments
- Home automation systems
- Scientific computing applications
- Server applications

ROS 2 and other robotics frameworks are not required for standard hardware monitoring.

## 12. Updating the Agent

Before installing an updated agent:

1. Stop active remote monitoring sessions.
2. Back up the existing agent installation.
3. Obtain the updated agent distribution.
4. Transfer the updated files to the remote device.
5. Replace the existing agent files.
6. Update dependencies if required.
7. Verify local execution.
8. Verify remote execution.
9. Restart monitoring in CircuitVault.

Use an agent version compatible with the installed CircuitVault desktop application.

## 13. Uninstallation

To uninstall the CircuitVault Agent:

1. Stop all associated monitoring sessions.
2. Back up any files that should be retained.
3. Remove the agent installation directory.
4. Remove any dedicated virtual environment, if applicable.
5. Remove the corresponding monitoring configuration from CircuitVault.

Do not remove shared Python packages or SSH services if other applications depend on them.

## 14. Known Limitations

- Hardware measurements vary between platforms.
- Temperature monitoring is not available on every device.
- GPU monitoring depends on compatible hardware and drivers.
- Remote monitoring requires an established network connection.
- SSH communication introduces additional sampling latency.
- Standard microcontrollers require a separate telemetry implementation.
- Cross-platform and physical hardware verification remain ongoing.

## 15. Version History

### v0.5.0 — Initial Agent Implementation

**Features introduced:**

- Remote hardware monitoring agent
- SSH-based communication
- Structured JSON telemetry
- CPU and memory monitoring
- Disk and network monitoring
- Hardware temperature monitoring
- System information collection
- Optional NVIDIA GPU monitoring
- Integration with CircuitVault Hardware Monitoring

**Verification status:**

Local telemetry collection and simulated remote communication have been tested. Physical remote-device testing and broader platform compatibility verification remain pending.

---

**Project:** CircuitVault  
**Component:** CircuitVault Agent  
**Document:** INSTALLATION.md  
**Document version:** 0.5.0