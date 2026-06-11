import socket
import struct
import threading
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import NavSatFix
import math
import time

SEND_MCAST_GRP = '239.255.0.17'
SEND_PORT = 5002

class ROSNode(Node):
    def __init__(self, callback):
        super().__init__('udp_tkinter_app')
        best_effort_qos = rclpy.qos.QoSProfile(
            depth=10,
            reliability=rclpy.qos.ReliabilityPolicy.BEST_EFFORT,
            durability=rclpy.qos.DurabilityPolicy.VOLATILE
        )
        self.create_subscription(NavSatFix,
                                 '/mavros/global_position/global',
                                 callback,
                                 best_effort_qos)

class UDPReceiverApp:
    def __init__(self, master):
        self.master = master
        master.title("Antenna Tracker")
        master.geometry("800x650")
        master.configure(bg="#f0f0f0")

        self.messages_visible = False
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure("TLabel", background="#f0f0f0")
        self.style.configure("TFrame", background="#f0f0f0")
        self.style.configure("TButton", font=("Poppins", 14))

        self.frame = ttk.Frame(master, padding=10)
        self.frame.pack(expand=True, fill="both")

        coord_frame = ttk.Frame(self.frame)
        coord_frame.pack(fill="x", pady=(0, 10))
        ttk.Label(coord_frame, text="Ref Lat:").pack(side="left")
        self.lat_var = tk.DoubleVar(value=0.0)
        ttk.Entry(coord_frame, textvariable=self.lat_var,
                  width=10).pack(side="left", padx=5)
        ttk.Label(coord_frame, text="Ref Lon:").pack(side="left")
        self.lon_var = tk.DoubleVar(value=0.0)
        ttk.Entry(coord_frame, textvariable=self.lon_var,
                  width=10).pack(side="left", padx=5)

        btn_frame = ttk.Frame(self.frame)
        btn_frame.pack(pady=(0, 10))
        ttk.Button(btn_frame, text="⬅ Left (Send 1000)",
                   command=lambda: self.send_udp(1000)).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Right (Send 2000) ➡",
                   command=lambda: self.send_udp(2000)).pack(side="left", padx=5)
        self.toggle_button = ttk.Button(
            btn_frame, text="Show Debug Pane", command=self.toggle_visibility)
        self.toggle_button.pack(side="left", padx=5)

        self.autonomous_mode = tk.BooleanVar(value=False)
        ttk.Checkbutton(btn_frame, text="Autonomous", variable=self.autonomous_mode).pack(side="left", padx=5)

        self.label = ttk.Label(
            self.frame, text="Received UDP Data (Multicast):", font=("Segoe UI", 12))
        self.text_area = ScrolledText(self.frame, wrap=tk.WORD, font=(
            "Consolas", 11), height=8, state=tk.DISABLED)

        a_frame = ttk.Frame(self.frame)
        a_frame.pack(fill="x", pady=(5, 0))
        ttk.Label(a_frame, text="Angle",
                  font=("Segoe UI", 14)).pack(anchor="w")
        self.a_var = tk.StringVar(value="None")
        self.a_label = ttk.Label(a_frame, textvariable=self.a_var, font=(
            "Segoe UI", 24, 'bold'), wraplength=660)
        self.a_label.pack(fill="x", pady=(2, 10))

        gps_frame = ttk.Frame(self.frame)
        gps_frame.pack(fill="x", pady=(5, 0))
        self.current_gps_var = tk.StringVar(value="GPS: N/A")
        ttk.Label(gps_frame, textvariable=self.current_gps_var,
                  font=("Segoe UI", 12)).pack(side="left")
        self.angle_var = tk.StringVar(value="Angle: N/A")
        ttk.Label(gps_frame, textvariable=self.angle_var, font=(
            "Segoe UI", 12)).pack(side="left", padx=20)

        self.current_heading = None
        self.desired_bearing = None
        self.autonomous_active = False

        threading.Thread(target=self.start_ros2, daemon=True).start()
        threading.Thread(target=self.listen_udp, daemon=True).start()
        self.master.after(100, self.autonomous_loop)

    def toggle_visibility(self):
        self.messages_visible = not self.messages_visible
        if self.messages_visible:
            self.label.pack(anchor="w", pady=(5, 0))
            self.text_area.pack(expand=False, fill="both", pady=(0, 10))
            self.toggle_button.config(text="Hide Debug Pane")
        else:
            self.label.forget()
            self.text_area.forget()
            self.toggle_button.config(text="Show Debug Pane")

    def listen_udp(self):
        MCAST_GRP = '239.255.0.16'
        MCAST_PORT = 5003
        sock = socket.socket(
            socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('', MCAST_PORT))
        mreq = struct.pack('4s4s', socket.inet_aton(
            MCAST_GRP), socket.inet_aton('0.0.0.0'))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        while True:
            data, addr = sock.recvfrom(4096)
            text = data.decode(errors='ignore')
            msg = f"{text}\n"
            if self.messages_visible:
                self.master.after(0, self.append_text, msg)
            if text.startswith('A'):
                try:
                    heading = float(text[1:].strip())
                    self.current_heading = heading
                    self.master.after(0, self.a_var.set, f"{heading:.1f}°")
                except ValueError:
                    pass

    def append_text(self, message):
        self.text_area.config(state=tk.NORMAL)
        self.text_area.insert(tk.END, message)
        self.text_area.see(tk.END)
        self.text_area.config(state=tk.DISABLED)

    def send_udp(self, message):
        sock = socket.socket(
            socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        sock.sendto(str(message).encode(), (SEND_MCAST_GRP, SEND_PORT))

    def start_ros2(self):
        rclpy.init()
        node = ROSNode(self.gps_callback)
        executor = rclpy.executors.SingleThreadedExecutor()
        executor.add_node(node)
        try:
            executor.spin()
        finally:
            node.destroy_node()
            rclpy.shutdown()

    def gps_callback(self, data):
        lat = data.latitude
        lon = data.longitude
        self.master.after(0, self.current_gps_var.set,
                          f"GPS: {lat:.6f}, {lon:.6f}")
        self.master.after(0, self.update_angle, lat, lon)

    def update_angle(self, lat2, lon2):
        lat1 = math.radians(self.lat_var.get())
        lon1 = math.radians(self.lon_var.get())
        lat2_r = math.radians(lat2)
        lon2_r = math.radians(lon2)
        dlon = lon2_r - lon1
        x = math.sin(dlon) * math.cos(lat2_r)
        y = math.cos(lat1) * math.sin(lat2_r) - math.sin(lat1) * math.cos(lat2_r) * math.cos(dlon)
        bearing = (math.degrees(math.atan2(x, y)) + 360) % 360
        self.desired_bearing = 360-bearing
        if self.current_heading is not None:
            diff = (bearing - self.current_heading + 180) % 360 - 180
            direction = 'Right' if diff > 0 else 'Left'
            angle_str = f"{abs(diff):.1f}° {direction} ({bearing:.1f}°)"
        else:
            angle_str = f"({bearing:.1f}°)"
        self.angle_var.set(f"Angle: {angle_str}")

    def autonomous_loop(self):
        if self.autonomous_mode.get() and self.current_heading is not None and self.desired_bearing is not None:
            diff = (self.desired_bearing - self.current_heading + 180) % 360 - 180
            if abs(diff) > 2:
                if diff > 0:
                    self.send_udp(2000)
                else:
                    self.send_udp(1000)
        self.master.after(500, self.autonomous_loop)

if __name__ == "__main__":
    root = tk.Tk()
    app = UDPReceiverApp(root)
    root.mainloop()
