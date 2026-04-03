import requests
import socket
import re
from datetime import datetime
import aiohttp
import asyncio
from colorama import Fore, Style, init

# Initialize colorama
init(autoreset=True)

def is_valid_scheme(proxy_input):
    # Reject socks proxies explicitly
    if any(scheme in proxy_input.lower() for scheme in ['socks4', 'socks5']):
        raise ValueError("Only HTTP/HTTPS proxies are supported.")
    return True

def parse_proxy_input(proxy_input):
    """Parse various proxy input formats into standard ip:port:user:pass format"""
    is_valid_scheme(proxy_input)  # Validate scheme

    if re.match(r'^[^:@]+:\d+:[^:@]+:[^:@]+$', proxy_input):
        return proxy_input

    match = re.match(r'^([^:@]+:\d+)@([^:@]+:[^:@]+)$', proxy_input)
    if match:
        return f"{match.group(1)}:{match.group(2)}"

    match = re.match(r'^([^:@]+:[^:@]+):([^:@]+:\d+)$', proxy_input)
    if match:
        return f"{match.group(2)}:{match.group(1)}"

    match = re.match(r'^([^:@]+:[^:@]+)@([^:@]+:\d+)$', proxy_input)
    if match:
        return f"{match.group(2)}:{match.group(1)}"

    if re.match(r'^[^:@]+:\d+$', proxy_input):
        return f"{proxy_input}:none:none"

    raise ValueError("Invalid proxy format. Supported formats:\n"
                    "ip:port:user:pass\n"
                    "ip:port@user:pass\n"
                    "user:pass:ip:port\n"
                    "user:pass@ip:port\n"
                    "ip:port (no auth)")

async def check_proxy(proxy, session=None):
    ip, port, username, password = proxy.split(':')

    proxy_url = f'http://{ip}:{port}' if username == "none" else f'http://{username}:{password}@{ip}:{port}'
    test_url = 'https://www.google.com'

    status = ""
    response_time = ""
    response_code = ""
    error_msg = ""
    start_time = datetime.now()

    proxy_formatted = {'http': proxy_url, 'https': proxy_url}

    try:
        if session:
            async with session.get(test_url, proxy=proxy_url, timeout=aiohttp.ClientTimeout(total=4)) as response:
                response_time = f"{(datetime.now() - start_time).total_seconds():.2f}s"
                response_code = str(response.status)
                status = f"{Fore.GREEN}Working{Style.RESET_ALL}" if response.status == 200 else f"{Fore.YELLOW}Status {response.status}{Style.RESET_ALL}"
        else:
            response = requests.get(test_url, proxies=proxy_formatted, timeout=4)
            response_time = f"{(datetime.now() - start_time).total_seconds():.2f}s"
            response_code = str(response.status_code)
            status = f"{Fore.GREEN}Working{Style.RESET_ALL}" if response.status_code == 200 else f"{Fore.YELLOW}Status {response.status_code}{Style.RESET_ALL}"
    except (aiohttp.ClientError, requests.exceptions.ProxyError) as e:
        status = f"{Fore.RED}Proxy Error{Style.RESET_ALL}"
        error_msg = str(e)
    except (asyncio.TimeoutError, requests.exceptions.ConnectTimeout):
        status = f"{Fore.RED}Timeout{Style.RESET_ALL}"
        error_msg = "Connection timed out"
    except (aiohttp.ClientConnectionError, requests.exceptions.ConnectionError):
        status = f"{Fore.RED}Connection Error{Style.RESET_ALL}"
        error_msg = "Failed to connect"
    except Exception as e:
        status = f"{Fore.RED}Error{Style.RESET_ALL}"
        error_msg = str(e)

    auth_display = "" if username == "none" else f" | Auth: {username}:{password}"
    output = (
        f"Proxy: {ip}:{port}{auth_display} | "
        f"Status: {status} | "
        f"Response Time: {response_time if response_time else 'N/A'} | "
        f"Response: {response_code if response_code else error_msg}"
    )

    is_working = "Working" in status
    return output, is_working
