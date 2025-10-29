Here are approaches by me and a uni-mate of making connecting to Cisco AnyConnect work on Linux without using the properitary client. Maybe others find it useful as well.

# How to use:

1st step (for both scripts): Add the VPN Connection to Network Manager. I don't remember exactly what I configured, but I ended up with the provided config file.

Now decide for one of the scripts:
* slim bash version - some manual steps
* automated python/selenium version - just TOTP is manual for now, but that can also be automated with a few lines of code

## Bash Script:
Execute the script, log into the university using the webbrowser. Open the developer tools and extract the content of the cookie with the name "webvpn". Enter it into the box and click enter to connect.

## Python Script:
Configure credentials.txt. Execute the Python Script (have dependencies installed), enter the TOTP token in the webbrowser. It should connect automatically.
