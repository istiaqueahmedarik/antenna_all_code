import socket
import time
import datetime

UDP_IP = "127.0.0.1"
UDP_PORT = 5017

print(f"Sending UDP messages to {UDP_IP}:{UDP_PORT}. Press Ctrl+C to stop.")
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

try:
    counter = 1
    while True:
        msg = f"Test message #{counter} - {datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3]}"
        sock.sendto(msg.encode('utf-8'), (UDP_IP, UDP_PORT))
        print(f"Sent: {msg}")
        counter += 1
        time.sleep(2)
except KeyboardInterrupt:
    print("\nStopped.")
