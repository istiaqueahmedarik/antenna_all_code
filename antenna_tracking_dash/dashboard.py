import sys
import math
import json
from PySide6.QtWidgets import QApplication, QMainWindow, QTextEdit, QVBoxLayout, QHBoxLayout, QWidget, QPushButton, QLineEdit, QLabel
from PySide6.QtNetwork import QUdpSocket, QHostAddress

class Dashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("UDP Dashboard (Port 5017)")
        self.resize(600, 400)
        self.my_lat = None
        self.my_lon = None

        # UI Setup
        central_widget = QWidget()
        layout = QVBoxLayout(central_widget)
        
        # Buttons Setup
        button_layout = QHBoxLayout()
        self.btn_left = QPushButton("Left")
        self.btn_stop = QPushButton("Stop")
        self.btn_right = QPushButton("Right")
        
        button_layout.addWidget(self.btn_left)
        button_layout.addWidget(self.btn_stop)
        button_layout.addWidget(self.btn_right)
        
        layout.addLayout(button_layout)
        
        # Lat/Lon Setup
        lat_lon_layout = QHBoxLayout()
        self.lat_input = QLineEdit()
        self.lat_input.setPlaceholderText("Latitude")
        self.lon_input = QLineEdit()
        self.lon_input.setPlaceholderText("Longitude")
        self.btn_set_latlon = QPushButton("Set Lat/Lon")
        
        lat_lon_layout.addWidget(QLabel("Lat:"))
        lat_lon_layout.addWidget(self.lat_input)
        lat_lon_layout.addWidget(QLabel("Lon:"))
        lat_lon_layout.addWidget(self.lon_input)
        lat_lon_layout.addWidget(self.btn_set_latlon)
        
        self.lbl_bearing = QLabel("Bearing: N/A")
        self.lbl_bearing.setStyleSheet("font-weight: bold; color: blue;")
        lat_lon_layout.addWidget(self.lbl_bearing)
        
        self.btn_reset = QPushButton("Reset")
        lat_lon_layout.addWidget(self.btn_reset)
        
        layout.addLayout(lat_lon_layout)
        
        # Connect buttons
        self.btn_left.clicked.connect(lambda: self.send_command("A:2000"))
        self.btn_stop.clicked.connect(lambda: self.send_command("A:1500"))
        self.btn_right.clicked.connect(lambda: self.send_command("A:1000"))
        self.btn_set_latlon.clicked.connect(self.send_lat_lon)
        self.btn_reset.clicked.connect(self.reset_tracking)

        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        # Set a monospaced font for better readability
        font = self.text_edit.font()
        font.setFamily("Courier New")
        self.text_edit.setFont(font)
        layout.addWidget(self.text_edit)
        
        self.setCentralWidget(central_widget)

        # UDP Setup
        self.udp_socket = QUdpSocket(self)
        
        # Bind to port 5017 (listening on all network interfaces)
        if self.udp_socket.bind(5017):
            self.text_edit.append("✅ Successfully bound and listening on UDP port 5017...")
        else:
            self.text_edit.append("❌ Failed to bind to UDP port 5017. Make sure it's not already in use.")
            
        self.udp_socket.readyRead.connect(self.read_pending_datagrams)

    def read_pending_datagrams(self):
        while self.udp_socket.hasPendingDatagrams():
            datagram = self.udp_socket.receiveDatagram()
            raw_data = datagram.data()
            
            try:
                # Convert QByteArray to python bytes and decode
                message = bytes(raw_data).decode('utf-8', errors='replace')
                sender_ip = datagram.senderAddress().toString()
                sender_port = datagram.senderPort()
                
                # Strip prefix for IPv4-mapped IPv6 addresses if present (e.g. ::ffff:127.0.0.1)
                ip_display = sender_ip.replace("::ffff:", "")
                
                try:
                    data_json = json.loads(message)
                    if data_json.get("type") == "rover_gps_compass":
                        self.my_lat = data_json.get("latitude")
                        self.my_lon = data_json.get("longitude")
                        target_lat = self.lat_input.text().strip()
                        target_lon = self.lon_input.text().strip()
                        print(self.my_lat, self.my_lon, target_lat, target_lon)
                        if self.my_lat is not None and self.my_lon is not None and target_lat and target_lon:
                            try:
                                bearing = self.calculate_bearing(float(target_lat), float(target_lon), float(self.my_lat), float(self.my_lon))
                                self.lbl_bearing.setText(f"Bearing: {bearing:.1f}°")
                                self.send_command(f"T:{-1*int(bearing)}", log=False)
                            except ValueError:
                                pass
                        
                        # Don't flood text_edit with high rate telemetry
                        continue
                except json.JSONDecodeError:
                    pass
                
                self.text_edit.append(f"[{ip_display}:{sender_port}] {message}")
            except Exception as e:
                self.text_edit.append(f"[Error reading datagram]: {e}")

    def send_command(self, cmd, log=True):
        target_ip = QHostAddress("192.168.2.40")
        target_port = 5018
        data = cmd.encode('utf-8')
        self.udp_socket.writeDatagram(data, target_ip, target_port)
        if log:
            self.text_edit.append(f"📤 Sent command to 192.168.2.40:5018 -> {cmd}")

    def send_lat_lon(self):
        lat = self.lat_input.text().strip()
        lon = self.lon_input.text().strip()
        if lat and lon:
            cmd = f"LAT:{lat},LON:{lon}"
            self.send_command(cmd)

    def reset_tracking(self):
        self.lat_input.clear()
        self.lon_input.clear()
        self.lbl_bearing.setText("Bearing: N/A")
        self.send_command("R")

    def calculate_bearing(self, my_lat, my_lon, target_lat, target_lon):
        """
        Calculate the bearing angle in degrees from my_gps to target_gps.
        Assumes my_gps is pointing to true north.
        """
        # Convert degrees to radians
        lat1 = math.radians(float(my_lat))
        lon1 = math.radians(float(my_lon))
        lat2 = math.radians(float(target_lat))
        lon2 = math.radians(float(target_lon))
        
        d_lon = lon2 - lon1
        
        y = math.sin(d_lon) * math.cos(lat2)
        x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(d_lon)
        
        bearing_rad = math.atan2(y, x)
        bearing_deg = math.degrees(bearing_rad)
        
        # Normalize to 0-360 degrees
        return (bearing_deg + 360) % 360

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Dashboard()
    window.show()
    sys.exit(app.exec())
