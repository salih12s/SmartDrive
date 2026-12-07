"""Generate a per-run Fast DDS UDP profile for Windows Isaac Sim and WSL."""
import argparse
import ipaddress
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows-host-ip", required=True)
    parser.add_argument("--wsl-ip", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    host = ipaddress.IPv4Address(args.windows_host_ip)
    wsl = ipaddress.IPv4Address(args.wsl_ip)
    content = f'''<?xml version="1.0" encoding="UTF-8"?>
<profiles xmlns="http://www.eprosima.com/XMLSchemas/fastRTPS_Profiles">
  <transport_descriptors>
    <transport_descriptor>
      <transport_id>UdpTransport</transport_id>
      <type>UDPv4</type>
      <maxInitialPeersRange>120</maxInitialPeersRange>
    </transport_descriptor>
  </transport_descriptors>
  <participant profile_name="udp_transport_profile" is_default_profile="true">
    <rtps>
      <builtin><initialPeersList>
        <locator><udpv4><address>{host}</address></udpv4></locator>
        <locator><udpv4><address>{wsl}</address></udpv4></locator>
      </initialPeersList></builtin>
      <userTransports><transport_id>UdpTransport</transport_id></userTransports>
      <useBuiltinTransports>false</useBuiltinTransports>
    </rtps>
  </participant>
</profiles>
'''
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(content, encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
