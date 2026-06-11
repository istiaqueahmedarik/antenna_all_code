#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
import random
import math
from sensor_msgs.msg import NavSatFix, NavSatStatus

class GPSSimulator(Node):
    def __init__(self):
        super().__init__('gps_simulator')

        # Declare parameters with default values
        self.declare_parameter('topic', '/mavros/global_position/global')
        self.declare_parameter('rate', 1.0)
        self.declare_parameter('latitude', 37.4275)
        self.declare_parameter('longitude', -122.1697)
        self.declare_parameter('altitude', 30.0)
        self.declare_parameter('sigma_lat', 1e-5)
        self.declare_parameter('sigma_lon', 1e-5)
        self.declare_parameter('sigma_alt', 1.0)
        self.declare_parameter('circle_radius_m', 10.0)  # meters
        self.declare_parameter('circle_rate_hz', 0.05)   # revolutions per second

        # Get parameters
        topic       = self.get_parameter('topic').get_parameter_value().string_value
        rate_hz     = self.get_parameter('rate').get_parameter_value().double_value
        self.base_lat    = 0.0  # Center at 0,0
        self.base_lon    = 0.0
        self.base_alt    = self.get_parameter('altitude').get_parameter_value().double_value
        self.sigma_lat   = self.get_parameter('sigma_lat').get_parameter_value().double_value
        self.sigma_lon   = self.get_parameter('sigma_lon').get_parameter_value().double_value
        self.sigma_alt   = self.get_parameter('sigma_alt').get_parameter_value().double_value
        self.circle_radius_m = self.get_parameter('circle_radius_m').get_parameter_value().double_value
        self.circle_rate_hz  = self.get_parameter('circle_rate_hz').get_parameter_value().double_value

        # Covariance matrix (row-major; here diag = [σ²,σ²,σ²])
        self.cov = [self.sigma_lat**2, 0.0, 0.0,
                    0.0, self.sigma_lon**2, 0.0,
                    0.0, 0.0, self.sigma_alt**2]

        self.publisher_ = self.create_publisher(NavSatFix, topic, 10)
        timer_period = 1.0 / rate_hz
        self.timer = self.create_timer(timer_period, self.timer_callback)

        self.get_logger().info(f"[GPS SIM] Publishing on {topic} at {rate_hz} Hz")

        self.angle = 0.0  # radians

    def timer_callback(self):
        msg = NavSatFix()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = "map"

        # Calculate circle position
        # 1 deg latitude ~= 111320 meters
        radius_lat = self.circle_radius_m / 111320.0
        # 1 deg longitude ~= 111320 * cos(latitude) meters (at equator, cos(0)=1)
        radius_lon = self.circle_radius_m / 111320.0

        # Update angle for each callback
        delta_angle = 2 * math.pi * self.circle_rate_hz * (1.0 / self.get_parameter('rate').get_parameter_value().double_value)
        self.angle = (self.angle + delta_angle) % (2 * math.pi)

        offset_lat = radius_lat * math.cos(self.angle)
        offset_lon = radius_lon * math.sin(self.angle)

        msg.latitude  = self.base_lat + offset_lat + random.gauss(0, self.sigma_lat)
        msg.longitude = self.base_lon + offset_lon + random.gauss(0, self.sigma_lon)
        msg.altitude  = self.base_alt + random.gauss(0, self.sigma_alt)

        # Always report a fix
        msg.status.status  = NavSatStatus.STATUS_FIX
        msg.status.service = NavSatStatus.SERVICE_GPS

        # Attach the covariance
        msg.position_covariance = self.cov
        msg.position_covariance_type = NavSatFix.COVARIANCE_TYPE_DIAGONAL_KNOWN

        self.publisher_.publish(msg)

def main(args=None):
    rclpy.init(args=args)
    node = GPSSimulator()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()