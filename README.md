# Network Diagnostic Toolkit

A beginner-friendly, command-line network diagnostic tool written in Python. It uses **only Python's built-in standard library**, so you do not need to install any external packages.

## What This Tool Does

This toolkit helps you run basic network checks from a simple text menu and automatically saves the results for later review:

1. **DNS Lookup (`1) DNS`)** — Converts a website or domain name (like `example.com`) into its IPv4 address using `socket.gethostbyname`.
2. **Ping Check (`2) Ping`)** — Sends a single ICMP ping (`ping`) to see whether a computer, server, or IP address is reachable (`UP` or `DOWN`).
3. **Port Check (`3) Port`)** — Checks whether specific TCP ports (default: `80`, `443`, `22`) are `OPEN` or `CLOSED` on a target host using `socket.connect_ex`.
4. **History Log (`4) History`)** — Automatically records every DNS, Ping, and Port check in a local SQLite database (`network_diagnostics.db`) with the host, check type, result, and UTC timestamp, and displays the last 10 results.

> **Safety Note:** Only run port checks against your own machine (such as `127.0.0.1`), your own router, or hosts you have explicit permission to test.

---

## Requirements

- **Python 3** installed on your system (no `pip install` needed).

---

## How to Run the App (Step by Step)

1. **Open a terminal** (PowerShell, Command Prompt, or Terminal) in the project folder (`Diagnostic Tool`).
2. **Start the program** by running:
   ```bash
   python network_toolkit.py
   ```
3. You will see the main menu:
   ```text
   Network Diagnostic Toolkit (Standard Library Only)
   Note: Only run port checks against your own machine, router, or authorized hosts.

   Menu: 1) DNS  2) Ping  3) Port  4) History  5) Exit
   Select an option (1-5):
   ```
4. **Type a number (`1`–`5`) and press Enter** to run a check or exit.

---

## Examples: How to Use Each Option & Check Results

### Example 1: Check DNS Resolution (`1) DNS`)
Use this to verify that a domain name resolves to an IP address.

```text
Select an option (1-5): 1
Enter domain or host: localhost
Resolved localhost -> 127.0.0.1
```

If a domain cannot be resolved, it prints a friendly error instead of crashing:
```text
DNS lookup failed for invalid.example: [Errno 11001] getaddrinfo failed
```

---

### Example 2: Check If a Host Is Reachable (`2) Ping`)
Use this to test basic connectivity to your own machine, router, or another host.

```text
Select an option (1-5): 2
Enter host or IP to ping: 127.0.0.1
127.0.0.1 is UP
```

If the host does not respond within 2 seconds, it reports:
```text
192.0.2.1 is DOWN (exit code 1)
```

---

### Example 3: Check TCP Ports (`3) Port`)
Use this to check whether services are listening on specific ports on an authorized host.

- Press **Enter** at the ports prompt to use the default ports (`80,443,22`), or type your own comma-separated list (for example, `80,443,8080`).

```text
Select an option (1-5): 3
Enter authorized host or IP (e.g. 127.0.0.1): 127.0.0.1
Enter comma-separated ports [default 80,443,22]: 80,443
127.0.0.1 -> 80:CLOSED, 443:CLOSED
```

Any port that accepts a connection appears as `OPEN` (for example, `80:OPEN`). Valid port numbers are `1` through `65535`.

---

### Example 4: View Your Past Results (`4) History`)
Every check you run is automatically saved to `network_diagnostics.db`. Choose `4` to view the **last 10 results**:

```text
Select an option (1-5): 4

Last 3 diagnostic result(s):
------------------------------------------------------------------------
[2026-12-04 08:45:12 UTC] PORT | 127.0.0.1 | 80:CLOSED, 443:CLOSED
[2026-12-04 08:45:02 UTC] PING | 127.0.0.1 | 127.0.0.1 is UP
[2026-12-04 08:44:50 UTC] DNS  | localhost | Resolved localhost -> 127.0.0.1
------------------------------------------------------------------------
```

---

### Example 5: Exit the Program (`5) Exit`)
Type `5` (or `q` / `exit`) and press Enter:

```text
Select an option (1-5): 5
Goodbye.
```

---

## How to View All Saved Results in the Database

If you want to inspect **all** recorded rows (beyond the last 10 shown in the menu), you can query `network_diagnostics.db` directly using Python's built-in `sqlite3` module:

```bash
python -c "import sqlite3; print('\n'.join(map(str, sqlite3.connect('network_diagnostics.db').execute('SELECT id, host, check_type, result, timestamp FROM diagnostics ORDER BY id DESC').fetchall())))"
```

---

## How to Run the Automated Tests

To verify that all functions in the toolkit work properly, run the unit test suite in `test_network_toolkit.py`:

```bash
python -m unittest -v test_network_toolkit.py
```

The test suite verifies:
- Successful DNS resolution and graceful handling of invalid domains
- Port number validation (rejecting invalid or out-of-range ports)
- Detecting both `OPEN` and `CLOSED` local TCP ports
- Handling `UP` and `DOWN` ping responses
- Saving and retrieving the latest 10 rows from SQLite history

---

## Project Files

| File | Purpose |
| --- | --- |
| `network_toolkit.py` | Main interactive CLI app and diagnostic/database functions |
| `test_network_toolkit.py` | Unit tests using Python's `unittest` framework |
| `network_diagnostics.db` | SQLite database file created automatically when you run checks |
