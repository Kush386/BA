import subprocess
import time
import requests
import os

def change_ip():
    # Hier den korrekten Pfad zur nordvpn.exe angeben
    nordvpn_path = r"C:\Program Files\NordVPN\nordvpn.exe"
    if not os.path.exists(nordvpn_path):
        print("NordVPN-Executable nicht gefunden unter:", nordvpn_path, flush=True)
        return

    try:
        result = subprocess.run(
            [nordvpn_path, "--connect"],
            capture_output=True,
            text=True
        )
        print("VPN IP wurde gewechselt. Ausgabe:", result.stdout, flush=True)
        if result.stderr:
            print("Fehlerausgabe:", result.stderr, flush=True)
    except Exception as e:
        print("Fehler beim IP-Wechsel:", e, flush=True)
    print("Warte 30 Sekunden, bis die Verbindung stabil ist...", flush=True)
    time.sleep(30)

def get_current_ip():
    try:
        response = requests.get("https://api.ipify.org?format=json")
        if response.status_code == 200:
            return response.json().get("ip", "Unbekannt")
        else:
            return f"Fehler: {response.status_code}"
    except Exception as e:
        return f"Fehler beim Abrufen der IP: {e}"

def main():
    print("Aktuelle IP:", flush=True)
    ip_before = get_current_ip()
    print(ip_before, flush=True)

    change_ip()

    print("Neue IP (nach Rotation):", flush=True)
    ip_after = get_current_ip()
    print(ip_after, flush=True)

if __name__ == "__main__":
    main()
