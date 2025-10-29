#!/bin/bash
host="https://univpn.uni-graz.at/ub"
#host="https://univpn.uni-graz.at"
#generated usind: openssl s_client -connect univpn.uni-graz.at:443 -showcerts </dev/null 2>/dev/null | openssl x509 -pubkey -noout | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | openssl enc -base64
gwcert="pin-sha256:IobyPW8QKTOgOBxZEubzqnRrWKQeTqqX4vHRi/ePEQ4="
xdg-open "${host}"
cookie=$(zenity --entry --title="Cookie (extract with e.g. Developer Tools):" --text="webvpn=...")

if [ $? -eq 1 ]; then
    echo "User  canceled the input."
    exit 1
fi

nmcli con up 'KF VPN' passwd-file /proc/self/fd/5 5<<EOF
vpn.secrets.cookie:${cookie}
vpn.secrets.gateway:${host}
vpn.secrets.gwcert:${gwcert}
vpn.secrets.resolve:
EOF

