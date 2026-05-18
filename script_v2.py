#!/usr/bin/env python3
import subprocess

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select
from selenium.webdriver.common.keys import Keys
from selenium import webdriver
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.common.exceptions import WebDriverException

import sys
import configparser
from time import sleep

# reads username, password, and some other parameters from credentials.txt file
# file should look like:
# [CREDENTIALS]
# username=your_user_name
# password=your_password
# [PARAMETERS]
# group=Studierende
# gwcert=pin-sha256:rdtyUzzoJzC9csn2mcK0to56jr7xbkhNKWbviHmtez0=
# vpn_name=KF VPN
# vpn_web_url=https://univpn.uni-graz.at/ub
# vpn_gw_url=https://univpn.uni-graz.at/ub
class Params:
   def __init__(self, path):
        config = configparser.ConfigParser()

        # make sure to grant strict permissions for reading this file
        config.read(path)

        # credentials for KFU account (username is the email)
        self.username = config.get("CREDENTIALS", "username")
        # afaik, KFU does not have a separate "Netzzugangspasswort"
        self.password = config.get("CREDENTIALS", "password")

        # group to login with (usually "Studierende")
        self.group = config.get("PARAMETERS", "group")

        # generated with openssl s_client -connect univpn.uni-graz.at:443 -showcerts </dev/null 2>/dev/null | openssl x509 -pubkey -noout | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | openssl enc -base64
        self.gwcert = config.get("PARAMETERS", "gwcert")

        # name of VPN (how it shows up in networkmanager)
        self.vpn_name = config.get("PARAMETERS", "vpn_name")

        # currently https://univpn.uni-graz.at/ub
        self.vpn_web_url =  config.get("PARAMETERS", "vpn_web_url")

        # vpn gateway (currently univpn.uni-graz.at)
        self.vpn_gw_url =  config.get("PARAMETERS", "vpn_gw_url")


# Attempts to initialize a Selenium WebDriver using available drivers.
# Tries Firefox and Chrome drivers installed via the system package manager or Snap.
def get_driver():
    # List of driver initialization attempts
    attempts = [
        lambda: webdriver.Firefox(),
        lambda: webdriver.Chrome(),
        lambda: webdriver.Firefox(service=FirefoxService("/snap/bin/geckodriver")),
        lambda: webdriver.Chrome(service=ChromeService("/snap/bin/chromedriver")),
    ]
    
    for attempt in attempts:
        try:
            return attempt()
        except WebDriverException:
            continue  # Skip to the next driver if this one fails
        except Exception:
            continue  # Handle any unexpected exceptions and try the next

    raise RuntimeError("No suitable WebDriver could be initialized.")


# selects "Studierende" from the drop down menu, clicks login button
def select_group(d, group):
    # select group (Studierende)
    dropdown_menu = Select(d.find_element(By.NAME, "group_list"))
    dropdown_menu.select_by_visible_text(group)
    login_button = d.find_element(By.NAME, "Login")
    login_button.click()

# fills in username and password fields, presses ENTER
def login(d, username: str, password: str):
    d.find_element(By.NAME, "username").send_keys(username)

    pwfield = d.find_element(By.NAME, "password")
    pwfield.send_keys(password)
    pwfield.send_keys(Keys.RETURN)

# obtains webdriver
# selects group
# performs login
# waits for user to supply TOTP
# returns "webvpn" cookie
def get_cookie(params: Params):

    # init webdriver
    d = get_driver()

    # go to login page
    d.get(params.vpn_web_url)

    # select group (usually "Studierende")
    select_group(d, params.group)

    # fill in username, password, press enter
    login(d, params.username, params.password)

    # wait for user to supply TOTP and click login or press enter
    #TODO: Automate TOTP

    # there is probably a better way to wait that just sleeping
    while d.current_url.endswith("portal.html") == False:
        sleep(1)

    # get the value of the webvpn cookie
    cookie = d.get_cookie("webvpn")

    # shutdown webdriver
    d.quit()

    return cookie['value']

# invoke NetworkManager cli to activate vpn connection specified in params.vpn_name
def nmcli_vpn_up(cookie, params: Params):

    passwd_file = f"""
    vpn.secrets.cookie:{cookie}
    vpn.secrets.gateway:{params.vpn_gw_url}
    vpn.secrets.gwcert:{params.gwcert}
    vpn.secrets.resolve:
    """
    process = subprocess.run(
        ["nmcli", "con", "up", params.vpn_name, "passwd-file", "/proc/self/fd/0"],
        input=passwd_file,
        text=True,
        capture_output=True
    )

    process.check_returncode()


def nmcli_con_down(con_name):
    p = subprocess.run(
        ["nmcli", "con", "down", con_name],
        capture_output=True,
        text=True
    )
    p.check_returncode()

# return true if con is currently up,
def nmcli_check_if_con_up(con_name) -> bool:

    p = subprocess.run(
        ["nmcli", "con", "show", "--active"],
        capture_output=True,
        text=True
    )
    p.check_returncode()

    return con_name in p.stdout

# return true if the connection exists
def nmcli_con_exists(con_name) -> bool:
    p = subprocess.run(
        ["nmcli", "con", "show"],
        capture_output=True,
        text=True
    )
    p.check_returncode()

    return con_name in p.stdout

def send_notification(msg, app_name="VPN"):
    subprocess.run(
        ["notify-send", "-a", app_name, msg]
    ).check_returncode()



def main():

    if len(sys.argv) != 2:
        send_notification("Supply exactly one arg (path to credentials file).")
        exit(1)
    
    # get params from file
    try: 
        params = Params(sys.argv[1])
    except Exception as e:
        send_notification(f"Could not open parameter file: {str(e)}")
        exit(2)

    # check if connection is already up, if yes, disable it and terminate
    try:
        # check if con exists before trying to check if it is up
        if nmcli_con_exists(params.vpn_name):
            if nmcli_check_if_con_up(params.vpn_name):
                nmcli_con_down(params.vpn_name)
                send_notification("Disconnected sucessfully.", params.vpn_name)
                exit(0)
        # connection must exist before trying to activate it
        else:
            send_notification("You're trying to activate a connection that does not exist.", params.vpn_name)
            exit(3)
    except Exception as e:
        send_notification(str(e), params.vpn_name)
        

    # get cookie using selenium
    try:
        cookie = get_cookie(params)
    except Exception as e:
        send_notification(f"Could not fetch webvpn cookie: {str(e)}", params.vpn_name)
        exit(4)

    # activate NM connection
    try:
        nmcli_vpn_up(cookie, params)
        send_notification("Connected successfully!", params.vpn_name)
    except Exception as e:
        send_notification(f"Could not activate connection {params.vpn_name}: {str(e)}", params.vpn_name)
        exit(5)

if __name__ == "__main__":
    main()
