"""Network Diagnostic Toolkit using only the Python standard library."""

from contextlib import contextmanager
from datetime import datetime, timezone
import os
import socket
import sqlite3
import subprocess
from typing import Iterable, Iterator, List, Optional, Tuple

DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "network_diagnostics.db"
)
DEFAULT_PORTS = (80, 443, 22)


@contextmanager
def _db_connection(db_path: str) -> Iterator[sqlite3.Connection]:
    """Open, commit/rollback, and deterministically close a SQLite connection."""
    conn = sqlite3.connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """Create the diagnostics log table if it does not already exist."""
    with _db_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS diagnostics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                host TEXT NOT NULL,
                check_type TEXT NOT NULL,
                result TEXT NOT NULL,
                timestamp TEXT NOT NULL
            )
            """
        )


def log_result(
    host: str,
    check_type: str,
    result: str,
    db_path: str = DEFAULT_DB_PATH,
    timestamp: Optional[str] = None,
) -> None:
    """Persist a single diagnostic check result to SQLite."""
    init_db(db_path)
    ts = timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    with _db_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO diagnostics (host, check_type, result, timestamp)
            VALUES (?, ?, ?, ?)
            """,
            (host, check_type, result, ts),
        )


def get_history(
    db_path: str = DEFAULT_DB_PATH, limit: int = 10
) -> List[Tuple[str, str, str, str]]:
    """Return up to the last `limit` logged results (host, check_type, result, timestamp)."""
    if limit <= 0:
        raise ValueError("limit must be a positive integer.")
    init_db(db_path)
    with _db_connection(db_path) as conn:
        cursor = conn.execute(
            """
            SELECT host, check_type, result, timestamp
            FROM diagnostics
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return cursor.fetchall()


def _normalize_host(host: str) -> str:
    """Strip whitespace and validate that a host or domain name is non-empty."""
    cleaned = host.strip()
    if not cleaned:
        raise ValueError("Host cannot be empty.")
    return cleaned


def dns_lookup(host: str, db_path: str = DEFAULT_DB_PATH) -> Tuple[bool, str]:
    """Resolve a domain name to an IPv4 address using socket.gethostbyname."""
    target = _normalize_host(host)
    try:
        ip_address = socket.gethostbyname(target)
        message = f"Resolved {target} -> {ip_address}"
        ok = True
    except socket.gaierror as exc:
        message = f"DNS lookup failed for {target}: {exc}"
        ok = False

    log_result(target, "DNS", message, db_path=db_path)
    return ok, message


def ping_host(
    host: str, timeout_seconds: int = 2, db_path: str = DEFAULT_DB_PATH
) -> Tuple[bool, str]:
    """Check whether a host responds to a single ICMP echo request."""
    target = _normalize_host(host)
    if os.name == "nt":
        cmd = ["ping", "-n", "1", "-w", str(timeout_seconds * 1000), target]
    else:
        cmd = ["ping", "-c", "1", "-W", str(timeout_seconds), target]

    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds + 2,
            check=False,
        )
        if completed.returncode == 0:
            ok = True
            message = f"{target} is UP"
        else:
            ok = False
            message = f"{target} is DOWN (exit code {completed.returncode})"
    except (subprocess.TimeoutExpired, OSError) as exc:
        ok = False
        message = f"Ping error for {target}: {exc}"

    log_result(target, "PING", message, db_path=db_path)
    return ok, message


def validate_port(port: int) -> int:
    """Validate that a port number is an integer between 1 and 65535."""
    if isinstance(port, bool) or not isinstance(port, int):
        raise ValueError(f"Invalid port: {port!r}. Must be an integer 1-65535.")
    if not (1 <= port <= 65535):
        raise ValueError(f"Port out of range: {port}. Must be between 1 and 65535.")
    return port


def parse_ports(raw_ports: str) -> List[int]:
    """Parse a comma-separated port string (or return DEFAULT_PORTS if blank)."""
    stripped = raw_ports.strip()
    if not stripped:
        return list(DEFAULT_PORTS)

    ports: List[int] = []
    for part in stripped.split(","):
        token = part.strip()
        if not token:
            continue
        try:
            port_num = int(token)
        except ValueError as exc:
            raise ValueError(f"Invalid port value: {token!r}") from exc
        ports.append(validate_port(port_num))

    if not ports:
        raise ValueError("No valid ports provided.")
    return ports


def check_port(
    host: str, port: int, timeout: float = 1.0
) -> bool:
    """Test whether a single TCP port is open on `host` using connect_ex."""
    target = _normalize_host(host)
    valid_port = validate_port(port)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((target, valid_port)) == 0


def check_ports(
    host: str,
    ports: Iterable[int] = DEFAULT_PORTS,
    timeout: float = 1.0,
    db_path: str = DEFAULT_DB_PATH,
) -> Tuple[bool, str]:
    """Check a list of TCP ports on `host` and log a summary to SQLite."""
    target = _normalize_host(host)
    validated_ports = [validate_port(p) for p in ports]
    if not validated_ports:
        raise ValueError("At least one port must be provided.")

    statuses: List[str] = []
    any_open = False
    try:
        for port in validated_ports:
            is_open = check_port(target, port, timeout=timeout)
            if is_open:
                any_open = True
                statuses.append(f"{port}:OPEN")
            else:
                statuses.append(f"{port}:CLOSED")
        message = ", ".join(statuses)
    except socket.gaierror as exc:
        any_open = False
        message = f"Port check failed for {target}: {exc}"

    log_result(target, "PORT", message, db_path=db_path)
    return any_open, message


def print_history(db_path: str = DEFAULT_DB_PATH, limit: int = 10) -> None:
    """Display the last `limit` diagnostic records."""
    rows = get_history(db_path=db_path, limit=limit)
    if not rows:
        print("No diagnostic history recorded yet.")
        return

    print(f"\nLast {len(rows)} diagnostic result(s):")
    print("-" * 72)
    for host, check_type, result, timestamp in rows:
        print(f"[{timestamp}] {check_type:<4} | {host} | {result}")
    print("-" * 72)


def run_menu(db_path: str = DEFAULT_DB_PATH) -> None:
    """Run the interactive command-line menu loop."""
    init_db(db_path)
    print("Network Diagnostic Toolkit (Standard Library Only)")
    print("Note: Only run port checks against your own machine, router, or authorized hosts.")

    while True:
        print("\nMenu: 1) DNS  2) Ping  3) Port  4) History  5) Exit")
        choice = input("Select an option (1-5): ").strip()

        if choice == "1":
            host = input("Enter domain or host: ")
            try:
                _, message = dns_lookup(host, db_path=db_path)
                print(message)
            except ValueError as exc:
                print(f"Error: {exc}")

        elif choice == "2":
            host = input("Enter host or IP to ping: ")
            try:
                _, message = ping_host(host, db_path=db_path)
                print(message)
            except ValueError as exc:
                print(f"Error: {exc}")

        elif choice == "3":
            host = input("Enter authorized host or IP (e.g. 127.0.0.1): ")
            raw_ports = input("Enter comma-separated ports [default 80,443,22]: ")
            try:
                ports = parse_ports(raw_ports)
                _, message = check_ports(host, ports=ports, db_path=db_path)
                print(f"{host.strip()} -> {message}")
            except ValueError as exc:
                print(f"Error: {exc}")

        elif choice == "4":
            print_history(db_path=db_path, limit=10)

        elif choice in {"5", "q", "Q", "exit"}:
            print("Goodbye.")
            break

        else:
            print("Invalid choice. Please enter 1, 2, 3, 4, or 5.")


if __name__ == "__main__":
    run_menu()
